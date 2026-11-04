"""Select declared feature groups without fitting any transform on test data."""
import numpy as np
from invoice_benchmark.features import NUMERIC_COLUMNS
from invoice_benchmark.pair_features_v2 import PAIR_COLUMNS


def groups(columns):
    columns = list(columns)
    pair = ['context__' + c for c in PAIR_COLUMNS]
    numeric = ['context__' + c for c in NUMERIC_COLUMNS]
    context = [*numeric, *pair, 'context_observed']
    base = [c for c in columns if c not in context]
    if len(columns) != 232 or len(set(columns)) != 232 or len(base) != 159 or any(c not in columns for c in context):
        raise ValueError('Unexpected frozen V2 feature schema')
    return {'base': base, 'pairs': [*base, *pair, 'context_observed'],
            'history': [*base, *numeric, 'context_observed'], 'full': columns}


def select(frame, view, definitions):
    if view not in definitions or list(frame) != definitions['full'] or frame.index.has_duplicates:
        raise ValueError('Feature view or identities differ')
    if np.isinf(frame.to_numpy(dtype=float)).any():
        raise ValueError('Infinite feature value')
    return frame.loc[:, definitions[view]]


def without_context(frame):
    """Inference-only modality removal; this is not a retraining experiment."""
    result = frame.copy()
    context = [c for c in result if c.startswith('context__')]
    if len(context) != 72 or 'context_observed' not in result:
        raise ValueError('Missing full context schema')
    result.loc[:, context] = np.nan
    result['context_observed'] = 0.
    return result
