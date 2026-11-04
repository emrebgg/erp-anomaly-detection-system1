"""Cartel-disjoint five-fold assignment with fixed roles.

Fold 0 is the held-out test partition, fold 1 is the calibration partition and
folds 2-4 are the training partition.  Only labeled rows receive a fold; unknown
labels remain unknown and are never assigned to a model partition.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from . import core


def _partition(fold):
    if fold == core.TEST_FOLD:
        return 'test'
    if fold == core.CALIBRATION_FOLD:
        return 'calibration'
    if fold in core.TRAIN_FOLDS:
        return 'train'
    raise ValueError('Unexpected fold identifier: ' + str(fold))


def assign_folds(frame):
    known = frame.loc[frame['is_cartel'].notna()].copy()
    if len(known) < core.N_SPLITS:
        raise ValueError('Not enough labeled rows for group folds')
    y = np.asarray(known['is_cartel'], dtype=bool)
    groups = np.asarray(known['cartel_id'].astype(str))
    if len(np.unique(y)) < 2:
        raise ValueError('Both labels are required before splitting')
    if len(np.unique(groups)) < core.N_SPLITS:
        raise ValueError('Not enough cartel groups for group folds')

    splitter = StratifiedGroupKFold(n_splits=core.N_SPLITS, shuffle=True,
                                    random_state=core.SPLIT_SEED)
    folds = np.full(len(known), -1, dtype=int)
    for fold, (_, held_out) in enumerate(splitter.split(np.zeros((len(known), 1)), y, groups)):
        folds[held_out] = fold
    if (folds < 0).any():
        raise ValueError('Group splitter left labeled rows unassigned')

    known['fold'] = folds
    known['partition'] = [_partition(fold) for fold in folds]

    spanning = int(known.groupby('cartel_id')['fold'].nunique().max())
    if spanning != 1:
        raise ValueError('A cartel group spans more than one fold')

    partition_groups = {name: set(known.loc[known.partition.eq(name), 'cartel_id'])
                        for name in core.PARTITIONS}
    overlaps = {left + ':' + right: len(partition_groups[left] & partition_groups[right])
                for index, left in enumerate(core.PARTITIONS)
                for right in core.PARTITIONS[:index]}
    if any(overlaps.values()):
        raise ValueError('Cartel groups overlap across partitions')

    summary = {
        'algorithm': 'StratifiedGroupKFold',
        'n_splits': core.N_SPLITS,
        'shuffle': True,
        'seed': core.SPLIT_SEED,
        'roles': {'test': core.TEST_FOLD, 'calibration': core.CALIBRATION_FOLD,
                  'train': list(core.TRAIN_FOLDS)},
        'groups_spanning_folds': int((known.groupby('cartel_id')['fold'].nunique() > 1).sum()),
        'cartel_group_overlap': overlaps,
        'folds': {},
        'partitions': {},
    }
    for fold in range(core.N_SPLITS):
        part = known.loc[known.fold.eq(fold)]
        summary['folds'][str(fold)] = {
            'rows': int(len(part)),
            'positives': int(part.is_cartel.sum()),
            'negatives': int((~part.is_cartel.astype(bool)).sum()),
            'groups': int(part.cartel_id.nunique()),
            'years_min': float(part.tender_year.min()),
            'years_max': float(part.tender_year.max()),
        }
    for name in core.PARTITIONS:
        part = known.loc[known.partition.eq(name)]
        if part.is_cartel.nunique() != 2:
            raise ValueError(f'Partition {name} does not contain both labels')
        summary['partitions'][name] = {
            'rows': int(len(part)),
            'positives': int(part.is_cartel.sum()),
            'negatives': int((~part.is_cartel.astype(bool)).sum()),
            'groups': int(part.cartel_id.nunique()),
            'years_min': float(part.tender_year.min()),
            'years_max': float(part.tender_year.max()),
        }

    result = frame.copy()
    result['fold'] = -1
    result['partition'] = 'unknown'
    result.loc[known.index, 'fold'] = known['fold'].to_numpy()
    result.loc[known.index, 'partition'] = known['partition'].to_numpy()
    return result, summary
