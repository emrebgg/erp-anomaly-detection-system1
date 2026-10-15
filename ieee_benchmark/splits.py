"""Fixed forward-time evaluation with verified exact raw-input groups."""
import numpy as np
import pandas as pd

DAY = 86400
TRAIN_DAYS, VALIDATION_DAYS = 120, 30


def split_data(frame):
    if isinstance(frame.index, pd.MultiIndex) or frame.index.has_duplicates or frame.index.hasnans or frame.empty:
        raise ValueError('Unique nonmissing source row IDs required')
    if not {'TransactionDT', 'isFraud'}.issubset(frame.columns) or frame.columns.has_duplicates:
        raise ValueError('IEEE time and target required')
    if pd.api.types.is_bool_dtype(frame.TransactionDT.dtype) or pd.api.types.is_bool_dtype(frame.isFraud.dtype):
        raise ValueError('Time and labels must be numeric, not boolean')
    time = frame.TransactionDT.to_numpy(dtype=float)
    y = frame.isFraud.to_numpy()
    if not np.isfinite(time).all() or (time < 0).any() or not np.isin(y, [0, 1]).all():
        raise ValueError('Finite time and binary labels required')
    raw = frame.drop(columns=['TransactionDT', 'isFraud', 'TransactionID'], errors='ignore')
    # Hash collisions are checked against complete raw values before grouping.
    hashes = pd.util.hash_pandas_object(raw, index=False)
    duplicate_positions = np.flatnonzero(hashes.duplicated(keep=False))
    if len(duplicate_positions):
        for _, positions in hashes.iloc[duplicate_positions].groupby(hashes.iloc[duplicate_positions], sort=False):
            if len(raw.loc[positions.index].drop_duplicates()) != 1:
                raise ValueError('Raw predictor hash collision')
    groups = hashes.map(lambda value: f'{value:016x}').rename('group')
    start = float(time.min())
    train_end, validation_end = start + TRAIN_DAYS * DAY, start + (TRAIN_DAYS + VALIDATION_DAYS) * DAY
    initial = pd.Series(np.where(time < train_end, 'train', np.where(time < validation_end, 'validation', 'test')),
                        index=frame.index, name='split')
    assignment = initial.copy()
    test_groups = set(groups[initial.eq('test')])
    val_groups = set(groups[initial.eq('validation')])
    assignment.loc[initial.eq('train') & groups.isin(test_groups | val_groups)] = 'purged'
    assignment.loc[initial.eq('validation') & groups.isin(test_groups)] = 'purged'
    if not assignment.loc[initial.eq('test')].eq('test').all():
        raise ValueError('Final test population changed')
    summary = {'time_origin': start, 'train_end': train_end, 'validation_end': validation_end,
               'rows': {}, 'positives': {}, 'times': {}, 'group_overlap': {}}
    group_sets = {}
    for name in ('train', 'validation', 'test', 'purged'):
        mask = assignment.eq(name)
        summary['rows'][name] = int(mask.sum())
        summary['positives'][name] = int(frame.loc[mask, 'isFraud'].sum())
        summary['times'][name] = {'min': float(frame.loc[mask, 'TransactionDT'].min()) if mask.any() else None,
                                 'max': float(frame.loc[mask, 'TransactionDT'].max()) if mask.any() else None}
        group_sets[name] = set(groups[mask])
        if name != 'purged' and set(frame.loc[mask, 'isFraud']) != {0, 1}:
            raise ValueError('Both classes required in every retained partition')
    for left, right in [('train', 'validation'), ('train', 'test'), ('validation', 'test')]:
        count = len(group_sets[left] & group_sets[right])
        summary['group_overlap'][left + '_' + right] = count
        if count:
            raise ValueError('Raw input group overlap')
    return assignment, groups, summary
