"""Read the author's pinned R dataset as data only; never runs an R program."""
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
import requests

from general_benchmark.source import digest

COMMIT = 'c19cb08742040b245b1c5c03069ccbe5643aff72'
BASE = f'https://raw.githubusercontent.com/ltorgo/DMwR2/{COMMIT}/'
FILES = {
    'sales.RData': ('data/sales.RData', 2473410, 'a79706f38bcd4c50c21f6f837dbc72f5b85620a465059daf5470c6d8cc6af543'),
    'sales.Rd': ('man/sales.Rd', 819, 'b965d0841794e1903c566234cc5cf0e716b82839870063a0a62abc0b9d6deeca'),
    'DESCRIPTION': ('DESCRIPTION', 702, 'e31921d11b2667e968ca829a4671a75f2d2dd3d16c6d1b33ec2b62a039b93abb'),
}
KEYS = ['ID', 'Prod', 'Quant', 'Val']


def canonical_labels(frame):
    labelled = frame.loc[frame.Insp.isin(['ok', 'fraud'])].copy()
    conflict = labelled.groupby(KEYS, dropna=False, observed=True).Insp.transform('nunique').gt(1)
    ambiguous_rows = int(conflict.sum())
    ambiguous_groups = len(labelled.loc[conflict].drop_duplicates(KEYS))
    unambiguous = labelled.loc[~conflict]
    canonical = unambiguous.drop_duplicates(KEYS, keep='first').copy()
    canonical['label'] = canonical.Insp.eq('fraud').astype(int)
    return canonical, {'raw_rows': len(frame), 'labelled_before_cleaning': len(labelled),
        'unlabelled_rows': int(frame.Insp.eq('unkn').sum()), 'ambiguous_input_groups': ambiguous_groups,
        'ambiguous_labelled_rows_excluded': ambiguous_rows,
        'same_label_duplicate_rows_excluded': len(unambiguous) - len(canonical),
        'canonical_labelled_rows': len(canonical), 'canonical_fraud': int(canonical.label.sum()),
        'canonical_ok': int(canonical.label.eq(0).sum()), 'labelled_salespeople': int(canonical.ID.nunique())}


def obtain(root):
    folder = Path(root) / 'data/sales_audit/raw'
    for name, (remote, size, checksum) in FILES.items():
        path = folder / name
        if not path.exists():
            response = requests.get(BASE + remote, timeout=60)
            response.raise_for_status()
            import hashlib
            if len(response.content) != size or hashlib.sha256(response.content).hexdigest() != checksum:
                raise ValueError('Sales source download differs')
            folder.mkdir(parents=True, exist_ok=True)
            path.write_bytes(response.content)
        if path.stat().st_size != size or digest(path) != checksum:
            raise ValueError('Sales source differs: ' + name)
    # Optional dependency only for explicit preparation/replay, never an API request.
    import rdata
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Missing constructor for R class')
        frame = rdata.read_rda(folder / 'sales.RData')['sales']
    if list(frame.columns) != KEYS + ['Insp'] or len(frame) != 401146:
        raise ValueError('Sales schema differs')
    frame = frame.copy()
    frame['source_row'] = np.arange(1, len(frame) + 1)
    for name in ['ID', 'Prod', 'Insp']:
        frame[name] = frame[name].astype(str)
    for name in ['Quant', 'Val']:
        frame[name] = frame[name].astype(float)
    if frame.Insp.value_counts().to_dict() != {'unkn': 385414, 'ok': 14462, 'fraud': 1270} or np.isinf(frame[['Quant', 'Val']]).any().any():
        raise ValueError('Sales label counts or numeric values differ')
    canonical, audit = canonical_labels(frame)
    if (len(canonical), int(canonical.label.sum()), audit['ambiguous_input_groups']) != (13248, 1267, 2):
        raise ValueError('Sales canonical cohort differs')
    return frame, canonical, audit
