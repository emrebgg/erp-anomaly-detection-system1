"""Add observable, strictly past-only invoice context without fabricating Fin data."""
import numpy as np
import pandas as pd

from invoice_benchmark.features import NUMERIC_COLUMNS, RAW_FIELDS, build_features
from invoice_benchmark.pair_features_v2 import PAIR_COLUMNS, build_pair_features
from joint_finance import features as previous

CONTEXT = [*NUMERIC_COLUMNS, *PAIR_COLUMNS]


def registry(modules):
    return previous.registry(modules)


def columns(modules):
    return [*previous.columns(modules), *['context__' + c for c in CONTEXT], 'context_observed']


def extend(frame, context, modules):
    result = frame.copy()
    names = ['context__' + c for c in CONTEXT]
    if context is None:
        result = pd.concat([result, pd.DataFrame(np.nan, index=result.index, columns=names)], axis=1)
        result['context_observed'] = 0.
    else:
        if list(context) != CONTEXT or not context.index.equals(frame.index):
            raise ValueError('Context identities or schema differ')
        result = pd.concat([result, context.rename(columns=lambda name: 'context__' + name)], axis=1)
        result['context_observed'] = 1.
    if list(result) != columns(modules) or result.index.has_duplicates or np.isinf(result.to_numpy(float)).any():
        raise ValueError('V2 feature schema/values differ')
    return result.astype(float)


def synb2b(raw, modules):
    # Whitelist before either extractor: labels, IDs as values, notes and topology excluded.
    inputs = raw.loc[:, ['transaction_id', *RAW_FIELDS]].copy()
    base = previous.synb2b(inputs, modules)
    pairs, _ = build_pair_features(inputs)
    context = build_features(inputs)[NUMERIC_COLUMNS].join(pairs)
    return extend(base, context[CONTEXT], modules)


def finrca(directory, routes, ledger_id, modules):
    frame, audit = previous.finrca(directory, routes, ledger_id, modules)
    return extend(frame, None, modules), {**audit, 'context_observed': False,
        'context_reason': 'Historical bank, buyer and invoice-pair context not certified; no inferred proxy.'}
