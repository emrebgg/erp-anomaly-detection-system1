"""Pinned external SynB2B-Fraud source; labels never become predictors."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import requests

SOURCE_URL = 'https://zenodo.org/api/records/21668281/files/synb2b_fraud.parquet/content'
SOURCE_PAGE = 'https://zenodo.org/records/21668281'
SOURCE_SHA256 = '00d63a34e5658d989671c2603990fb76644fce70aae9e735296173108823509b'
SOURCE_MD5 = '058e0c2c30476a615f59b2d334a80fb2'
SOURCE_BYTES = 4_455_339
SOURCE_PATH = 'data/synb2b/raw/synb2b_fraud.parquet'
RAW_COLUMNS = ['transaction_id', 'invoice_id', 'timestamp', 'datetime_utc', 'buyer_id', 'supplier_id',
               'amount', 'payment_terms_days', 'supplier_bank_account', 'supplier_category', 'buyer_country',
               'supplier_age_days', 'fraud_injected', 'fraud_topology']
TOPOLOGIES = ['T1_vendor_injection', 'T2_invoice_cycling', 'T3_payment_term_manipulation',
              'T4_shell_supplier_ring', 'T5_wire_redirection']


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def obtain(root):
    path = Path(root) / SOURCE_PATH
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.parquet.part')
        with requests.get(SOURCE_URL, stream=True, timeout=60) as response:
            response.raise_for_status()
            with temporary.open('xb') as handle:
                count = 0
                for chunk in response.iter_content(1024 * 1024):
                    count += len(chunk)
                    if count > SOURCE_BYTES:
                        raise ValueError('SynB2B download exceeds pinned size')
                    handle.write(chunk)
        if temporary.stat().st_size != SOURCE_BYTES or digest(temporary) != SOURCE_SHA256:
            raise ValueError('SynB2B source checksum differs; preserve failed download')
        temporary.replace(path)
    if path.stat().st_size != SOURCE_BYTES or digest(path) != SOURCE_SHA256:
        raise ValueError('SynB2B source differs from pinned publisher release')
    return path


def load(path):
    frame = pd.read_parquet(path)
    if list(frame.columns) != RAW_COLUMNS or len(frame) != 100_000:
        raise ValueError('Unexpected SynB2B source schema or size')
    if frame.transaction_id.duplicated().any() or frame.invoice_id.duplicated().any():
        raise ValueError('SynB2B source identities must be unique')
    if (not np.isfinite(frame[['timestamp', 'amount', 'payment_terms_days']].to_numpy()).all()
            or not frame.amount.gt(0).all() or not frame.fraud_injected.isin([0, 1]).all()):
        raise ValueError('SynB2B source contains invalid values')
    if int(frame.fraud_injected.sum()) != 1500:
        raise ValueError('SynB2B publisher label count differs')
    positive = frame.fraud_injected.eq(1)
    if (not frame.loc[positive, 'fraud_topology'].isin(TOPOLOGIES).all()
            or not frame.loc[~positive, 'fraud_topology'].isna().all()):
        raise ValueError('SynB2B topology annotations differ')
    return frame.sort_values(['timestamp', 'transaction_id'], kind='stable').reset_index(drop=True)


def chronological_split(frame):
    if len(frame) < 10 or not frame.timestamp.is_monotonic_increasing:
        raise ValueError('Chronological split requires ordered source events')
    first = int(frame.timestamp.iloc[int(len(frame) * 0.6)])
    second = int(frame.timestamp.iloc[int(len(frame) * 0.8)])
    assignment = pd.Series(np.where(frame.timestamp.lt(first), 'train',
                                    np.where(frame.timestamp.lt(second), 'calibration', 'test')),
                           index=frame.transaction_id, name='partition')
    if set(assignment) != {'train', 'calibration', 'test'}:
        raise ValueError('Timestamp ties leave an empty chronological partition')
    summary = []
    for name in ('train', 'calibration', 'test'):
        part = frame.loc[assignment.to_numpy() == name]
        summary.append({'name': name, 'records': len(part), 'positives': int(part.fraud_injected.sum()),
                        'start': pd.Timestamp(int(part.timestamp.min()), unit='s', tz='UTC').isoformat(),
                        'end': pd.Timestamp(int(part.timestamp.max()), unit='s', tz='UTC').isoformat(),
                        'topologies': {str(key): int(value) for key, value in part.fraud_topology.value_counts().items()}})
    # Audit exact observable input collisions; keep rows and labels intact.
    observable = ['timestamp', 'buyer_id', 'supplier_id', 'amount', 'payment_terms_days',
                  'supplier_bank_account', 'supplier_category', 'buyer_country']
    signatures = pd.util.hash_pandas_object(frame[observable], index=False)
    duplicates = pd.DataFrame({'signature': signatures, 'label': frame.fraud_injected,
                               'partition': assignment.to_numpy()}).groupby('signature').agg(
                                   labels=('label', 'nunique'), partitions=('partition', 'nunique'), rows=('label', 'size'))
    if duplicates.partitions.gt(1).any():
        raise ValueError('Exact observed event occurs in multiple time partitions')
    return assignment, {'partitions': summary, 'cutoff_timestamps': [first, second],
                         'exact_input_duplicate_groups': int(duplicates.rows.gt(1).sum()),
                         'conflicting_label_groups': int(duplicates.labels.gt(1).sum()),
                         'history_protocol': 'strictly earlier unlabelled events; earlier calibration/test events update history without classifier refitting',
                         'entity_scope': 'same synthetic company network; entities and near-duplicate relations may span time partitions'}
