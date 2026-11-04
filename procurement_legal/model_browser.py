"""Cached, answer-free browsing of all locked V3 test predictions.

Only prediction columns and their published hashes are used. Ground-truth files
and evaluation labels are never needed for operational filtering.
"""
from functools import lru_cache
from pathlib import Path
import json
import hashlib

import numpy as np
import pandas as pd
from payables_model.metrics import decode
from payables_model_v3 import core, pipeline

CLASSES = pipeline.CLASSES
VIEWS = ('all', 'alarms', 'without_alarm')


class PageOutOfRange(ValueError):
    pass


class InvalidModelFilter(ValueError):
    pass


def sha(path):
    hasher = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            hasher.update(block)
    return hasher.hexdigest()


def signature(path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def read(path):
    return json.loads(path.read_bytes())


@lru_cache(maxsize=2)
def _decoded(root, source, profile, threshold, lock_sha, entries):
    frames = []
    for cohort, path_text, expected_sha, expected_rows, before in entries:
        path = Path(path_text)
        if signature(path) != before or sha(path) != expected_sha:
            raise ValueError('prediction_integrity_failed')
        columns = [f'{profile}_11__{c}' for c in CLASSES]
        p = pd.read_parquet(path, columns=columns)
        if len(p) != expected_rows or not p.index.is_unique or any(
                not isinstance(i, str) or not i or len(i) > 120 or '\n' in i or '\r' in i for i in p.index):
            raise ValueError('invalid_prediction_index')
        d = decode(p.to_numpy(float), np.repeat(source, len(p)), threshold)
        frames.append(pd.DataFrame({'cohort': cohort, 'case_id': p.index, 'score': d['score'],
            'alarm': d['alarm'], 'predicted_class': [CLASSES[i] if i >= 0 else 'insufficient_evidence' for i in d['decision']]}))
        if signature(path) != before:
            raise ValueError('prediction_changed_during_read')
    return pd.concat(frames, ignore_index=True).sort_values(
        ['score', 'cohort', 'case_id'], ascending=[False, True, True], kind='stable')


def browse(root, source='synb2b', family='all', view='alarms', query='', cohort='', page=1, limit=20):
    if source not in core.KINDS or family not in ('all', *CLASSES, 'insufficient_evidence') or view not in VIEWS:
        raise InvalidModelFilter('invalid_prediction_filter')
    query = query.strip()
    if len(query) > 120 or page < 1 or not 1 <= limit <= 50:
        raise InvalidModelFilter('invalid_prediction_page')
    root = Path(root).resolve()
    report = pipeline.verify(root)  # Metadata/code are reverified even on a cache hit.
    published = root/'docs/benchmarks'/core.VERSION
    pub, frozen, lock = [read(published/name) for name in ('publication.json', 'freeze.json', 'prediction_lock.json')]
    if (sha(published/'freeze.json') != report['freeze_sha256']
            or sha(published/'prediction_lock.json') != report['prediction_lock_sha256']
            or lock['freeze_sha256'] != report['freeze_sha256']):
        raise ValueError('published_prediction_lock_mismatch')
    profile = report['selected_profile'] if source == 'synb2b' else 'retained_v2'
    threshold = frozen['fits'][profile+'_11']['threshold']
    worlds = {f"{w['kind']}_{w['seed']}": w['records'] for w in report['worlds']}
    entries = []
    for kind, seed in core.cohorts('test'):
        if kind != source:
            continue
        key = f'{kind}_{seed}'; relative = f'worlds/{key}/predictions.parquet'
        expected = pub['local_artifacts'][relative]
        if lock['artifacts'][relative] != expected:
            raise ValueError('published_prediction_hash_mismatch')
        path = root/'outputs'/core.VERSION/relative
        entries.append((key, str(path), expected, worlds[key], signature(path)))
    cohort_ids = [e[0] for e in entries]
    if cohort and cohort not in cohort_ids:
        raise InvalidModelFilter('invalid_source_cohort')
    data = _decoded(str(root), source, profile, threshold, report['prediction_lock_sha256'], tuple(entries))
    if any(signature(Path(e[1])) != e[4] for e in entries):
        raise ValueError('prediction_changed_during_read')
    mask = pd.Series(True, index=data.index)
    if view != 'all':
        mask &= data.alarm.eq(view == 'alarms')
    if family != 'all':
        mask &= data.predicted_class.eq(family)
    if query:
        mask &= data.case_id.str.contains(query, case=False, regex=False)
    if cohort:
        mask &= data.cohort.eq(cohort)
    selected = data.loc[mask]; total = len(selected); pages = max(1, (total+limit-1)//limit)
    if page > pages:
        raise PageOutOfRange('Bu filtre için sayfa yok; ilk sayfadan başlayın.')
    return {'version': core.VERSION, 'source': source, 'family': family, 'view': view, 'query': query,
        'cohort': cohort, 'cohorts': cohort_ids, 'selected_profile': profile, 'display_seed': 11,
        'synthetic': True, 'legal_labels_available': False, 'source_records': len(data),
        'prediction_lock_sha256': report['prediction_lock_sha256'], 'total': total,
        'page': page, 'limit': limit, 'pages': pages,
        'rows': json.loads(selected.iloc[(page-1)*limit:page*limit].to_json(orient='records', double_precision=15))}
