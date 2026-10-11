"""Read-only view of the released ledger artifacts, plus label-free scoring of uploads.

Operational views (summary, queue, entry detail, evidence) never expose the
publisher's label or marking, and use ``name`` for display texts so a ``label``
key can only ever mean the publisher's. Only :meth:`Workspace.evaluation` reads
labels, for the benchmark report of the previously evaluated period.
"""
from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from ledger_benchmark.advanced import TYPE_NAMES, score_batch
from ledger_benchmark.artifacts import active_output
from ledger_benchmark.context import _id, _ref
from ledger_benchmark.explain import FIELD_LABELS, FIELDS, explain_component

from . import reviews
from .analysis_storage import AnalysisStorage, sha256
from .history import scoped_bundle, visible_evidence
from .inputs import read_lines

# Risk tiers reuse the three operating thresholds frozen on H1; no new cut-offs are invented here.
TIERS = (('high', 'precision', 'Yüksek'), ('medium', 'balanced', 'Orta'), ('watch', 'coverage', 'İzleme'))
TIER_LABELS = {key: label for key, _, label in TIERS}
ALARM_TIERS = ('high', 'medium')
DETECTOR_LABELS = {'reference_consistency': 'Referans tutarlılık kontrolü', 'user_hours': 'Mesai örüntüsü kontrolü'}
LINE_FIELDS = [*FIELDS, 'gl_account_name', 'text']
MAX_UPLOAD_ROWS = 300_000
MAX_UPLOADS = 3
MAX_UPLOAD_BYTES = 40 * 1024 * 1024
EVALUATION = 'evaluation'
# Publisher types that only reassign the user: an entry already owned by that user is left unchanged.
USER_ONLY_TYPES = (2, 3, 4, 5, 6)
STRUCTURE_LABELS = {'unchanged': 'Bağlı normal fişlerle aynı kullanıcı', 'both_sides': 'Bağlı pozitif fişlerle aynı kullanıcı',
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
    x['debit'] = np.where(lines['cd_flag'].astype(str).str.strip().str.upper().eq('D').to_numpy(), np.rint(amount * 100).astype(np.int64), 0)
    x['ref'] = x.ref.where(x.ref.ne(''))
    grouped = x.groupby('entry_id', sort=False)
    summary = grouped.agg(user_count=('user', 'nunique'), entered=('entered', 'max'),
                          document_date=('document_date', 'min'), gross=('debit', 'sum'),
                          line_count=('debit', 'size'))
    summary['gross'] = summary.gross.astype(float) / 100.0
    for column, name in [('user', 'users'), ('ref', 'refs'), ('text', 'texts')]:
        summary[name] = grouped[column].agg(lambda values: tuple(sorted({str(v) for v in values if pd.notna(v) and str(v)})))
    summary['user'] = summary.users.map(lambda values: ' · '.join(values))
    summary['ref'] = summary.refs.map(lambda values: values[0] if len(values) == 1 else '')
    summary['text'] = summary.texts.map(lambda values: ' · '.join(values))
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
    provenance: dict = field(default_factory=dict)
    model_meta: dict = field(default_factory=dict)
    thresholds: dict = field(default_factory=dict)
    bundle: dict | None = field(default=None, repr=False)
    evidence_lines: pd.DataFrame | None = field(default=None, repr=False)
    evidence_summary: pd.DataFrame | None = field(default=None, repr=False)

    def __post_init__(self):
        ids = self.lines['posting_id'].map(_id)
        self._rows = {key: positions for key, positions in ids.groupby(ids, sort=False).indices.items()}
        self.evidence_lines = self.lines if self.evidence_lines is None else self.evidence_lines
        if self.evidence_summary is None:
            self.evidence_summary = summarize(self.evidence_lines) if len(self.evidence_lines) else self.summary.iloc[:0]
        self._inbound = {}
        for source_id, refs in self.evidence_summary.refs.items():
            for target_id in refs:
                if target_id in self.evidence_summary.index:
                    self._inbound.setdefault(target_id, []).append(source_id)

    def entry_lines(self, entry_id: str, *, linked: bool = False) -> list[dict]:
        if linked:
            frame = self.evidence_lines[self.evidence_lines.posting_id.map(_id).eq(entry_id)]
            return [{field: clean(row[field]) for field in LINE_FIELDS if field in frame.columns}
                    for _, row in frame.iterrows()]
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
        self._lock = threading.RLock()
        self._score_lock = threading.Lock()
        self._loaded = False
        self.uploads: OrderedDict[str, Dataset] = OrderedDict()
        self.storage = AnalysisStorage(self.reviews_path.parent / 'ledger_analyses')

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
        self.model_hashes = {key: sha256(self.output / name) for key, name in
                             [('model_sha256', 'models.joblib'), ('development_sha256', 'development.json'),
                              ('policies_sha256', 'operating_points.json')]}
        manifest = self.root / 'outputs' / 'ledger_release.json'
        self.release = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {'output_folder': self.output.name}
        for name in ('model_sha256', 'development_sha256', 'policies_sha256'):
            if name in self.release and self.release[name] != self.model_hashes[name]:
                raise ArtifactsMissing('Aktif sürüm bütünlük kontrolü başarısız: ' + name)
        self.bundle = joblib.load(self.output / 'models.joblib')
        from ledger_benchmark.replication import validate_policies
        try:
            validate_policies(self.bundle, self.policies)
        except ValueError as exc:
            raise ArtifactsMissing(str(exc)) from exc
        if self.plan['selected_model'] != self.bundle['model_name']:
            raise ArtifactsMissing('Model ve geliştirme manifesti uyuşmuyor.')
        thresholds = self.bundle.get('operating_thresholds') or {'balanced': self.bundle['threshold']}
        self.thresholds = {tier: float(thresholds[mode]) for tier, mode, _ in TIERS if mode in thresholds}
        source = self.root / 'outputs' / 'ledger2026' / 'journal_entries_4203.csv'
        from ledger_benchmark.core import CSV_MD5
        if not source.is_file() or hashlib.md5(source.read_bytes()).hexdigest() != CSV_MD5:
            raise ArtifactsMissing('Yayınlanmış muhasebe tarihçesi eksik veya kaynak bütünlük kontrolü başarısız.')
        if self.plan.get('source_md5') != CSV_MD5:
            raise ArtifactsMissing('Model tarihçesi ile sabitlenmiş yayıncı kaynağı uyuşmuyor.')
        self.history = (pd.read_csv(source, sep=';', dtype={'posting_id': str, 'ref_id': str}, low_memory=False)
                        if source.exists() else pd.DataFrame(columns=[*LINE_FIELDS, 'label', 'marking']))
        scores = pd.read_parquet(self.output / 'predictions.parquet').set_index('entry_id')
        scores.index = scores.index.astype(str)
        for name, filename in [('predictions_sha256', 'predictions.parquet'), ('benchmark_sha256', 'benchmark.json')]:
            if name in self.release and self.release[name] != sha256(self.output / filename):
                raise ArtifactsMissing('Aktif değerlendirme bütünlük kontrolü başarısız: ' + name)
        cutoff = pd.Timestamp(self.report.get('audit_as_of') or pd.to_datetime(self.history.entered_date).max())
        source_lines = self.history[self.history.posting_id.map(_id).isin(scores.index)].copy()
        # The full pinned CSV has one immutable version per entry and disjoint
        # TRAIN/H1/H2 IDs. Reuse that verified lineage here; generic uploads
        # still compare actual snapshots in visible_evidence below.
        availability = pd.to_datetime(self.history.entered_date).groupby(self.history.posting_id.map(_id)).max()
        admitted = set(scores.index)
        for reference_name in ('context_reference', 'relation_reference'):
            reference = self.bundle.get(reference_name)
            if reference is not None:
                for key, snapshots in reference.train_documents.items():
                    snapshots = snapshots if isinstance(snapshots, tuple) else (snapshots,)
                    eligible = [snapshot for snapshot in snapshots if snapshot.availability_ns <= cutoff.value]
                    if eligible:
                        latest = max(snapshot.availability_ns for snapshot in eligible)
                        if len({snapshot for snapshot in eligible if snapshot.availability_ns == latest}) == 1:
                            admitted.add(key)
        admitted.intersection_update(availability.index[availability.le(cutoff)])
        if not set(scores.index).issubset(admitted):
            raise ArtifactsMissing('Değerlendirme fişleri kaynak veya denetim kesimiyle uyuşmuyor.')
        display = self.history[self.history.posting_id.map(_id).isin(admitted)]
        display_summary = summarize(display)
        self.evaluation_set = Dataset(EVALUATION, 'Değerlendirme dönemi (2024 ikinci yarı)', scores, source_lines,
                                      display_summary.loc[scores.index], str(cutoff), labelled=True,
                                      provenance={'schema_version': '2.0', 'company_id': 'ledger2026',
                                                  'input_sha256': sha256(source), 'audit_as_of': str(cutoff),
                                                  'history_scope': 'published', 'analysis_id': 'evaluation-' + hashlib.sha256(
                                                      (self.model_hashes['model_sha256'] + sha256(self.output / 'predictions.parquet') + str(cutoff)).encode()).hexdigest(),
                                                  **self.model_hashes,
                                                  'preprocessing_version': self.bundle.get('preprocessing_version', 'legacy_float')},
                                      model_meta=self.model_info(), thresholds=self.thresholds, bundle=self.bundle,
                                      evidence_lines=display, evidence_summary=display_summary)

    # ---- datasets ------------------------------------------------------------------------
    def dataset(self, key: str) -> Dataset:
        self.ensure()
        if key == EVALUATION:
            return self.evaluation_set
        with self._lock:
            if key not in self.uploads:
                try:
                    manifest, lines, evidence, scores = self.storage.load(key)
                except (ValueError, OSError) as exc:
                    raise ArtifactsMissing('Kaydedilmiş analiz açılamadı: ' + str(exc)) from exc
                from ledger_benchmark.artifacts import ALLOWED
                folder = manifest['model']['artifact']
                if folder not in ALLOWED:
                    raise ValueError('Kaydedilmiş analiz model dizini geçersiz.')
                model_path = self.root / 'outputs' / folder / 'models.joblib'
                if not model_path.is_file() or sha256(model_path) != manifest['provenance']['model_sha256']:
                    raise ArtifactsMissing('Bu analiz için sabitlenen model dosyası yok veya değiştirilmiş.')
                bundle = self.bundle if manifest['provenance']['model_sha256'] == self.model_hashes['model_sha256'] else joblib.load(model_path)
                thresholds = {tier: float(bundle['operating_thresholds'][mode]) for tier, mode, _ in TIERS}
                self.uploads[key] = Dataset(key, manifest['name'], scores, lines, summarize(lines), manifest['audit_as_of'],
                                           labelled=False, warnings=tuple(manifest['warnings']),
                                           provenance=manifest['provenance'], model_meta=manifest['model'],
                                           thresholds=thresholds, bundle=bundle, evidence_lines=evidence)
            self.uploads.move_to_end(key)
            while len(self.uploads) > MAX_UPLOADS:
                self.uploads.popitem(last=False)
            return self.uploads[key]

    def datasets(self) -> list[dict]:
        self.ensure()
        return [{'key': EVALUATION, 'name': self.evaluation_set.name, 'entries': len(self.evaluation_set.scores),
                 'audit_as_of': self.evaluation_set.audit_as_of, 'uploaded': False},
                *[{'key': item['key'], 'name': item['name'], 'entries': item['entries'],
                   'audit_as_of': item['audit_as_of'], 'uploaded': True, 'company_id': item['provenance']['company_id']}
                  for item in self.storage.catalog()]]

    def add_upload(self, name: str, content: bytes, as_of: str | None = None,
                   company_id: str = 'external', history_scope: str = 'isolated', progress=None,
                   history_content: bytes | None = None) -> Dataset:
        """Score and persist an immutable complete-entry analysis in an explicit company scope."""
        self.ensure()
        update = progress or (lambda percent, phase: None)
        update(10, 'Girdi ve şirket kapsamı doğrulanıyor')
        if len(content) > MAX_UPLOAD_BYTES:
            raise ValueError('Dosya en fazla 40 MiB olabilir.')
        company_id = company_id.strip()
        if not company_id or len(company_id) > 120:
            raise ValueError('Şirket kimliği 1–120 karakter olmalı.')
        if history_content is not None:
            if history_scope == 'published':
                raise ValueError('Yayınlanmış ve sağlanan tarihçeler aynı analizde birleştirilemez.')
            history_scope = 'supplied'
        elif history_scope == 'supplied':
            raise ValueError('supplied kapsamı için geçmiş CSV dosyası gerekli.')
        bundle = scoped_bundle(self.bundle, history_scope, company_id)
        raw = read_lines(content, company_id)
        history = self.history if history_scope == 'published' else self.history.iloc[:0]
        if history_content is not None:
            history = read_lines(history_content, company_id)
        if history_scope in ('supplied', 'published'):
            from ledger_benchmark.context import with_history as context_history
            from ledger_benchmark.relations import with_history as relation_history
            bundle['context_reference'] = context_history(bundle['context_reference'], history)
            if 'relation_reference' in bundle:
                bundle['relation_reference'] = relation_history(bundle['relation_reference'], history)
        update(25, 'Denetim zamanı ve analiz kimliği sabitleniyor')
        cutoff = pd.Timestamp(as_of) if as_of else None
        if cutoff is None:
            cutoff = pd.to_datetime(raw.entered_date, errors='raise').max()
        if pd.isna(cutoff) or cutoff.tz is not None:
            raise ValueError('Denetim zamanı geçerli ve saat dilimi içermeyen bir tarih olmalı.')
        provenance = {'schema_version': '2.0', 'company_id': company_id, 'audit_as_of': str(cutoff),
                      'input_sha256': hashlib.sha256(content).hexdigest(), 'history_scope': history_scope,
                      'history_sha256': hashlib.sha256(history_content).hexdigest() if history_content is not None else None,
                      'published_history_sha256': (self.evaluation_set.provenance['input_sha256']
                                                   if history_scope == 'published' else None),
                      'company_scope_validation': raw.attrs.get('company_scope_validation', 'operator_declared_only'),
                      'history_company_scope_validation': (history.attrs.get('company_scope_validation', 'operator_declared_only')
                                                           if history_scope == 'supplied' else None),
                      'preprocessing_version': self.bundle.get('preprocessing_version', 'legacy_float'),
                      **self.model_hashes}
        key = 'u-' + hashlib.sha256(json.dumps(provenance, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        provenance['analysis_id'] = key
        if self.storage.path(key).is_dir():
            return self.dataset(key)
        # Libraries may use their own worker pools; bound concurrent scoring rather than duplicating CPU/memory load.
        with self._score_lock:
            update(40, 'Tam fişler ve görünür referanslar puanlanıyor')
            result = score_batch(raw, bundle, as_of=cutoff, mode='balanced').set_index('entry_id')
        result.index = result.index.astype(str)
        warnings = []
        if provenance['company_scope_validation'] == 'operator_declared_only':
            warnings.append('CSV içinde şirket kimliği yok; şirket kapsamı yükleyen kişinin beyanıdır, bağımsız kimlik doğrulaması yapılmadı.')
        if provenance['history_company_scope_validation'] == 'operator_declared_only':
            warnings.append('Geçmiş CSV şirket kimliği taşımıyor; aynı şirkete ait olduğu yükleyenin beyanına dayanır.')
        if history_scope != 'published':
            warnings.append('İşlem geçmişi bu şirket/yükleme ile yalıtıldı; eğitim şirketinin fişleri referans olarak kullanılmadı. Öğrenilmiş normlar sentetik eğitim şirketinden gelir.')
        if 'text' not in raw.columns:
            warnings.append('Açıklama alanı yok; bağlantılı fişlerle açıklama karşılaştırması yapılamadı.')
        unresolved = int(result.context_ref_unknown_count.gt(0).sum())
        if unresolved:
            warnings.append(f'{unresolved} fişin en az bir referansı çözülemedi; eksik geçmiş bağlantılı riskleri gizleyebilir.')
        for column, name in [('account_unseen_mean', 'hesap'), ('user_unseen_mean', 'kullanıcı')]:
            if column in result:
                share = float(result[column].gt(0).mean())
                if share >= .2:
                    warnings.append(f'Fişlerin %{share * 100:.1f} bölümünde eğitimde görülmeyen {name} var. Bu şirketin profili eğitimden farklı; sentetik doğruluk değerleri bu analize aktarılamaz, uzman doğrulaması gerekir.')
        update(75, 'Denetim tarihinde görünür kanıt hazırlanıyor')
        display = visible_evidence(raw, history, bundle, cutoff)
        dataset = Dataset(key, Path(name).name[:200], result, raw, summarize(raw), str(cutoff), labelled=False,
                          warnings=tuple(warnings), provenance=provenance, model_meta=self.model_info(),
                          thresholds=dict(self.thresholds), bundle=self.bundle, evidence_lines=display)
        self.storage.save(dataset, content, history_content)
        update(95, 'Analiz kalıcı depoya kaydedildi')
        with self._lock:
            self.uploads[key] = dataset
            self.uploads.move_to_end(key)
            while len(self.uploads) > MAX_UPLOADS:
                self.uploads.popitem(last=False)
        return dataset

    # ---- tiers and listing ---------------------------------------------------------------
    def tiers(self, scores: pd.Series, thresholds: dict | None = None) -> pd.Series:
        thresholds = self.thresholds if thresholds is None else thresholds
        values = scores.to_numpy(dtype=float)
        tier = np.full(len(values), 'none', dtype=object)
        for key, _, _ in reversed(TIERS):           # lowest threshold first, higher tiers overwrite
            if key in thresholds:
                tier[values >= thresholds[key]] = key
        return pd.Series(tier, index=scores.index)

    def table(self, dataset: Dataset) -> pd.DataFrame:
        """Queue view: one row per scored entry with tier, channel and listing fields."""
        cached = getattr(dataset, '_table', None)
        if cached is None:
            cached = pd.DataFrame({'score': dataset.scores.score.astype(float), 'detector': dataset.scores.detector.astype(str)})
            cached['tier'] = self.tiers(cached.score, dataset.thresholds)
            cached = cached.join(dataset.summary[['user', 'users', 'entered', 'document_date', 'gross', 'line_count', 'ref', 'refs', 'text']])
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
                'refs': list(item.refs), 'users': list(item.users),
                'text': clean(item.text), 'review': review['verdict'] if review else None}

    def review_scope(self, key: str) -> str:
        return self.dataset(key).provenance['analysis_id']

    def entries(self, key: str, *, tier: str = 'alarm', review: str = 'any', query: str = '',
                sort: str = '-score', page: int = 1, page_size: int = 25) -> dict:
        dataset = self.dataset(key)
        table = self.table(dataset)
        verdicts = reviews.for_dataset(self.reviews_path, dataset.provenance['analysis_id'])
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
                        + ' ' + table.text.astype(str).str.casefold() + ' ' + table.refs.astype(str).str.casefold())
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
        verdicts = reviews.for_dataset(self.reviews_path, dataset.provenance['analysis_id'])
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
                'tiers': {tier: int(table.tier.eq(tier).sum()) for tier in TIER_LABELS if tier in dataset.thresholds},
                'alarm_gross': clean(alarms.gross.sum()), 'reviewed_alarms': int(alarms.index.isin(list(verdicts)).sum()),
                'unresolved_reference_entries': int(table.unresolved_reference.sum()),
                'by_month': [{'month': index, 'entries': int(row.entries), 'alarms': int(row.alarms)} for index, row in by_month.iterrows()],
                'by_user': [{'user': str(index), 'entries': int(row.entries), 'alarms': int(row.alarms)} for index, row in by_user.iterrows()],
                'by_channel': [{'detector': name, 'name': detector_label(name), 'alarms': int(count)} for name, count in channels.items()],
                'top': [self.row(dataset, str(entry_id), item, verdicts) for entry_id, item in top.iterrows()]}

    # ---- one entry -----------------------------------------------------------------------
    def _linked(self, dataset: Dataset, entry_id: str, relation: str) -> dict:
        table = self.table(dataset)
        known = entry_id in dataset.evidence_summary.index
        item = dataset.evidence_summary.loc[entry_id] if known else None
        scored_version = False
        if known and entry_id in table.index:
            from ledger_benchmark.context import _entry_snapshots
            source = dataset.lines.iloc[dataset._rows.get(entry_id, [])]
            rendered = dataset.evidence_lines[dataset.evidence_lines.posting_id.map(_id).eq(entry_id)]
            scored_version = _entry_snapshots(source).get(entry_id) == _entry_snapshots(rendered).get(entry_id)
        return {'entry_id': entry_id, 'relation': relation, 'available': known,
                'user': clean(item.user) if known else None, 'entered': clean(item.entered) if known else None,
                'gross': clean(item.gross) if known else None,
                'tier': table.tier.get(entry_id) if scored_version else None,
                'score': clean(table.score.get(entry_id)) if scored_version else None,
                'users': list(item.users) if known else [],
                'availability_status': 'visible_at_audit_cutoff' if known else 'unresolved_or_unavailable_at_cutoff',
                'lines': dataset.entry_lines(entry_id, linked=True)}

    def entry(self, key: str, entry_id: str) -> dict:
        dataset = self.dataset(key)
        table = self.table(dataset)
        if entry_id not in table.index:
            raise KeyError(entry_id)
        verdicts = reviews.for_dataset(self.reviews_path, dataset.provenance['analysis_id'])
        features = dataset.scores.loc[entry_id]
        explanation = explain_component(features, dataset.bundle or self.bundle)
        if 'kontrol' in explanation:
            explained = {'kind': 'control', 'note': str(explanation['kontrol'].iloc[0]),
                         'items': [{'name': r['alan'], 'feature': r['özellik'], 'value': clean(r['değer'])}
                                   for _, r in explanation.iterrows()]}
        else:
            explained = {'kind': 'model', 'note': 'Katkılar log-odds birimindedir; skoru açıklar, hukuki gerekçe değildir.',
                         'items': [{'name': r['alan'], 'feature': r['özellik'], 'value': clean(r['değer']),
                                    'contribution': clean(r['model_katkısı'])} for _, r in explanation.iterrows()]}
        row = self.row(dataset, entry_id, table.loc[entry_id], verdicts)
        targets = [target for target in row['refs'] if target != entry_id]
        return {**row, 'dataset': key, 'audit_as_of': dataset.audit_as_of, 'thresholds': dataset.thresholds,
                'provenance': dataset.provenance, 'warnings': list(dataset.warnings),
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
        dataset = self.dataset(key)
        return {'schema_version': '2.0', 'system': 'System 1', 'model': dataset.model_meta,
                'provenance': dataset.provenance, 'warnings': list(dataset.warnings),
                'decision': 'review_required' if detail['tier'] in ALARM_TIERS else 'below_alarm_threshold',
                'legal_violation_confirmed': False, 'fraud_confirmed': False, 'system2_status': 'not_implemented',
                'note': 'Skor kalibre edilmiş hile olasılığı değildir; mevzuat uygulanabilirliği değerlendirilmedi.',
                **{name: detail[name] for name in ['dataset', 'entry_id', 'audit_as_of', 'score', 'tier', 'thresholds',
                                                   'detector', 'components', 'lines', 'linked', 'indicators', 'explanation']}}

    # ---- release and benchmark report ----------------------------------------------------
    def model_info(self) -> dict:
        return {'artifact': self.output.name, 'name': self.bundle.get('model_name'),
                'components': [{'detector': name, 'name': detector_label(name)} for name in self.bundle['model'].models],
                'feature_count': len(self.plan.get('feature_columns', [])), 'tie_break': self.release.get('tie_break'),
                'preprocessing_version': self.bundle.get('preprocessing_version', 'legacy_float'), **self.model_hashes}

    def meta(self) -> dict:
        self.ensure()
        source = self.report.get('dataset', {})
        return {'model': self.model_info(), 'system2_used': False,
                'tiers': [{'key': key, 'name': label, 'mode': mode, 'threshold': self.thresholds[key]}
                          for key, mode, label in TIERS if key in self.thresholds],
                'source': {name: source.get(name) for name in ['name', 'doi', 'license', 'journal_entries', 'posting_lines']},
                'required_fields': FIELDS, 'max_upload_rows': MAX_UPLOAD_ROWS, 'max_upload_bytes': MAX_UPLOAD_BYTES,
                'max_persisted_analyses': 200, 'max_persisted_bytes': 2 * 1024 ** 3,
                'history_scopes': ['isolated', 'supplied', 'published'], 'datasets': self.datasets()}

    def _structure(self) -> pd.Series:
        """How each labelled anomaly of the evaluation period relates to its linked entry."""
        cached = getattr(self, '_structure_cache', None)
        if cached is None:
            truth = self.history.drop_duplicates('posting_id').set_index('posting_id')[['label', 'marking']]
            summary, scores = self.evaluation_set.evidence_summary, self.evaluation_set.scores
            positives = scores.index[scores.label.eq(1)]
            kinds = {}
            for entry_id in positives:
                partners = [*summary.refs.get(entry_id, ()), *self.evaluation_set.inbound(entry_id)]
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
        same_user_unilateral = structure.index[structure.eq('unchanged') & scores.marking.loc[structure.index].isin(USER_ONLY_TYPES).to_numpy()]
        verdicts: dict = {}

        def listed(mask):
            rows = []
            for entry_id, item in table[mask.to_numpy()].sort_values('score', ascending=False).iterrows():
                marking = int(scores.marking[entry_id])
                rows.append({**self.row(dataset, str(entry_id), item, verdicts), 'marking': marking,
                             'marking_name': TYPE_NAMES.get(marking), 'structure': STRUCTURE_LABELS.get(structure.get(entry_id)),
                             'same_user_unilateral': entry_id in same_user_unilateral})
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
                'structure_diagnostic': {'positives': positives, 'same_user_unilateral_count': int(len(same_user_unilateral)),
                            'is_proven_recall_bound': False,
                            'note': 'Bağlantı ve kullanıcı eşitliği bir tanıdır; alanların değişmediğini veya recall üst sınırını kanıtlamaz. Hiçbir pozitif değerlendirmeden çıkarılmadı.',
                            'structure': {STRUCTURE_LABELS[k]: int(v) for k, v in structure.value_counts().items()}},
                'missed': listed(~flagged & scores.label.eq(1)), 'false_alarms': listed(flagged & scores.label.eq(0)),
                'validation_selection': validation, 'review_budgets': self.report.get('review_budgets', []),
                'controls': {'reference': self.plan.get('control_support_h1'), 'hours': self.plan.get('hours_control_support')},
                'limitations': self.report.get('limitations', []), 'selected_model': self.report.get('selected_model')}
