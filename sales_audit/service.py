"""Read-only views of the verified, frozen sales inspection experiment."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .pipeline import VERSION, verify


def sales_report(root):
    root = Path(root)
    report = verify(root, root / 'outputs' / VERSION)
    if report['version'] != VERSION or report['primary_method'] != 'profile_catboost':
        raise ValueError('Sales audit report version differs')
    return report


def sales_cases(root, outcome='all', page=1, limit=20):
    return case_page(root, sales_report(root), VERSION, outcome, page, limit)


def case_page(root, report, version, outcome='all', page=1, limit=20, change='all'):
    if outcome not in ['all', 'tp', 'fp', 'fn', 'tn'] or page < 1 or not 1 <= limit <= 100:
        raise ValueError('Invalid sales audit case filter')
    if report['version'] != version or change not in ['all', 'new_tp', 'lost_tp', 'new_fp', 'removed_fp']:
        raise ValueError('Invalid sales audit case version/change')
    cases = pd.read_parquet(Path(root) / 'outputs' / version / 'cases.parquet')
    run = next(row for row in report['runs'] if row['seed'] == report['case_seed'])
    metrics = run['metrics'][report['primary_point']][report['primary_method']]
    counts = {name: int(cases.outcome.eq(name).sum()) for name in ['tp', 'fp', 'fn', 'tn']}
    flags = cases.score.to_numpy() >= cases.threshold.to_numpy()
    y = cases.label.to_numpy()
    expected = np.select([flags & (y == 1), flags & (y == 0), ~flags & (y == 1)], ['tp', 'fp', 'fn'], default='tn')
    if (len(cases) != report['role_audit']['test']['rows'] or not cases.source_row.is_unique
            or not np.isin(y, [0, 1]).all() or not np.isfinite(cases[['score', 'threshold']].to_numpy()).all()
            or not np.array_equal(cases.outcome.to_numpy(), expected)
            or counts != {key: metrics[key] for key in counts}
            or not cases.threshold.eq(metrics['threshold']).all()):
        raise ValueError('Sales case evidence differs from frozen report')
    change_counts = None
    if 'comparison_vs_v1' in report:
        previous = cases.previous_score.to_numpy() >= cases.previous_threshold.to_numpy()
        expected_change = np.select([flags & ~previous & (y == 1), ~flags & previous & (y == 1),
            flags & ~previous & (y == 0), ~flags & previous & (y == 0)],
            ['new_tp', 'lost_tp', 'new_fp', 'removed_fp'], default='same')
        change_counts = {key: int(cases.change.eq(key).sum()) for key in ['new_tp', 'lost_tp', 'new_fp', 'removed_fp']}
        if not np.array_equal(expected_change, cases.change.to_numpy()) or change_counts != run['changes_vs_v1']:
            raise ValueError('Sales case changes differ from V1 comparison')
    elif change != 'all':
        raise ValueError('V1 has no previous-version comparison')
    selected = cases if outcome == 'all' else cases.loc[cases.outcome.eq(outcome)]
    if change != 'all':
        selected = selected.loc[selected.change.eq(change)]
    selected = selected.sort_values(['score', 'source_row'], ascending=[False, True], kind='stable')
    # pandas converts missing numeric fields to JSON null, never NaN/Infinity.
    rows = json.loads(selected.iloc[(page - 1) * limit:page * limit].to_json(orient='records', double_precision=15))
    return {'version': version, 'case_seed': report['case_seed'], 'primary_point': report['primary_point'],
        'outcome': outcome, 'page': page, 'limit': limit, 'total': len(selected), 'counts': counts, 'rows': rows,
        'change': change, 'change_counts': change_counts}
