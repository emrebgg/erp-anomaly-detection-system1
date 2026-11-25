"""Explicit, ephemeral inference with frozen, synthetic-only invoice weights."""
from datetime import datetime, timezone
from hashlib import sha256
import gzip
import json
import threading
import time
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from invoice_benchmark.features import build_features
from invoice_benchmark.pair_features_v2 import build_pair_features
from . import live_invoice_model as engine

MAX_RECORDS = 100_000
MAX_BYTES = 64*1024*1024
DEMO_MANIFEST_SHA256 = '4241f4855ae9c7bd3ff2e6ab48a0fa82674fcf86a36bd003857f2b3c54d03868'


class Invoice(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)
    transaction_id: str = Field(min_length=1, max_length=128)
    timestamp: str | float | int
    buyer_id: str | None = Field(max_length=128)
    supplier_id: str | None = Field(max_length=128)
    amount: float | None = Field(ge=-1e12, le=1e12)
    payment_terms_days: float | None = Field(ge=-3650, le=3650)
    supplier_bank_account: str | None = Field(max_length=128)
    supplier_category: str | None = Field(max_length=128)
    buyer_country: str | None = Field(max_length=128)

    @field_validator('transaction_id', 'buyer_id', 'supplier_id', 'supplier_bank_account', 'supplier_category', 'buyer_country')
    @classmethod
    def text(cls, value):
        if value is not None and (not value.strip() or any(ord(c) < 32 or ord(c) == 127 for c in value)):
            raise ValueError('Kimlik ve kategori alanları boş veya kontrol karakteri içeremez; eksik değer için null kullanın.')
        return value

    @field_validator('timestamp')
    @classmethod
    def timestamp_seconds(cls, value):
        if isinstance(value, bool): raise ValueError('Geçersiz işlem zamanı.')
        if isinstance(value, str):
            try:
                dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
                if dt.tzinfo is None or dt.utcoffset() is None: raise ValueError()
                value = dt.timestamp()
            except (ValueError, OverflowError):
                raise ValueError('Zaman, saat dilimi içeren ISO 8601 veya UTC saniyesi olmalı.') from None
        if not 946684800 <= value <= 4102444800: raise ValueError('Zaman 2000–2100 arasında UTC saniyesi olmalı; milisaniye kullanmayın.')
        return float(value)


class Batch(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    records: list[Invoice] = Field(min_length=1, max_length=MAX_RECORDS)

    @model_validator(mode='after')
    def unique(self):
        if len({r.transaction_id for r in self.records}) != len(self.records):
            raise ValueError('İşlem kimlikleri bu çalışma içinde benzersiz olmalı.')
        return self


def wire(value):
    # pandas/numpy NaN and scalar values must never escape as invalid JSON.
    return json.loads(json.dumps(value, default=lambda v: v.item() if isinstance(v, np.generic) else str(v), allow_nan=False))


def demo():
    raw = (engine.ARTIFACT/'demo-manifest.json').read_bytes()
    if sha256(raw).hexdigest() != DEMO_MANIFEST_SHA256: raise ValueError('Gösterim bildirimi doğrulanamadı.')
    manifest = json.loads(raw); blob = (engine.ARTIFACT/'demo.json.gz').read_bytes()
    if sha256(blob).hexdigest() != manifest['sha256']: raise ValueError('Gösterim girdisi değişmiş.')
    return manifest, blob


def readiness():
    try:
        model, _ = engine.load(); manifest, _ = demo()
        return {'state': 'ready', 'model': model, 'limits': {'max_records': MAX_RECORDS, 'max_bytes': MAX_BYTES},
                'demo': {'records': manifest['records'], 'source_url': model['source']['url'], 'license': model['source']['license']}}
    except (OSError, ValueError, KeyError, ImportError):
        return {'state': 'unavailable', 'reason': 'Canlı model veya gösterim girdisi doğrulanamadı. Uygulamanın doğrulanmış paketini açın.'}


class Runs:
    """One bounded job; starting a new one releases previous in-memory inputs."""
    def __init__(self):
        self.lock = threading.Lock(); self.job = None; self.archive_loader = None

    def get(self, identity, completed=False):
        with self.lock:
            job = self.job
        if not job or job['state']['run_id'] != str(identity):
            if self.archive_loader:
                try: return self.archive_loader(str(identity))
                except KeyError: raise HTTPException(503, 'Saklanan tarama doğrulanamadı.') from None
                except LookupError: pass
                except (OSError, ValueError, KeyError): raise HTTPException(503, 'Saklanan tarama doğrulanamadı.') from None
            raise HTTPException(404, 'Bu geçici çalışma artık açık değil. Analizi yeniden başlatın.')
        if completed and job['state']['status'] != 'completed': raise HTTPException(409, 'Analiz henüz tamamlanmadı.')
        return job

    def start(self, batch=None):
        if readiness()['state'] != 'ready': raise HTTPException(503, 'Canlı model veya gösterim girdisi doğrulanamadı.')
        with self.lock:
            if self.job and self.job['state']['status'] == 'running': raise HTTPException(429, 'Canlı analiz sürüyor. Tamamlanmasını bekleyin.')
            state = {'run_id': str(uuid4()), 'status': 'running', 'stage': 'Girdi doğrulanıyor', 'total': len(batch.records) if batch else MAX_RECORDS, 'processed': 0}
            job = {'state': state}; self.job = job
            threading.Thread(target=self.work, args=(job, batch), daemon=True, name='live-invoices').start()
            return dict(state)

    def work(self, job, batch):
        started = time.perf_counter()
        try:
            labels = None
            if batch is None:
                _, blob = demo(); source = json.loads(gzip.decompress(blob))
                batch = Batch.model_validate({'records': source['records']})
                labels = source['labels']
                if set(labels) != {r.transaction_id for r in batch.records} or any(type(v) is not bool for v in labels.values()):
                    raise ValueError('Gösterim etiketleri girdiyle eşleşmiyor.')
            records = [r.model_dump() for r in batch.records]
            raw = pd.DataFrame(records); manifest, _ = engine.load()
            content = json.dumps(records, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
            with self.lock: job['state']['stage'] = 'Yalnız önceki işlemlerden geçmiş hesaplanıyor'
            features = build_features(raw); pairs, traces = build_pair_features(raw)
            features = features.join(pairs)
            with self.lock: job['state'].update(stage='Donmuş model işlemleri puanlıyor', processed=len(records))
            values = engine.scores(features); predicted = values >= manifest['threshold']
            metrics = None
            if labels is not None:
                targets = np.array([labels[r['transaction_id']] for r in records], dtype=bool)
                tp, fp, fn, tn = (int(np.sum(mask)) for mask in (predicted & targets, predicted & ~targets, ~predicted & targets, ~predicted & ~targets))
                metrics = {'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn, 'precision': tp/(tp+fp) if tp+fp else None,
                           'recall': tp/(tp+fn) if tp+fn else None, 'f1': 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None, 'accuracy': (tp+tn)/len(records)}
            summary = {'records': len(records), 'candidates': int(predicted.sum()), 'low_scores': int((~predicted).sum()),
                       'cold_start': int((features.edge_history_count == 0).sum()), 'elapsed_seconds': time.perf_counter()-started,
                       'input_sha256': sha256(content).hexdigest(), 'model_sha256': manifest['model_sha256'],
                       'original_model_sha256': manifest['original_model_sha256'], 'threshold': manifest['threshold'], 'metrics': metrics,
                       'evaluation_scope': 'Aynı üreticinin sentetik ağındaki tüm 100.000 satır; gerçek şirket doğrulaması yok.' if labels is not None
                           else 'Yüklenen verinin gerçek doğruluk etiketi yok; başarı yüzdesi hesaplanmadı.'}
            with self.lock:
                job.update(records=records, features=features, traces=traces, values=values, predicted=predicted, labels=labels,
                           index={r['transaction_id']: i for i, r in enumerate(records)})
                job['state'].update(status='completed', stage='Analiz tamamlandı', summary=summary, processed=len(records))
        except Exception:
            with self.lock: job['state'].update(status='failed', stage='Analiz tamamlanamadı', error='Girdi veya model hesaplaması doğrulanamadı. Şablona uygun veriyi yeniden yükleyin.')

    @staticmethod
    def row(job, i):
        r = job['records'][i]; predicted = bool(job['predicted'][i]); labels = job['labels']
        label = labels[r['transaction_id']] if labels is not None else None
        return {**{k: r[k] for k in ('buyer_id', 'supplier_id', 'amount', 'timestamp')}, 'id': r['transaction_id'],
                'score': float(job['values'][i]), 'predicted': predicted, 'source_label': label,
                'outcome': ('tp' if label else 'fp') if predicted and label is not None else
                           ('fn' if label else 'tn') if label is not None else None}

    def detail(self, job, record_id):
        i = job['index'].get(record_id)
        if i is None: raise HTTPException(404, 'İşlem bu çalışmada bulunamadı.')
        record = job['records'][i]; f = job['features'].iloc[i]; manifest, data = engine.load()
        references = []
        for ref_id in dict.fromkeys(job['traces'].iloc[i].tolist()):
            if not ref_id or pd.isna(ref_id): continue
            other = job['records'][job['index'][ref_id]]
            if not other['timestamp'] < record['timestamp'] or (other['buyer_id'], other['supplier_id']) != (record['buyer_id'], record['supplier_id']):
                raise HTTPException(503, 'Önceki işlem kanıtı doğrulanamadı.')
            references.append(other)
        columns = data['columns']; compare = pd.DataFrame([f.to_dict() for _ in columns], columns=columns)
        for k, name in enumerate(columns): compare.loc[k, name] = data['baseline'][name]
        values = engine.scores(compare)
        sensitivity = sorted([{'feature': name, 'observed': f[name], 'baseline': data['baseline'][name],
                               'score_if_baseline': float(values[k]), 'score_difference': float(job['values'][i]-values[k])}
                              for k, name in enumerate(columns)], key=lambda item: abs(item['score_difference']), reverse=True)[:6]
        context = [{'label': label, 'value': f[name]} for name, label in (
            ('buyer_history_count', 'Alıcının önceki işlem sayısı'), ('supplier_history_count', 'Tedarikçinin önceki işlem sayısı'),
            ('edge_history_count', 'Aynı alıcı–tedarikçinin önceki işlem sayısı'), ('edge_amount_median', 'Önceki eş işlemlerin ortanca tutarı'),
            ('edge_amount_ratio_to_median', 'Bu tutarın önceki ortancaya oranı'), ('pair_same_context_7d_count', '7 günde aynı hesap ve vadeyle yakın tutarlı işlem sayısı'),
            ('supplier_bank_changed', 'Önceki tedarikçi hesabından değişim (1: var)'), ('pair_closest_7d_relative_gap', '7 gündeki en yakın tutarla göreli fark'))]
        return wire({'run_id': job['state']['run_id'], 'input_sha256': job['state']['summary']['input_sha256'],
                     'model_sha256': manifest['model_sha256'], 'original_model_sha256': manifest['original_model_sha256'],
                     'explanation_method': 'single_feature_training_baseline_comparison',
                     'record': record, 'score': float(job['values'][i]), 'predicted': bool(job['predicted'][i]), 'threshold': manifest['threshold'],
                     'features': f.to_dict(), 'context': context, 'references': references, 'sensitivity': sensitivity,
                     'source_label': job['labels'][record_id] if job['labels'] is not None else None,
                     'explanation_limit': 'Bağlam yalnız bu dosyada sağlanan daha eski işlemlerdir. Karşılaştırmada tek hesaplanmış özellik eğitim ortancasına/en sık kategorisine alınır; diğerleri sabittir. Bu yapay karşılaştırma SHAP, nedensellik veya hukuki ihlal kanıtı değildir. Skor kalibre edilmiş suistimal olasılığı değildir.'})


def register(app, storage=None, model_lock=None, client_factory=None):
    runs = Runs(); app.state.live_invoice_runs = runs
    router = APIRouter(prefix='/api/operator/live-invoices')

    @router.get('')
    def status(): return readiness()

    @router.post('/runs')
    def start(body: Batch): return runs.start(body)

    @router.post('/demo-runs')
    def start_demo(): return runs.start()

    @router.get('/template')
    def template():
        record = {'transaction_id': 'islem-1', 'timestamp': '2024-01-01T12:00:00Z', 'buyer_id': 'alici-1', 'supplier_id': 'tedarikci-1',
                  'amount': 1200.0, 'payment_terms_days': 30.0, 'supplier_bank_account': 'hesap-1', 'supplier_category': 'software', 'buyer_country': 'TR'}
        return JSONResponse([record], headers={'Content-Disposition': 'attachment; filename="fatura-sablonu.json"'})

    @router.get('/runs/{identity}')
    def run_status(identity: UUID):
        job = runs.get(identity)
        with runs.lock: return dict(job['state'])

    @router.get('/runs/{identity}/rows')
    def rows(identity: UUID, kind: str = Query('all', pattern='^(all|candidate|low_score|tp|fp|fn|tn)$'), offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
        job = runs.get(identity, completed=True)
        if kind in ('tp', 'fp', 'fn', 'tn'):
            if job['labels'] is None: raise HTTPException(422, 'Bu çalışmada doğrulanmış hedef etiketi yok.')
            targets = np.array([job['labels'][r['transaction_id']] for r in job['records']], dtype=bool)
            predicted = job['predicted'] if kind in ('tp', 'fp') else ~job['predicted']
            indices = np.flatnonzero(predicted & (targets if kind in ('tp', 'fn') else ~targets))
        else:
            indices = np.arange(len(job['records'])) if kind == 'all' else np.flatnonzero(job['predicted'] if kind == 'candidate' else ~job['predicted'])
        return {'total': len(indices), 'rows': [runs.row(job, int(i)) for i in indices[offset:offset+limit]]}

    @router.get('/runs/{identity}/record')
    def record(identity: UUID, record_id: str = Query(..., min_length=1, max_length=128)):
        return runs.detail(runs.get(identity, completed=True), record_id)

    @router.get('/runs/{identity}/export')
    def export(identity: UUID):
        job = runs.get(identity, completed=True)
        return JSONResponse({'state': dict(job['state']), 'records': job['records'], 'rows': [runs.row(job, i) for i in range(len(job['records']))],
                             'scope': 'synthetic training; no independent real-world validation; no legal verdict',
                             'model': engine.load()[0]}, headers={'Content-Disposition': 'attachment; filename="canli-fatura-sonuclari.json"'})

    app.include_router(router)
    from .invoice_workflow_api import register as register_workflow
    register_workflow(app, runs, storage, model_lock, client_factory)
