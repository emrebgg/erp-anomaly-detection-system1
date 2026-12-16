"""Live transaction stream: online past-only features, frozen ensemble, alert queue.

This is the operational path of the focus model. Transactions arrive one
micro-batch at a time in chronological order; for each one the engine

1. computes the five past-only features from an in-memory history (the last
   ``window`` transactions within ``horizon`` seconds), exactly as the batch
   training code (``data.add_features``) does, without ever looking ahead;
2. scores it with the three frozen models (mean log-odds);
3. assigns a tier with the frozen thresholds and, for alerts, keeps the
   feature row so an evidence pack and a verified justification can be
   produced on demand.

Labels, when a source carries them, are used only to update the evaluation
counters shown next to the stream (they arrive with the transaction, which
is optimistic: in a bank, confirmations come days later). They never reach
features, scores, thresholds or the language model.

Sources:

- ``replay``  the locked test period (56,962 transactions), with the
              development period as history. Its scores must equal the
              locked-test scores of ``model.py``; ``tests`` check this.
- ``upload``  a CSV in the published column layout (Time, V1..V28, Amount,
              optional Class and tx_id). History is the development data that
              precedes the file's first timestamp.
"""
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
import io
import json
import os
import tempfile
import threading
import time
import uuid

import catboost as cb
import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import average_precision_score, roc_auc_score

from .data import FEATURES, RAW_SHA256, V, add_features, load
from .model import STATE_DIR, sigmoid

WINDOW = 12000
HORIZON = 3600
CHUNK = 500
SCALE_FILE = 'feature_scale.json'
RUNS_DIR = 'stream_runs'
MAX_UPLOAD_ROWS = 300_000
MAX_UPLOAD_BYTES = 96 * 1024 * 1024
SPEEDS = (60, 600, 3600, 0)  # virtual seconds per real second; 0 = as fast as possible


# ----------------------------------------------------------------- features

def feature_scale(state_dir=STATE_DIR):
    """Distance scaling of the batch pipeline (first development block).

    Computed once from the verified raw file with the same code path as
    training and cached beside the models.
    """
    path = state_dir / SCALE_FILE
    if path.is_file():
        value = json.loads(path.read_text(encoding='utf-8'))
        if value.get('raw_sha256') == RAW_SHA256:
            return value
    frame = add_features(load(), window=1, horizon=0)  # scale does not depend on the window
    value = {**frame.attrs['scale'], 'raw_sha256': RAW_SHA256, 'columns': V + ['log_amount']}
    atomic_write(path, json.dumps(value))
    return value


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, suffix='.tmp', delete=False) as handle:
        handle.write(text)
    os.replace(handle.name, path)


class PastFeatures:
    """Incremental version of ``data.add_features``.

    ``push`` takes the next transactions in chronological order and returns
    their model features (float32, ``FEATURES`` order). Each row only sees
    rows pushed before it, so the result never depends on later data.
    """

    def __init__(self, mu, sd, window=WINDOW, horizon=HORIZON):
        self.mu = np.asarray(mu, np.float64)
        self.sd = np.asarray(sd, np.float64)
        self.window = window
        self.horizon = horizon
        self.z = np.empty((0, len(V) + 1), np.float32)
        self.sq = np.empty(0, np.float64)
        self.t = np.empty(0, np.float64)
        self.same = defaultdict(deque)
        self.recent = deque()
        self.last_time = -np.inf
        self.seen = 0

    def push(self, seconds, components, amount):
        seconds = np.asarray(seconds, np.float64)
        components = np.asarray(components, np.float64)
        amount = np.asarray(amount, np.float64)
        n = len(seconds)
        if n == 0:
            return np.empty((0, len(FEATURES)), np.float32)
        if seconds[0] < self.last_time or np.any(np.diff(seconds) < 0):
            raise ValueError('İşlemler zaman sırasıyla gelmeli.')
        log_amount = np.log1p(amount)
        x = np.column_stack([components, log_amount])
        z = ((x - self.mu) / self.sd).astype(np.float32)
        sq = (z.astype(np.float64) ** 2).sum(1)
        zz = np.vstack([self.z, z]); ss = np.concatenate([self.sq, sq]); tt = np.concatenate([self.t, seconds])
        h = len(self.z)
        nn1 = np.full(n, np.nan, np.float32); nn5 = np.full(n, np.nan, np.float32); close = np.zeros(n, np.float32)
        for start in range(0, n, CHUNK):
            end = min(n, start + CHUNK)
            rows = np.arange(h + start, h + end)
            low = max(0, h + start - self.window)
            d2 = ss[rows, None] + ss[None, low:h + end] - 2 * (
                zz[rows].astype(np.float64) @ zz[low:h + end].T.astype(np.float64))
            cols = np.arange(low, h + end)[None, :]
            earlier = (cols < rows[:, None]) & (cols >= rows[:, None] - self.window) & (
                tt[None, low:h + end] >= tt[rows, None] - self.horizon)
            d2 = np.where(earlier, np.maximum(d2, 0), np.inf)
            part = np.partition(d2, 4, axis=1)[:, :5] if d2.shape[1] >= 5 else np.sort(d2, axis=1)
            part = np.sort(part, axis=1)
            nn1[start:end] = np.sqrt(part[:, 0])
            if part.shape[1] >= 5:
                nn5[start:end] = np.sqrt(part[:, 4])
            close[start:end] = (d2 < 4.0).sum(1)
        nn1[~np.isfinite(nn1)] = np.nan
        nn5[~np.isfinite(nn5)] = np.nan
        same = np.zeros(n, np.float32); last10 = np.zeros(n, np.float32)
        for i in range(n):
            queue = self.same[amount[i]]
            while queue and queue[0] < seconds[i] - self.horizon:
                queue.popleft()
            same[i] = len(queue)
            queue.append(seconds[i])
            while self.recent and self.recent[0] < seconds[i] - 600:
                self.recent.popleft()
            last10[i] = len(self.recent)
            self.recent.append(seconds[i])
        keep = self.window
        self.z = zz[-keep:]; self.sq = ss[-keep:]; self.t = tt[-keep:]
        self.last_time = float(seconds[-1]); self.seen += n
        if self.seen % 20000 < n:  # drop amounts that left the horizon
            stale = [a for a, q in self.same.items() if not q or q[-1] < self.last_time - self.horizon]
            for a in stale:
                del self.same[a]
        hour = (seconds // 3600) % 24
        out = np.column_stack([components, log_amount, hour, nn1, nn5, close, same, last10])
        return out.astype(np.float32)


# ------------------------------------------------------------------- scorer

class Scorer:
    """The three frozen models; mean log-odds like ``model.py``."""

    def __init__(self, state_dir=STATE_DIR):
        metrics = json.loads((state_dir / 'state.json').read_text(encoding='utf-8'))
        self.thresholds = {k: metrics['thresholds'][k]['log_odds'] for k in ('high', 'review')}
        self.cat = cb.CatBoostClassifier(); self.cat.load_model(str(state_dir / 'models/catboost.cbm'))
        self.lgb = lgb.Booster(model_file=str(state_dir / 'models/lightgbm.txt'))
        self.xgb = xgb.Booster(); self.xgb.load_model(str(state_dir / 'models/xgboost.json'))
        self.lock = threading.Lock()

    def margin(self, x):
        x = np.asarray(x, np.float32)
        with self.lock:
            parts = [np.asarray(self.cat.predict(x, prediction_type='RawFormulaVal'), float),
                     np.asarray(self.lgb.predict(x, raw_score=True), float),
                     np.asarray(self.xgb.predict(xgb.DMatrix(x, feature_names=FEATURES), output_margin=True), float)]
        return np.mean(parts, axis=0)

    def tier(self, margin):
        margin = np.asarray(margin)
        return np.where(margin >= self.thresholds['high'], 'high',
                        np.where(margin >= self.thresholds['review'], 'review', 'none'))


@lru_cache(maxsize=1)
def scorer():
    return Scorer()


@lru_cache(maxsize=1)
def development():
    """Raw development rows (history for warm starts) and identity keys."""
    frame = load()
    cut = int(len(frame) * 0.8)
    return frame, cut


# ------------------------------------------------------------------ sources

REQUIRED = ['Time'] + V + ['Amount']


def parse_upload(raw, name='yükleme.csv'):
    """Validate a CSV in the published layout; returns a chronological frame."""
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError(f'Dosya {MAX_UPLOAD_BYTES // (1024 * 1024)} MB sınırını aşıyor.')
    try:
        frame = pd.read_csv(io.BytesIO(raw), float_precision='round_trip')
    except (ValueError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise ValueError('CSV okunamadı: ' + str(exc)[:120]) from None
    frame.columns = [str(c).strip().strip('"').strip("'") for c in frame.columns]
    if frame.columns.duplicated().any():
        raise ValueError('Aynı adlı birden fazla sütun var.')
    missing = [c for c in REQUIRED if c not in frame.columns]
    if missing:
        raise ValueError('Eksik sütunlar: ' + ', '.join(missing[:6]) + (' …' if len(missing) > 6 else '')
                         + '. Beklenen düzen: Time, V1…V28, Amount (isteğe bağlı Class, tx_id).')
    if not len(frame):
        raise ValueError('Dosyada işlem yok.')
    if len(frame) > MAX_UPLOAD_ROWS:
        raise ValueError(f'En fazla {MAX_UPLOAD_ROWS:,} işlem yüklenebilir.'.replace(',', '.'))
    for column in REQUIRED:
        frame[column] = pd.to_numeric(frame[column], errors='coerce')
    if frame[REQUIRED].isna().any().any() or not np.isfinite(frame[REQUIRED].to_numpy(float)).all():
        raise ValueError('Time, V1…V28 ve Amount sütunları boş olmayan sayılar olmalı.')
    if (frame['Amount'] < 0).any() or (frame['Time'] < 0).any():
        raise ValueError('Time ve Amount negatif olamaz.')
    labelled = 'Class' in frame.columns
    if labelled:
        cls = frame['Class'].astype(str).str.strip().str.strip("'\"")
        if not cls.isin(['0', '1']).all():
            raise ValueError('Class sütunu yalnız 0 veya 1 içermeli.')
        frame['Class'] = cls.astype(int)
    if 'tx_id' in frame.columns:
        ids = pd.to_numeric(frame['tx_id'], errors='coerce')
        if ids.isna().any() or (ids % 1 != 0).any() or (ids < 0).any() or ids.duplicated().any() or (ids > 999_999).any():
            raise ValueError('tx_id sütunu 0–999999 arasında benzersiz tam sayılar olmalı.')
        frame['tx_id'] = ids.astype(int)
    else:
        if len(frame) > 999_999:
            raise ValueError('tx_id sütunu olmadan en fazla 999.999 işlem yüklenebilir.')
        frame['tx_id'] = np.arange(len(frame))
    frame = frame.sort_values(['Time', 'tx_id'], kind='stable').reset_index(drop=True)
    return {'frame': frame, 'labelled': labelled, 'name': name}


def replay_source():
    frame, cut = development()
    return {'frame': frame.iloc[cut:].reset_index(drop=True), 'labelled': True,
            'name': 'Kilitli test dönemi (son %20)', 'kind': 'replay'}


def warm_history(engine, first_time):
    """Feed development transactions that precede ``first_time`` as history."""
    frame, cut = development()
    dev = frame.iloc[:cut]
    before = dev[dev['Time'] < first_time] if first_time <= dev['Time'].iloc[-1] else dev
    if not len(before):
        return 0
    start_time = float(before['Time'].iloc[-1]) - HORIZON
    first = min(max(0, len(before) - WINDOW), int(np.searchsorted(before['Time'].to_numpy(), start_time, side='left')))
    chunk = before.iloc[first:]
    for start in range(0, len(chunk), 5000):
        part = chunk.iloc[start:start + 5000]
        engine.push(part['Time'].to_numpy(), part[V].to_numpy(np.float64), part['Amount'].to_numpy(np.float64))
    return len(chunk)


def training_keys():
    """Exact (Time, V1..V28, Amount) keys of rows the models were trained on."""
    frame, cut = development()
    return set(map(tuple, frame.iloc[:cut][['Time'] + V + ['Amount']].round(8).to_numpy()))


# ----------------------------------------------------------------- sessions

def counts():
    return {'tp': 0, 'fp': 0, 'fn': 0, 'tn': 0}


def rates(c):
    flagged = c['tp'] + c['fp']; positives = c['tp'] + c['fn']
    precision = c['tp'] / flagged if flagged else None
    recall = c['tp'] / positives if positives else None
    f1 = None if precision is None or recall is None else (
        2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    return {**c, 'flagged': flagged, 'precision': precision, 'recall': recall, 'f1': f1}


@dataclass
class Session:
    id: str
    source: dict
    speed: float
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec='seconds'))
    state: str = 'starting'
    error: str | None = None
    processed: int = 0
    total: int = 0
    history_rows: int = 0
    excluded_training_rows: int = 0
    clock: float | None = None
    first_time: float | None = None
    last_time: float | None = None
    compute_seconds: float = 0.0
    alerts: list = field(default_factory=list)
    vectors: dict = field(default_factory=dict)
    explanations: dict = field(default_factory=dict)
    counts: dict = field(default_factory=lambda: {'high': counts(), 'review': counts()})
    frauds_seen: int = 0
    missed: list = field(default_factory=list)
    margins: list = field(default_factory=list)
    labels: list = field(default_factory=list)
    tx_ids: list = field(default_factory=list)
    timeline: list = field(default_factory=list)
    summary: dict | None = None
    stop: threading.Event = field(default_factory=threading.Event)
    lock: threading.Lock = field(default_factory=threading.Lock)


class StreamManager:
    """At most one running stream; the last few finished ones stay readable."""

    def __init__(self, state_dir=STATE_DIR, keep=4):
        self.state_dir = state_dir
        self.sessions = {}
        self.order = deque()
        self.keep = keep
        self.lock = threading.Lock()

    def start(self, source, speed):
        if speed not in SPEEDS:
            raise ValueError('Geçersiz hız.')
        with self.lock:
            for s in self.sessions.values():
                s.stop.set()
            sid = uuid.uuid4().hex[:12]
            session = Session(id=sid, source=source, speed=float(speed), total=len(source['frame']))
            self.sessions[sid] = session; self.order.append(sid)
            while len(self.order) > self.keep:
                self.sessions.pop(self.order.popleft(), None)
        threading.Thread(target=self._run, args=(session,), name=f'focus-stream-{sid}', daemon=True).start()
        return session

    def get(self, sid):
        with self.lock:
            session = self.sessions.get(sid)
        if session is None:
            raise KeyError(sid)
        return session

    # ------------------------------------------------------------ worker
    def _run(self, s):
        try:
            self._loop(s)
        except Exception as exc:  # surfaced through the status endpoint
            with s.lock:
                s.state = 'failed'; s.error = str(exc)[:300]

    def _loop(self, s):
        sc = scorer()
        scale = feature_scale(self.state_dir)
        engine = PastFeatures(scale['mu'], scale['sd'])
        frame = s.source['frame']
        times = frame['Time'].to_numpy(np.float64)
        comps = frame[V].to_numpy(np.float64)
        amounts = frame['Amount'].to_numpy(np.float64)
        labels = frame['Class'].to_numpy(int) if s.source['labelled'] else None
        ids = frame['tx_id'].to_numpy(int)
        seen_in_training = np.zeros(len(frame), bool)
        if s.source.get('kind') != 'replay':
            keys = training_keys()
            seen_in_training = np.array([tuple(r) in keys for r in frame[['Time'] + V + ['Amount']].round(8).to_numpy()])
        s.history_rows = warm_history(engine, float(times[0]))
        with s.lock:
            if s.stop.is_set():
                s.state = 'stopped'
                return
            s.state = 'running'; s.first_time = float(times[0]); s.clock = float(times[0])
            s.excluded_training_rows = int(seen_in_training.sum())
        real_start = time.monotonic(); i = 0; n = len(frame)
        while i < n:
            if s.stop.is_set():
                with s.lock:
                    s.state = 'stopped'
                break
            if s.speed:
                clock = times[0] + (time.monotonic() - real_start) * s.speed
                j = int(np.searchsorted(times, clock, side='right'))
                if j <= i:
                    time.sleep(0.05)
                    continue
                j = min(j, i + 4000)
            else:
                j = min(n, i + 2000)
            tick = time.perf_counter()
            x = engine.push(times[i:j], comps[i:j], amounts[i:j])
            margin = sc.margin(x)
            tiers = sc.tier(margin)
            elapsed = time.perf_counter() - tick
            self._record(s, i, j, x, margin, tiers, times, amounts, labels, ids, seen_in_training, elapsed)
            i = j
        else:
            self._finish(s, labels, seen_in_training)

    def _record(self, s, i, j, x, margin, tiers, times, amounts, labels, ids, seen, elapsed):
        with s.lock:
            for k in range(j - i):
                row = i + k; tier = str(tiers[k]); m = float(margin[k])
                label = None if labels is None else int(labels[row])
                s.margins.append(m); s.tx_ids.append(int(ids[row]))
                if labels is not None:
                    s.labels.append(label)
                counted = labels is not None and not seen[row]
                if counted:
                    s.frauds_seen += label
                    for name in ('high', 'review'):
                        flagged = tier == 'high' or (name == 'review' and tier == 'review')
                        key = ('tp' if label else 'fp') if flagged else ('fn' if label else 'tn')
                        s.counts[name][key] += 1
                case_id = f'TX-{int(ids[row]):06d}'
                if tier != 'none':
                    if not seen[row]:
                        s.vectors[case_id] = (x[k].copy(), m, float(amounts[row]), float(times[row]), int(ids[row]))
                    s.alerts.append({'seq': len(s.alerts), 'case_id': case_id, 'tx_id': int(ids[row]), 'tier': tier,
                                     'probability': float(sigmoid(m)), 'amount': float(amounts[row]),
                                     'seconds': float(times[row]), 'label': label,
                                     'seen_in_training': bool(seen[row]), 'processed_at': s.processed + k + 1})
                elif label == 1 and not seen[row]:
                    s.vectors[case_id] = (x[k].copy(), m, float(amounts[row]), float(times[row]), int(ids[row]))
                    s.missed.append({'case_id': case_id, 'tx_id': int(ids[row]), 'probability': float(sigmoid(m)),
                                     'amount': float(amounts[row]), 'seconds': float(times[row])})
            s.processed = j; s.clock = float(times[j - 1]); s.last_time = float(times[j - 1])
            s.compute_seconds += elapsed
            s.timeline.append({'processed': j, 'seconds': float(times[j - 1]), 'alerts': len(s.alerts),
                               'caught': s.counts['review']['tp'], 'frauds': s.frauds_seen})
            if len(s.timeline) > 600:  # keep the chart light: thin out older points
                s.timeline = s.timeline[::2]

    def _finish(self, s, labels, seen):
        with s.lock:
            margins = np.asarray(s.margins)
            summary = {'transactions': s.processed, 'alerts': len(s.alerts),
                       'ms_per_transaction': 1000 * s.compute_seconds / max(1, s.processed),
                       'tiers': {k: rates(v) for k, v in s.counts.items()}}
            if labels is not None:
                keep = ~seen
                y = labels[keep]
                if 0 < y.sum() < len(y):
                    summary['average_precision'] = float(average_precision_score(y, margins[keep]))
                    summary['roc_auc'] = float(roc_auc_score(y, margins[keep]))
            if s.source.get('kind') == 'replay':
                summary['locked_test_check'] = self._compare_locked(margins)
            s.summary = summary
        self._save(s)  # the receipt exists before anyone sees the run as finished
        with s.lock:
            s.state = 'done'

    def _compare_locked(self, margins):
        data = np.load(self.state_dir / 'frame.npz')
        expected = data['test_margin']
        sc = scorer()
        if len(expected) != len(margins):
            return {'equal': False, 'reason': 'length'}
        diff = np.abs(expected - margins)
        tiers_equal = bool((sc.tier(expected) == sc.tier(margins)).all())
        return {'equal': bool(diff.max() < 1e-6 and tiers_equal), 'max_abs_log_odds_difference': float(diff.max()),
                'tier_mismatches': int((sc.tier(expected) != sc.tier(margins)).sum())}

    def _save(self, s):
        with s.lock:
            alerts = list(s.alerts); missed = list(s.missed); summary = s.summary
        folder = self.state_dir / RUNS_DIR
        folder.mkdir(parents=True, exist_ok=True)
        receipt = {'version': 'anomaly_focus_stream_v1', 'session': s.id, 'source': s.source['name'],
                   'kind': s.source.get('kind', 'upload'), 'labelled': s.source['labelled'], 'speed': s.speed,
                   'started_at': s.started_at, 'finished_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                   'history_rows': s.history_rows, 'excluded_training_rows': s.excluded_training_rows,
                   'summary': summary,
                   'alerts': [{k: a[k] for k in ('case_id', 'tier', 'probability', 'amount', 'seconds', 'label')} for a in alerts],
                   'missed': missed}
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        atomic_write(folder / f'{stamp}_{s.id}.json', json.dumps(receipt, ensure_ascii=False, indent=1))

    # ----------------------------------------------------------- reading
    def status(self, sid, after=0):
        s = self.get(sid)
        with s.lock:
            span = (s.last_time - s.first_time) if s.last_time is not None and s.first_time is not None else 0.0
            return {
                'id': s.id, 'state': s.state, 'error': s.error, 'source': s.source['name'],
                'kind': s.source.get('kind', 'upload'), 'labelled': s.source['labelled'], 'speed': s.speed,
                'processed': s.processed, 'total': s.total, 'history_rows': s.history_rows,
                'excluded_training_rows': s.excluded_training_rows,
                'first_time': s.first_time, 'clock': s.clock, 'span_seconds': span,
                'ms_per_transaction': 1000 * s.compute_seconds / max(1, s.processed),
                'alerts_total': len(s.alerts), 'alerts': s.alerts[after:after + 500],
                'tiers': {k: rates(v) for k, v in s.counts.items()},
                'frauds_seen': s.frauds_seen, 'missed': s.missed[-200:],
                'timeline': list(s.timeline), 'summary': s.summary,
            }

    def vector(self, sid, case_id):
        s = self.get(sid)
        with s.lock:
            if case_id not in s.vectors:
                raise KeyError(case_id)
            return s, s.vectors[case_id]

    def latest_id(self):
        with self.lock:
            return self.order[-1] if self.order else None

    def label(self, sid, case_id, session=None):
        s = session or self.get(sid)
        with s.lock:
            for a in s.alerts:
                if a['case_id'] == case_id:
                    return a['label']
            return 1 if any(m['case_id'] == case_id for m in s.missed) else None


@lru_cache(maxsize=1)
def manager():
    return StreamManager()


def sample_csv(limit=None):
    """The locked test period in upload layout (with labels and tx_id)."""
    frame = replay_source()['frame']
    if limit:
        frame = frame.iloc[:limit]
    columns = ['tx_id', 'Time'] + V + ['Amount', 'Class']
    return frame[columns].to_csv(index=False).encode('utf-8')
