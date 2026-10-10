"""Read-only view of the released ledger artifacts, plus label-free scoring of uploads.

Operational views (summary, queue, entry detail, evidence) never expose the
publisher's label or marking, and use ``name`` for display texts so a ``label``
key can only ever mean the publisher's. Only :meth:`Workspace.evaluation` reads
labels, for the benchmark report of the previously evaluated period.
"""
from __future__ import annotations

import hashlib
import io
import json
import threading
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from ledger_benchmark.advanced import TYPE_NAMES, score_batch
from ledger_benchmark.artifacts import active_output
from ledger_benchmark.context import _id, _ref
from ledger_benchmark.explain import FIELD_LABELS, FIELDS, explain_component

from . import reviews

# Risk tiers reuse the three operating thresholds frozen on H1; no new cut-offs are invented here.
TIERS = (('high', 'precision', 'Yüksek'), ('medium', 'balanced', 'Orta'), ('watch', 'coverage', 'İzleme'))
TIER_LABELS = {key: label for key, _, label in TIERS}
ALARM_TIERS = ('high', 'medium')
DETECTOR_LABELS = {'reference_consistency': 'Referans tutarlılık kontrolü', 'user_hours': 'Mesai örüntüsü kontrolü'}
LINE_FIELDS = [*FIELDS, 'gl_account_name', 'text']
MAX_UPLOAD_ROWS = 300_000
MAX_UPLOADS = 3
EVALUATION = 'evaluation'
# Publisher types that only reassign the user: an entry already owned by that user is left unchanged.
USER_ONLY_TYPES = (2, 3, 4, 5, 6)
STRUCTURE_LABELS = {'unchanged': 'Hiçbir alanı değişmemiş', 'both_sides': 'Bağlı fişle birlikte değiştirilmiş',
                    'user_mismatch': 'Bağlı fişle kullanıcı uyuşmazlığı', 'no_partner': 'Bağlı fişi yok'}
EARLIER_RELEASES = (('ledger2026', 'İlk LightGBM'), ('ledger2026_advanced', 'Bağlamlı CatBoost'),
                    ('ledger2026_controls', 'İlişki CatBoost + referans kontrolü'),
                    ('ledger2026_counterparts_controls', 'Karşı fiş CatBoost + iki kontrol'))


class ArtifactsMissing(RuntimeError):
    """The released model or its evaluation files have not been produced on this machine."""


def clean(value):
    """Plain JSON value for one numpy/pandas scalar; missing and non-finite numbers become null."""
    if value is None or value is pd.NaT:
        return None
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(value).isoformat(sep=' ')
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if np.isfinite(value) else None
    try:
        return None if pd.isna(value) else str(value)
    except (TypeError, ValueError):
        return str(value)


def detector_label(name: str) -> str:
    return DETECTOR_LABELS.get(name, 'Öğrenilen model')


def summarize(lines: pd.DataFrame) -> pd.DataFrame:
    """One row per entry with the fields the interface lists; never a label."""
    x = pd.DataFrame({'entry_id': lines['posting_id'].map(_id), 'ref': lines['ref_id'].map(_ref),
                      'user': lines['user'].astype(str).str.strip(),
                      'entered': pd.to_datetime(lines['entered_date'], errors='coerce'),
                      'document_date': pd.to_datetime(lines['document_date'], errors='coerce'),
                      'text': lines['text'].fillna('').astype(str) if 'text' in lines else ''})
    amount = pd.to_numeric(lines['amount'], errors='coerce').to_numpy(dtype=float)
    x['debit'] = np.where(lines['cd_flag'].astype(str).str.strip().str.upper().eq('D').to_numpy(), amount, 0.0)
    x['ref'] = x.ref.where(x.ref.ne(''))
    grouped = x.groupby('entry_id', sort=False)
    summary = grouped.agg(user=('user', 'first'), user_count=('user', 'nunique'), entered=('entered', 'max'),
                          document_date=('document_date', 'min'), gross=('debit', 'sum'),
                          line_count=('debit', 'size'), ref=('ref', 'first'), text=('text', 'first'))
    summary['ref'] = summary.ref.fillna('')
    return summary


@dataclass
class Dataset:
    key: str
    name: str
    scores: pd.DataFrame        # indexed by entry id: score, detector, component__*, features (+ label/marking)
    lines: pd.DataFrame         # raw posting lines that may be shown, including linked history
    summary: pd.DataFrame       # summarize(lines)
    audit_as_of: str
    labelled: bool
    warnings: tuple[str, ...] = ()

    def __post_init__(self):
        ids = self.lines['posting_id'].map(_id)
        self._rows = {key: positions for key, positions in ids.groupby(ids, sort=False).indices.items()}
        linked = self.summary.loc[self.summary.ref.ne(''), 'ref']
        self._inbound = linked.groupby(linked, sort=False).groups

    def entry_lines(self, entry_id: str) -> list[dict]:
        positions = self._rows.get(entry_id)
        if positions is None:
            return []
        frame = self.lines.iloc[positions]
        return [{field: clean(row[field]) for field in LINE_FIELDS if field in frame.columns}
                for _, row in frame.iterrows()]

    def inbound(self, entry_id: str) -> list[str]:
        return [str(value) for value in self._inbound.get(entry_id, [])]


class Workspace:
    """Everything the interface reads; loaded once and shared by all requests."""

    def __init__(self, root: Path, reviews_path: Path | None = None):
        self.root = Path(root)
        self.reviews_path = reviews_path or self.root / 'outputs' / 'ledger_reviews.sqlite'
        self._lock = threading.Lock()
        self._loaded = False
        self.uploads: OrderedDict[str, Dataset] = OrderedDict()

    # ---- loading -------------------------------------------------------------------------
    def ensure(self) -> 'Workspace':
        with self._lock:
            if not self._loaded:
                self._load()
                self._loaded = True
        return self

    def _load(self) -> None:
        self.output = active_output(self.root)
        required = ['benchmark.json', 'development.json', 'operating_points.json', 'models.joblib', 'predictions.parquet']
        missing = [name for name in required if not (self.output / name).is_file()]
        if missing:
            raise ArtifactsMissing(f'{self.output.name} içinde eksik dosya: {", ".join(missing)}. Önce run_demo.ps1 ile modelleri üretin.')
        read = lambda name: json.loads((self.output / name).read_text(encoding='utf-8'))
        self.report, self.plan, self.policies = read('benchmark.json'), read('development.json'), read('operating_points.json')
        self.bundle = joblib.load(self.output / 'models.joblib')
        thresholds = self.bundle.get('operating_thresholds') or {'balanced': self.bundle['threshold']}
        self.thresholds = {tier: float(thresholds[mode]) for tier, mode, _ in TIERS if mode in thresholds}
        manifest = self.root / 'outputs' / 'ledger_release.json'
        self.release = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {'output_folder': self.output.name}
        source = self.root / 'outputs' / 'ledger2026' / 'journal_entries_4203.csv'
        self.history = (pd.read_csv(source, sep=';', dtype={'posting_id': str, 'ref_id': str}, low_memory=False)
                        if source.exists() else pd.DataFrame(columns=[*LINE_FIELDS, 'label', 'marking']))
        scores = pd.read_parquet(self.output / 'predictions.parquet').set_index('entry_id')
        scores.index = scores.index.astype(str)
        self.evaluation_set = Dataset(EVALUATION, 'Değerlendirme dönemi (2024 ikinci yarı)', scores, self.history,
                                      summarize(self.history) if len(self.history) else pd.DataFrame(),
                                      str(self.report.get('audit_as_of', '')), labelled=True)

    # ---- datasets ------------------------------------------------------------------------
    def dataset(self, key: str) -> Dataset:
        self.ensure()
        if key == EVALUATION:
            return self.evaluation_set
        if key in self.uploads:
            self.uploads.move_to_end(key)
            return self.uploads[key]
        raise KeyError(key)

    def datasets(self) -> list[dict]:
        self.ensure()
        return [{'key': item.key, 'name': item.name, 'entries': int(len(item.scores)), 'audit_as_of': item.audit_as_of,
                 'uploaded': item.key != EVALUATION} for item in [self.evaluation_set, *self.uploads.values()]]

    def add_upload(self, name: str, content: bytes, as_of: str | None = None) -> Dataset:
        """Score a complete-entry CSV without labels and keep it in memory for browsing."""
        self.ensure()
        try:
            raw = pd.read_csv(io.BytesIO(content), sep=None, engine='python', encoding='utf-8-sig',
                              dtype={'posting_id': str, 'ref_id': str})
        except (pd.errors.ParserError, UnicodeDecodeError, ValueError) as exc:
            raise ValueError(f'CSV okunamadı: {exc}') from exc
        if len(raw) > MAX_UPLOAD_ROWS:
            raise ValueError(f'En fazla {MAX_UPLOAD_ROWS:,} posting satırı yüklenebilir.'.replace(',', '.'))
        missing = [field for field in FIELDS if field not in raw.columns]
        if missing:
            raise ValueError('Eksik alanlar: ' + ', '.join(missing))
        cutoff = pd.Timestamp(as_of) if as_of else None
        result = score_batch(raw, self.bundle, as_of=cutoff, mode='balanced').set_index('entry_id')
        result.index = result.index.astype(str)
        warnings = []
        if 'text' not in raw.columns:
            warnings.append('Açıklama alanı yok; bağlantılı fişlerle açıklama karşılaştırması yapılamadı.')
        unresolved = int(result.context_ref_unknown_count.gt(0).sum())
        if unresolved:
            warnings.append(f'{unresolved} fişin en az bir referansı çözülemedi; eksik geçmiş bağlantılı riskleri gizleyebilir.')
        # Linked entries known from the published ledger stay viewable next to the upload.
        known = self.history[self.history['posting_id'].isin(set(raw['ref_id'].map(_ref)) - set(raw['posting_id'].map(_id)))]
        lines = pd.concat([raw, known[[c for c in LINE_FIELDS if c in known.columns]]], ignore_index=True) if len(known) else raw
        key = 'u-' + hashlib.sha1(content).hexdigest()[:12]
        self.uploads[key] = Dataset(key, name, result, lines, summarize(lines), result.attrs.get('audit_as_of', ''),
                                    labelled=False, warnings=tuple(warnings))
        self.uploads.move_to_end(key)
        while len(self.uploads) > MAX_UPLOADS:
            self.uploads.popitem(last=False)
        return self.uploads[key]

    # ---- tiers and listing ---------------------------------------------------------------
    def tiers(self, scores: pd.Series) -> pd.Series:
        values = scores.to_numpy(dtype=float)
        tier = np.full(len(values), 'none', dtype=object)
        for key, _, _ in reversed(TIERS):           # lowest threshold first, higher tiers overwrite
            if key in self.thresholds:
                tier[values >= self.thresholds[key]] = key
        return pd.Series(tier, index=scores.index)

    def table(self, dataset: Dataset) -> pd.DataFrame:
        """Queue view: one row per scored entry with tier, channel and listing fields."""
        cached = getattr(dataset, '_table', None)
        if cached is None:
            cached = pd.DataFrame({'score': dataset.scores.score.astype(float), 'detector': dataset.scores.detector.astype(str)})
            cached['tier'] = self.tiers(cached.score)
            cached = cached.join(dataset.summary[['user', 'entered', 'document_date', 'gross', 'line_count', 'ref', 'text']])
            cached['unresolved_reference'] = dataset.scores.get('context_ref_unknown_count', 0) > 0
            dataset._table = cached
        return cached

    def row(self, dataset: Dataset, entry_id: str, item: pd.Series, verdicts: dict) -> dict:
        review = verdicts.get(entry_id)
        return {'entry_id': entry_id, 'score': clean(item.score), 'tier': item.tier,
                'tier_label': TIER_LABELS.get(item.tier), 'detector': item.detector,
                'detector_label': detector_label(item.detector), 'user': clean(item.user),
                'entered': clean(item.entered), 'document_date': clean(item.document_date),
                'gross': clean(item.gross), 'line_count': clean(item.line_count), 'ref': clean(item.ref) or None,
                'text': clean(item.text), 'review': review['verdict'] if review else None}

    def entries(self, key: str, *, tier: str = 'alarm', review: str = 'any', query: str = '',
                sort: str = '-score', page: int = 1, page_size: int = 25) -> dict:
        dataset = self.dataset(key)
        table = self.table(dataset)
        verdicts = reviews.for_dataset(self.reviews_path, key)
        if tier == 'alarm':
            table = table[table.tier.isin(ALARM_TIERS)]
        elif tier in (*TIER_LABELS, 'none'):
            table = table[table.tier.eq(tier)]
        if review in ('open', 'done'):
            done = table.index.isin(list(verdicts))
            table = table[done if review == 'done' else ~done]
        query = query.strip().casefold()
        if query:
            haystack = (table.index.to_series().str.casefold() + ' ' + table.user.astype(str).str.casefold()
                        + ' ' + table.text.astype(str).str.casefold() + ' ' + table.ref.astype(str).str.casefold())
            table = table[haystack.str.contains(query, regex=False).to_numpy()]
        column = sort.lstrip('-')
        if column not in ('score', 'entered', 'gross', 'user'):
            column, sort = 'score', '-score'
        table = table.assign(_id=table.index).sort_values([column, '_id'], ascending=[not sort.startswith('-'), True], kind='mergesort')
        total = len(table)
        page_size = max(1, min(int(page_size), 200))
        page = max(1, int(page))
        chunk = table.iloc[(page - 1) * page_size: page * page_size]
        return {'total': total, 'page': page, 'page_size': page_size,
                'items': [self.row(dataset, str(entry_id), item, verdicts) for entry_id, item in chunk.iterrows()]}

    def summary(self, key: str) -> dict:
        dataset = self.dataset(key)
        table = self.table(dataset)
        verdicts = reviews.for_dataset(self.reviews_path, key)
        alarms = table[table.tier.isin(ALARM_TIERS)]
        month = table.entered.dt.strftime('%Y-%m')
        by_month = pd.DataFrame({'entries': month.value_counts(), 'alarms': month[alarms.index].value_counts()}).fillna(0).sort_index()
        by_user = pd.DataFrame({'entries': table.user.value_counts(), 'alarms': alarms.user.value_counts()}).fillna(0)
        by_user = by_user.sort_values(['alarms', 'entries'], ascending=False).head(8)
        channels = alarms.detector.value_counts()
        top = alarms.assign(_id=alarms.index).sort_values(['score', '_id'], ascending=[False, True]).head(8)
        return {'dataset': {'key': dataset.key, 'name': dataset.name, 'audit_as_of': dataset.audit_as_of,
                            'warnings': list(dataset.warnings)},
                'total': int(len(table)), 'alarms': int(len(alarms)),
                'tiers': {tier: int(table.tier.eq(tier).sum()) for tier in TIER_LABELS if tier in self.thresholds},
                'alarm_gross': clean(alarms.gross.sum()), 'reviewed_alarms': int(alarms.index.isin(list(verdicts)).sum()),
                'unresolved_reference_entries': int(table.unresolved_reference.sum()),
                'by_month': [{'month': index, 'entries': int(row.entries), 'alarms': int(row.alarms)} for index, row in by_month.iterrows()],
                'by_user': [{'user': str(index), 'entries': int(row.entries), 'alarms': int(row.alarms)} for index, row in by_user.iterrows()],
                'by_channel': [{'detector': name, 'name': detector_label(name), 'alarms': int(count)} for name, count in channels.items()],
                'top': [self.row(dataset, str(entry_id), item, verdicts) for entry_id, item in top.iterrows()]}

    # ---- one entry -----------------------------------------------------------------------
    def _linked(self, dataset: Dataset, entry_id: str, relation: str) -> dict:
        table = self.table(dataset)
        known = entry_id in dataset.summary.index
        item = dataset.summary.loc[entry_id] if known else None
        return {'entry_id': entry_id, 'relation': relation, 'available': known,
                'user': clean(item.user) if known else None, 'entered': clean(item.entered) if known else None,
                'gross': clean(item.gross) if known else None,
                'tier': table.tier.get(entry_id) if entry_id in table.index else None,
                'score': clean(table.score.get(entry_id)) if entry_id in table.index else None,
                'lines': dataset.entry_lines(entry_id)}

    def entry(self, key: str, entry_id: str) -> dict:
        dataset = self.dataset(key)
        table = self.table(dataset)
        if entry_id not in table.index:
            raise KeyError(entry_id)
        verdicts = reviews.for_dataset(self.reviews_path, key)
        features = dataset.scores.loc[entry_id]
        explanation = explain_component(features, self.bundle)
        if 'kontrol' in explanation:
            explained = {'kind': 'control', 'note': str(explanation['kontrol'].iloc[0]),
                         'items': [{'name': r['alan'], 'feature': r['özellik'], 'value': clean(r['değer'])}
                                   for _, r in explanation.iterrows()]}
        else:
            explained = {'kind': 'model', 'note': 'Katkılar log-odds birimindedir; skoru açıklar, hukuki gerekçe değildir.',
                         'items': [{'name': r['alan'], 'feature': r['özellik'], 'value': clean(r['değer']),
                                    'contribution': clean(r['model_katkısı'])} for _, r in explanation.iterrows()]}
        row = self.row(dataset, entry_id, table.loc[entry_id], verdicts)
        targets = [row['ref']] if row['ref'] and row['ref'] != entry_id else []
        return {**row, 'dataset': key, 'audit_as_of': dataset.audit_as_of, 'thresholds': self.thresholds,
                'lines': dataset.entry_lines(entry_id),
                'linked': [*(self._linked(dataset, target, 'target') for target in targets),
                           *(self._linked(dataset, source, 'source') for source in dataset.inbound(entry_id) if source != entry_id)],
                'components': [{'detector': name[len('component__'):], 'name': detector_label(name[len('component__'):]),
                                'score': clean(features[name])} for name in features.index if name.startswith('component__')],
                'indicators': [{'key': name, 'name': label, 'value': clean(features[name])}
                               for name, label in FIELD_LABELS.items() if name in features.index],
                'explanation': explained, 'review_detail': verdicts.get(entry_id)}

    def evidence(self, key: str, entry_id: str) -> dict:
        """Hand-off packet for the future reasoning layer; states plainly what has not been done."""
        detail = self.entry(key, entry_id)
        return {'schema_version': '1.0', 'system': 'System 1', 'model': self.model_info(),
                'decision': 'review_required' if detail['tier'] in ALARM_TIERS else 'below_alarm_threshold',
                'legal_violation_confirmed': False, 'fraud_confirmed': False, 'system2_status': 'not_implemented',
                'note': 'Skor kalibre edilmiş hile olasılığı değildir; mevzuat uygulanabilirliği değerlendirilmedi.',
                **{name: detail[name] for name in ['dataset', 'entry_id', 'audit_as_of', 'score', 'tier', 'thresholds',
                                                   'detector', 'components', 'lines', 'linked', 'indicators', 'explanation']}}

    # ---- release and benchmark report ----------------------------------------------------
    def model_info(self) -> dict:
        return {'artifact': self.output.name, 'name': self.bundle.get('model_name'),
                'components': [{'detector': name, 'name': detector_label(name)} for name in self.bundle['model'].models],
                'feature_count': len(self.plan.get('feature_columns', [])), 'tie_break': self.release.get('tie_break')}

    def meta(self) -> dict:
        self.ensure()
        source = self.report.get('dataset', {})
        return {'model': self.model_info(), 'system2_used': False,
                'tiers': [{'key': key, 'name': label, 'mode': mode, 'threshold': self.thresholds[key]}
                          for key, mode, label in TIERS if key in self.thresholds],
                'source': {name: source.get(name) for name in ['name', 'doi', 'license', 'journal_entries', 'posting_lines']},
                'required_fields': FIELDS, 'max_upload_rows': MAX_UPLOAD_ROWS, 'datasets': self.datasets()}

    def _structure(self) -> pd.Series:
        """How each labelled anomaly of the evaluation period relates to its linked entry."""
        cached = getattr(self, '_structure_cache', None)
        if cached is None:
            truth = self.history.drop_duplicates('posting_id').set_index('posting_id')[['label', 'marking']]
            summary, scores = self.evaluation_set.summary, self.evaluation_set.scores
            positives = scores.index[scores.label.eq(1)]
            kinds = {}
            for entry_id in positives:
                partners = [summary.ref.get(entry_id) or None, *self.evaluation_set.inbound(entry_id)]
                partners = [p for p in partners if p and p in summary.index and p != entry_id]
                if not partners:
                    kinds[entry_id] = 'no_partner'
                elif any(summary.user[p] != summary.user[entry_id] for p in partners):
                    kinds[entry_id] = 'user_mismatch'
                else:
                    kinds[entry_id] = 'both_sides' if any(truth.label.get(p, 0) == 1 for p in partners) else 'unchanged'
            cached = self._structure_cache = pd.Series(kinds, dtype=object)
        return cached

    def evaluation(self, tier: str = 'medium') -> dict:
        """Benchmark report of the previously evaluated period. This is the only labelled view."""
        self.ensure()
        dataset, table = self.evaluation_set, self.table(self.evaluation_set)
        scores = dataset.scores
        threshold = self.thresholds.get(tier, self.thresholds['medium'])
        flagged = scores.score.ge(threshold)
        structure = self._structure()
        indistinguishable = structure.index[structure.eq('unchanged') & scores.marking.loc[structure.index].isin(USER_ONLY_TYPES).to_numpy()]
        verdicts: dict = {}

        def listed(mask):
            rows = []
            for entry_id, item in table[mask.to_numpy()].sort_values('score', ascending=False).iterrows():
                marking = int(scores.marking[entry_id])
                rows.append({**self.row(dataset, str(entry_id), item, verdicts), 'marking': marking,
                             'marking_name': TYPE_NAMES.get(marking), 'structure': STRUCTURE_LABELS.get(structure.get(entry_id)),
                             'indistinguishable': entry_id in indistinguishable})
            return rows

        def counts(metrics):
            return {name: metrics[name] for name in ['precision', 'recall', 'f1', 'average_precision',
                                                     'true_positive', 'false_positive', 'false_negative']}

        modes = []
        for key, mode, label in TIERS:
            item = self.report.get('operating_modes', {}).get(mode)
            if item:
                modes.append({'tier': key, 'mode': mode, 'name': item['name'], 'tier_label': label, 'threshold': item['threshold'],
                              'validation': counts(item['validation']), 'test': counts(item['test']),
                              'confidence_95': item['confidence_95'], 'per_type': item['per_type']})
        history = []
        for folder, label in EARLIER_RELEASES:
            path = self.root / 'outputs' / folder / 'benchmark.json'
            if folder == self.output.name or not path.exists():
                continue
            earlier = json.loads(path.read_text(encoding='utf-8'))
            metrics = (earlier['operating_modes']['balanced']['test'] if 'operating_modes' in earlier
                       else earlier['metrics'][earlier['selected_model']])
            history.append({'name': label, 'released': False, **counts(metrics)})
        history.append({'name': 'Yayınlanan sürüm', 'released': True,
                        **counts(self.report['operating_modes']['balanced']['test'])})
        replications = []
        for folder, label in [*EARLIER_RELEASES[2:], (self.output.name, 'Yayınlanan sürüm')]:
            for path in sorted((self.root / 'outputs' / folder).glob('replication*.json')):
                if 'freeze' in path.name or (folder == self.output.name and label != 'Yayınlanan sürüm'):
                    continue
                replica = json.loads(path.read_text(encoding='utf-8'))
                balanced = replica['operating_modes']['balanced']
                replications.append({'seed': replica['seed'], 'name': label, 'released': folder == self.output.name,
                                     'documents': replica['documents'], 'positives': replica['positives'],
                                     **counts(balanced['test']), 'confidence_95': balanced['confidence_95'],
                                     'per_type': balanced['per_type']})
        replications.sort(key=lambda item: (item['seed'], item['released']))
        positives = int(scores.label.sum())
        validation = {name: {k: metrics[k] for k in ['precision', 'recall', 'f1', 'threshold', 'true_positive', 'false_positive', 'false_negative']}
                      for name, metrics in self.plan['validation_metrics'].items()}
        return {'period': '2024 ikinci yarı (fişin en geç giriş zamanına göre)', 'entries': int(len(scores)), 'positives': positives,
                'holdout_note': 'Bu dönem geliştirme sırasında daha önce görüldü; yeni kör test değildir.',
                'tier': tier, 'threshold': threshold, 'modes': modes, 'history': history, 'replications': replications,
                'ceiling': {'positives': positives, 'indistinguishable': int(len(indistinguishable)),
                            'best_possible_true_positive': positives - int(len(indistinguishable)),
                            'structure': {STRUCTURE_LABELS[k]: int(v) for k, v in structure.value_counts().items()}},
                'missed': listed(~flagged & scores.label.eq(1)), 'false_alarms': listed(flagged & scores.label.eq(0)),
                'validation_selection': validation, 'review_budgets': self.report.get('review_budgets', []),
                'controls': {'reference': self.plan.get('control_support_h1'), 'hours': self.plan.get('hours_control_support')},
                'limitations': self.report.get('limitations', []), 'selected_model': self.report.get('selected_model')}
