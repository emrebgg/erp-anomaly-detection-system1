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
    if outcome not in ['all', 'tp', 'fp', 'fn', 'tn'] or page < 1 or not 1 <= limit <= 100:
        raise ValueError('Invalid sales audit case filter')
    report = sales_report(root)
    cases = pd.read_parquet(Path(root) / 'outputs' / VERSION / 'cases.parquet')
    run = next(row for row in report['runs'] if row['seed'] == report['case_seed'])
    metrics = run['metrics'][report['primary_point']][report['primary_method']]
    counts = {name: int(cases.outcome.eq(name).sum()) for name in ['tp', 'fp', 'fn', 'tn']}
    flags = cases.score.to_numpy() >= cases.threshold.to_numpy()
    y = cases.label.to_numpy()
    expected = np.select([flags & (y == 1), flags & (y == 0), ~flags & (y == 1)], ['tp', 'fp', 'fn'], default='tn')
    if (len(cases) != report['role_audit']['test']['rows'] or not cases.source_row.is_unique
            or not np.array_equal(cases.outcome.to_numpy(), expected)
            or counts != {key: metrics[key] for key in counts}
            or not cases.threshold.eq(metrics['threshold']).all()):
        raise ValueError('Sales case evidence differs from frozen report')
    selected = cases if outcome == 'all' else cases.loc[cases.outcome.eq(outcome)]
    selected = selected.sort_values(['score', 'source_row'], ascending=[False, True], kind='stable')
    # pandas converts missing numeric fields to JSON null, never NaN/Infinity.
    rows = json.loads(selected.iloc[(page - 1) * limit:page * limit].to_json(orient='records', double_precision=15))
    return {'version': VERSION, 'case_seed': report['case_seed'], 'primary_point': report['primary_point'],
        'outcome': outcome, 'page': page, 'limit': limit, 'total': len(selected), 'counts': counts, 'rows': rows}
