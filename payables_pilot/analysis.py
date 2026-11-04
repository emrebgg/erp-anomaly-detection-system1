"""Descriptive metrics; no fitting, threshold search or label-driven ranking."""
import math

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from .core import FAMILIES, METHODS, SOURCES


def counts(rows, method):
    selected = rows.loc[rows.scope.ne('outside')]
    y = selected.y.eq(1)
    alarm = selected[method + '_alarm']
    tp, fp = int((y & alarm).sum()), int((~y & alarm).sum())
    fn, tn = int((y & ~alarm).sum()), int((~y & ~alarm).sum())
    return {'cases': len(selected), 'positives': int(y.sum()), 'normal': int((~y).sum()),
        'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
        'precision': tp / (tp + fp) if tp + fp else None,
        'recall': tp / (tp + fn) if tp + fn else None,
        'average_precision': float(average_precision_score(y, selected[method + '_score'])) if y.any() and (~y).any() else None,
        'false_alarms_per_10000_normal': fp / int((~y).sum()) * 10000 if (~y).any() else None,
        'outside_cases': int(rows.scope.eq('outside').sum()),
        'outside_alarms': int((rows.scope.eq('outside') & rows[method + '_alarm']).sum()),
        'all_cases': len(rows), 'all_alarms': int(rows[method + '_alarm'].sum()),
        'all_alarm_share': float(rows[method + '_alarm'].mean()) if len(rows) else None}


def capacity(rows, method, share):
    """Rank ALL source records within each world, before consulting labels."""
    if not 0 < share <= 1:
        raise ValueError('Capacity must be in (0, 1]')
    selected = []
    for _, cohort in rows.groupby('cohort', sort=True):
        k = math.ceil(len(cohort) * share)
        selected.append(cohort.sort_values([method + '_score', 'case_id'], ascending=[False, True], kind='stable').iloc[:k])
    queue = pd.concat(selected) if selected else rows.iloc[:0]
    positives = int(rows.scope.eq('target').sum())
    found = int(queue.scope.eq('target').sum())
    return {'share': share, 'reviewed': len(queue), 'all_records': len(rows),
        'target_found': found, 'target_positives': positives,
        'target_detection': found / positives if positives else None,
        'normal_reviewed': int(queue.scope.eq('normal').sum()),
        'outside_reviewed': int(queue.scope.eq('outside').sum())}


def summarize(rows):
    result = []
    for source in SOURCES:
        source_rows = rows.loc[rows.source.eq(source)]
        if not len(source_rows):
            raise ValueError('Both sources are required')
        models = {}
        for method in METHODS:
            families = []
            for family in FAMILIES:
                subset = source_rows.loc[source_rows.family.eq(family['id'])]
                positives = len(subset)
                found = int(subset[method + '_alarm'].sum())
                families.append({'id': family['id'], 'positives': positives, 'found': found,
                    'missed': positives - found, 'recall': found / positives if positives else None,
                    'measured': bool(positives)})
            models[method] = {'metrics': counts(source_rows, method), 'families': families,
                'capacities': [capacity(source_rows, method, p) for p in (.01, .05)],
                'cohorts': [{'cohort': name, 'metrics': counts(part, method)} for name, part in source_rows.groupby('cohort', sort=True)]}
        result.append({'source': source, 'models': models})
    return result


def validate_scores(rows):
    if rows.empty or rows[['cohort', 'case_id']].duplicated().any():
        raise ValueError('Empty or duplicate evaluation identities')
    for method in METHODS:
        values = rows[method + '_score'].to_numpy(float)
        if not np.isfinite(values).all() or ((values < 0) | (values > 1)).any():
            raise ValueError('All retained scores must be finite and within [0,1]')
        if rows[method + '_alarm'].dtype != bool:
            raise ValueError('Frozen decisions must be explicit booleans')
