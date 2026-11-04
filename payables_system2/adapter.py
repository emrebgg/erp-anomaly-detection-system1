"""Read frozen V3 decisions separately from evaluator labels and operational evidence."""
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
import pandas as pd

from finrca_benchmark.core import read
from payables_model import evidence, metrics
from payables_model_v3 import core, service, pipeline

from .protocol import CLASSES, canonical, digest, routed


class Population:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.frames, self.folders = {}, {}
        rows = []
        for source, seed in core.cohorts('test'):
            cohort = f'{source}_{seed}'
            _, out, folder, _, report = service.context(self.root, cohort)
            frozen = read(out / 'freeze.json')
            profile = report['selected_profile'] if source == 'synb2b' else 'retained_v2'
            name = f'{profile}_11'
            threshold = frozen['fits'][name]['threshold']
            p = pd.read_parquet(folder / 'predictions.parquet', columns=[name+'__'+c for c in CLASSES])
            if not p.index.is_unique:
                raise ValueError('Population identities must be unique')
            d = metrics.decode(p.to_numpy(float), np.repeat(source, len(p)), threshold)
            frame = pd.DataFrame({'source': source, 'cohort': cohort, 'identity': p.index.astype(str),
                'score': d['score'], 'threshold': threshold, 'available': d['available'],
                'baseline_alarm': d['alarm'],
                'baseline_class': [CLASSES[i] if i >= 0 else 'insufficient_evidence' for i in d['decision']]})
            frame['stratum'] = np.where(frame.baseline_alarm, 'alarm',
                np.where((frame.score >= .5*threshold) | ~frame.available, 'review', 'low'))
            rows.append(frame)
            self.folders[cohort] = folder
        self.rows = pd.concat(rows, ignore_index=True)
        self.baseline_lock = report['prediction_lock_sha256']

    def payload(self, row):
        folder = self.folders[row['cohort']]
        if row['source'] == 'synb2b':
            records, truncated = evidence.syn_records(folder, row['identity'])
            primary = {'primary_entity_type': 'invoice', 'primary_entity_id': row['identity']}
        else:
            if row['cohort'] not in self.frames:
                self.frames[row['cohort']] = {r['case_id']: r for r in read(folder / 'routes.json')}
            route = self.frames[row['cohort']][row['identity']]
            primary = {k: route[k] for k in ['primary_entity_type', 'primary_entity_id']}
            records, truncated = evidence.fin_records(folder, primary)
        # Allocation rows need composite identities; one payment can fund several invoices.
        for record in records:
            if record['table'] == 'payment_allocations':
                record['record_id'] = record['fields']['payment_id']+'|'+record['fields']['invoice_id']
        primary_rows = [r for r in records if r['role'] == 'primary']
        if not primary_rows:
            raise ValueError('Primary operational evidence is missing')
        groups = defaultdict(deque)
        for record in records:
            if record['role'] != 'primary':
                groups[record['table']].append(record)
        chosen = list(primary_rows)
        # Preserve table diversity rather than truncating all later tables away.
        while groups and len(chosen) < 60:
            for table in list(groups):
                record = groups[table].popleft()
                if len(canonical(chosen+[record])) <= 26000:
                    chosen.append(record)
                if not groups[table]:
                    del groups[table]
                if len(chosen) >= 60:
                    break
        supported = CLASSES if row['source'] == 'finrca' else ['normal', 'invoice_repeat', 'account_matching', 'outside']
        payload = {'source': row['source'], 'primary_record': primary, 'supported_classes': supported,
            'records': chosen, 'retrieval': {'complete_required_evidence_verified': False,
                'truncated_tables': truncated, 'additional_records_omitted': len(records)-len(chosen)},
            'time_policy': 'strictly_prior_event_time' if row['source'] == 'synb2b' else 'retrospective_snapshot'}
        evidence.assert_no_answers(payload)
        return payload

    def labels(self):
        """Called only by evaluation after inference has been locked."""
        labels = {}
        for cohort, frame in self.rows.groupby('cohort', sort=True):
            y, _ = pipeline.v1.target_labels(self.folders[cohort], frame.identity.to_numpy(), frame.source.iloc[0])
            labels.update({(cohort, identity): CLASSES[int(value)] for identity, value in zip(frame.identity, y)})
        return labels


def sample_population(rows, size=100, seed=2209):
    """Stratify on source/cohort/ML band only; every nonempty cell has positive probability."""
    if not 1 <= size <= 2000:
        raise ValueError('Pilot size must be between1 and2000')
    groups = [(key, frame) for key, frame in rows.groupby(['source', 'cohort', 'stratum'], sort=True)]
    if size < len(groups):
        raise ValueError(f'At least {len(groups)} records are needed to cover every sampling cell')
    size = min(size, len(rows))
    allocation = np.ones(len(groups), dtype=int)
    while allocation.sum() < size:
        for i, (_, frame) in enumerate(groups):
            if allocation.sum() == size:
                break
            if allocation[i] < len(frame):
                allocation[i] += 1
    rng = np.random.default_rng(seed)
    sampled, cells = [], []
    for (key, frame), n in zip(groups, allocation):
        selected = frame.iloc[rng.choice(len(frame), int(n), replace=False)]
        cells.append({'source': key[0], 'cohort': key[1], 'stratum': key[2], 'population': len(frame), 'sample': int(n)})
        for row in selected.to_dict('records'):
            row.update(sample_id=digest({'cohort': row['cohort'], 'identity': row['identity']})[:24],
                       inclusion_probability=float(n)/len(frame), weight=len(frame)/float(n))
            row['routed'] = routed(row)
            sampled.append(row)
    sampled.sort(key=lambda r: r['sample_id'])
    return sampled, cells
