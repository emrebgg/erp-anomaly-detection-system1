"""Causal invoice-pair context. Reference IDs are evidence only, never features."""
from collections import defaultdict, deque

import numpy as np
import pandas as pd

from .features import RAW_FIELDS, _timestamps

DAY = 86400.0
PAIR_COLUMNS = [
    'pair_history_90d_count', 'pair_history_7d_count', 'pair_gap_median_days',
    'pair_recency_over_cadence', 'pair_prior_repeat_fraction',
    'pair_last_amount_relative_gap', 'pair_last_terms_match', 'pair_last_bank_match',
    'pair_closest_7d_known', 'pair_closest_7d_relative_gap', 'pair_closest_7d_age_days',
    'pair_closest_7d_terms_match', 'pair_closest_7d_bank_match', 'pair_closest_7d_signed_gap',
    'pair_same_context_7d_count', 'pair_same_context_7d_known',
    'pair_same_context_7d_relative_gap', 'pair_same_context_7d_age_days',
    'pair_same_context_7d_age_over_cadence',
    'pair_closest_30d_known', 'pair_closest_30d_relative_gap', 'pair_closest_30d_age_days',
]


def _key(value):
    return None if pd.isna(value) or value == '' else str(value)


def build_pair_features(raw):
    required = ['transaction_id', *RAW_FIELDS]
    if set(required) - set(raw.columns):
        raise ValueError('Invoice pair inputs are incomplete')
    frame = raw.loc[:, required].copy(deep=True)
    identities = frame.transaction_id.astype(str)
    if frame.transaction_id.isna().any() or identities.duplicated().any():
        raise ValueError('Invoice pair identities must be unique and nonmissing')
    stamps = _timestamps(frame.timestamp)
    amounts = pd.to_numeric(frame.amount, errors='coerce').to_numpy(dtype=float, copy=True)
    terms = pd.to_numeric(frame.payment_terms_days, errors='coerce').to_numpy(dtype=float, copy=True)
    buyers = [_key(item) for item in frame.buyer_id]
    suppliers = [_key(item) for item in frame.supplier_id]
    banks = [_key(item) for item in frame.supplier_bank_account]
    values = np.zeros((len(frame), len(PAIR_COLUMNS)), dtype=float)
    traces = [{'nearest_reference_id': None, 'same_context_reference_id': None} for _ in range(len(frame))]
    histories = defaultdict(deque)
    order = np.argsort(stamps, kind='stable')
    cursor = 0
    while cursor < len(frame):
        end = cursor + 1
        now = stamps[order[cursor]]
        while end < len(frame) and stamps[order[end]] == now:
            end += 1
        pending = []
        for index in order[cursor:end]:
            b, s, bank, amount, term = buyers[index], suppliers[index], banks[index], amounts[index], terms[index]
            if b is None or s is None:
                continue
            history = histories[(b, s)]
            while history and now - history[0][0] > 90 * DAY:
                history.popleft()
            row = dict.fromkeys(PAIR_COLUMNS, 0.0)
            near = [item for item in history if now - item[0] <= 7 * DAY]
            month = [item for item in history if now - item[0] <= 30 * DAY]
            row['pair_history_90d_count'] = len(history)
            row['pair_history_7d_count'] = len(near)
            unique_times = sorted({item[0] for item in history})[-21:]
            cadence = float(np.median(np.diff(unique_times)) / DAY) if len(unique_times) > 1 else 0.0
            row['pair_gap_median_days'] = cadence
            if history:
                row['pair_prior_repeat_fraction'] = sum(item[5] for item in history) / len(history)
                latest_time = history[-1][0]
                latest = [item for item in history if item[0] == latest_time]
                recent_amounts = [item[1] for item in latest if np.isfinite(item[1]) and item[1] > 0]
                if recent_amounts and np.isfinite(amount) and amount > 0:
                    median = float(np.median(recent_amounts))
                    row['pair_last_amount_relative_gap'] = abs(amount - median) / max(amount, median, 1.)
                row['pair_last_bank_match'] = float(bank is not None and any(bank == item[3] for item in latest))
                row['pair_last_terms_match'] = float(np.isfinite(term) and any(term == item[2] for item in latest))
                row['pair_recency_over_cadence'] = min((now - latest_time) / DAY / cadence, 100.) if cadence else 0.

            def nearest(items):
                if not np.isfinite(amount) or amount <= 0:
                    return None
                candidates = [item for item in items if np.isfinite(item[1]) and item[1] > 0]
                if not candidates:
                    return None
                # Ties use observable numeric context and equality, never IDs.
                return min(candidates, key=lambda item: (
                    abs(amount - item[1]) / max(amount, item[1], 1.), now - item[0],
                    not (bank is not None and bank == item[3]), not (np.isfinite(term) and term == item[2]), item[1]))

            closest = nearest(near)
            for prefix, item in (('pair_closest_7d', closest), ('pair_closest_30d', nearest(month))):
                if item is not None:
                    row[prefix + '_known'] = 1.
                    row[prefix + '_relative_gap'] = abs(amount - item[1]) / max(amount, item[1], 1.)
                    row[prefix + '_age_days'] = (now - item[0]) / DAY
            if closest is not None:
                row['pair_closest_7d_terms_match'] = float(np.isfinite(term) and term == closest[2])
                row['pair_closest_7d_bank_match'] = float(bank is not None and bank == closest[3])
                row['pair_closest_7d_signed_gap'] = amount / closest[1] - 1.
                traces[index]['nearest_reference_id'] = closest[4]
            same = [item for item in near if bank is not None and bank == item[3] and np.isfinite(term) and term == item[2]]
            matched = nearest(same)
            repeat = False
            if matched is not None:
                gap = abs(amount - matched[1]) / max(amount, matched[1], 1.)
                row['pair_same_context_7d_known'] = 1.
                row['pair_same_context_7d_relative_gap'] = gap
                row['pair_same_context_7d_age_days'] = (now - matched[0]) / DAY
                row['pair_same_context_7d_age_over_cadence'] = min((now - matched[0]) / DAY / cadence, 100.) if cadence else 0.
                row['pair_same_context_7d_count'] = sum(abs(amount - item[1]) / max(amount, item[1], 1.) <= .02
                                                     for item in same if np.isfinite(item[1]) and item[1] > 0)
                repeat = gap <= .02
                traces[index]['same_context_reference_id'] = matched[4]
            values[index] = [row[name] for name in PAIR_COLUMNS]
            pending.append(((b, s), (now, amount, term, bank, identities.iloc[index], repeat)))
        # No event in this timestamp batch sees another event from the batch.
        for key, event in pending:
            histories[key].append(event)
        cursor = end
    if not np.isfinite(values).all():
        raise ValueError('Invoice pair features are nonfinite')
    index = pd.Index(identities, name='transaction_id')
    return pd.DataFrame(values, index=index, columns=PAIR_COLUMNS), pd.DataFrame(traces, index=index)
