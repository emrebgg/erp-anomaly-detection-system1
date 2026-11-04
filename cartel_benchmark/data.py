"""Load the pinned labeled cache and apply only the publisher's declared filters.

Unknown labels (``<NA>``) are preserved as unknown.  They are never converted to
negatives; they simply do not enter model fitting or evaluation.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import core

REQUIRED_COLUMNS = (
    'row_id', 'country', 'tender_year', 'buyer_id', 'bidder_id', 'main_cpv_2',
    'main_cpv_3', 'main_cpv_3x', 'main_cpv_4',
    *core.DATE_COLUMNS,
    'cartel_id', 'is_cartel', 'bid_iswinning', 'lot_bidscount', 'singleb',
    'bid_isconsortium', 'bid_issubcontracted', 'bid_price',
    'lot_estimatedprice', 'tender_estimatedprice', 'tender_finalprice',
)
NUMERIC_COLUMNS = (
    'lot_bidscount', 'singleb', 'bid_price', 'lot_estimatedprice',
    'tender_estimatedprice', 'tender_finalprice', 'tender_year',
)


def _nullable_bool(series, name):
    if isinstance(series.dtype, pd.BooleanDtype):
        return series
    mapped = series.map({True: True, False: False, 1: True, 0: False,
                         'TRUE': True, 'FALSE': False, 'True': True, 'False': False})
    if mapped.isna().sum() != series.isna().sum():
        raise ValueError(f'{name} must contain only true/false or missing values')
    return mapped.astype('boolean')


def validate_raw(frame):
    if not isinstance(frame, pd.DataFrame) or not len(frame):
        raise ValueError('Pinned source must be a nonempty dataframe')
    if frame.columns.has_duplicates:
        raise ValueError('Duplicate source columns')
    missing = sorted(set(REQUIRED_COLUMNS) - set(frame.columns))
    if missing:
        raise ValueError('Pinned source is missing columns: ' + ', '.join(missing))
    if frame.row_id.isna().any() or frame.row_id.duplicated().any():
        raise ValueError('row_id must be nonmissing and unique')
    return frame


def source(root):
    root = Path(root).resolve()
    manifest_path = root / core.DATA_MANIFEST_REL
    if not manifest_path.is_file():
        raise FileNotFoundError('Pinned cache manifest is missing: ' + str(manifest_path))
    manifest = core.read(manifest_path)
    entry = manifest.get('files', {}).get('cartels_labeled.parquet')
    if not isinstance(entry, dict) or not entry.get('sha256'):
        raise ValueError('Manifest has no cartels_labeled.parquet checksum')
    path = root / core.DATA_REL
    if not path.is_file():
        raise FileNotFoundError('Pinned labeled cache is missing: ' + str(path))
    actual = core.sha(path)
    if actual != entry['sha256']:
        raise ValueError('Pinned labeled cache SHA256 differs from manifest')
    return path, manifest, actual


def load_pinned(root):
    path, manifest, checksum = source(root)
    frame = pd.read_parquet(path)
    validate_raw(frame)
    entry = manifest['files']['cartels_labeled.parquet']
    if 'rows' in entry and len(frame) != int(entry['rows']):
        raise ValueError('Pinned labeled cache row count differs from manifest')
    return frame, manifest, checksum


def filter_frame(frame):
    """Apply losing-bid and period filters, then preserve unknown labels.

    Publisher reference (``cartels_main_code.txt``):
      * lines 160-163: remove losing HU/SE/PT bid rows,
      * line 168: remove tender_year 2022.
    """
    validate_raw(frame)
    labels = _nullable_bool(frame['is_cartel'], 'is_cartel')
    winning = _nullable_bool(frame['bid_iswinning'], 'bid_iswinning')

    losing = frame['country'].isin(core.LOSING_COUNTRIES) & winning.eq(False).fillna(False)
    period = frame['tender_year'].eq(core.EXCLUDED_YEAR)
    keep = ~(losing | period)
    kept = frame.loc[keep].copy()
    kept['is_cartel'] = labels.loc[keep].array
    kept['bid_iswinning'] = winning.loc[keep].array
    kept = kept.drop(columns=list(core.DATE_COLUMNS)).reset_index(drop=True)

    if kept.row_id.isna().any() or kept.row_id.duplicated().any():
        raise ValueError('row_id must be nonmissing and unique after filtering')
    known = kept['is_cartel'].notna()
    groups = kept.loc[known, 'cartel_id'].astype('string')
    if groups.isna().any() or groups.str.strip().eq('').any():
        raise ValueError('Every labeled row must have a nonmissing cartel group')
    if kept.loc[known, 'cartel_id'].nunique() < 2:
        raise ValueError('At least two cartel groups are required')

    group_labels = kept.loc[known].groupby('cartel_id', dropna=False)['is_cartel'].nunique()
    audit = {
        'raw_rows': int(len(frame)),
        'losing_bid_rows_removed': int(losing.sum()),
        'excluded_2022_rows_removed': int(period.sum()),
        'rows_after_filters': int(len(kept)),
        'labeled_rows': int(known.sum()),
        'unknown_label_rows': int((~known).sum()),
        'positive_rows': int(kept.loc[known, 'is_cartel'].sum()),
        'negative_rows': int((~kept.loc[known, 'is_cartel']).sum()),
        'cartel_groups': int(len(group_labels)),
        'mixed_label_groups': int((group_labels > 1).sum()),
        'excluded_date_columns': list(core.DATE_COLUMNS),
        'filters': {
            'losing': 'remove rows in HU/SE/PT with bid_iswinning == FALSE (explicit false only; missing stays missing)',
            'period': 'remove tender_year == 2022',
            'labels': 'keep is_cartel missing as unknown; never relabel unlabeled rows as negatives',
        },
    }
    return kept, audit


def labels_for(frame, row_ids):
    """Return bool labels in requested order; unknown labels are not evaluable."""
    if frame.row_id.duplicated().any():
        raise ValueError('row_id must be unique')
    requested = pd.Index(row_ids)
    if requested.has_duplicates:
        raise ValueError('Requested row identities contain duplicates')
    values = frame.set_index('row_id').reindex(requested)['is_cartel']
    if values.isna().any():
        raise ValueError('Unknown or missing label for requested row identity')
    return np.asarray(values, dtype=bool)
