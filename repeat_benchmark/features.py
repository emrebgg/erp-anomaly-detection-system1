"""Amount-specific recurrence history, with timestamp-batch isolation."""
from collections import defaultdict, deque

import numpy as np
import pandas as pd

from invoice_benchmark.features import RAW_FIELDS, _timestamps

DAY = 86400.
EXTRA = ['repeat_close_1d', 'repeat_close_7d', 'repeat_close_30d', 'repeat_close_90d',
    'repeat_context_7d', 'repeat_context_90d', 'repeat_older_count', 'repeat_recent_share',
    'repeat_density_lift', 'repeat_prior_day_count', 'repeat_cadence_known', 'repeat_cadence_days',
    'repeat_age_over_cadence', 'repeat_reference_prior_count', 'repeat_reference_prior_gap',
    'repeat_recent_history_fraction']


def build(raw):
    required = ['transaction_id', *RAW_FIELDS]
    frame = raw[required].copy(deep=True)
    ids = frame.transaction_id.astype(str)
    if frame.transaction_id.isna().any() or ids.duplicated().any():
        raise ValueError('Repeat inputs require unique identities')
    stamps = _timestamps(frame.timestamp)
    amounts = pd.to_numeric(frame.amount, errors='coerce').to_numpy(float)
    terms = pd.to_numeric(frame.payment_terms_days, errors='coerce').to_numpy(float)
    histories, result = defaultdict(deque), np.zeros((len(frame), len(EXTRA)))
    order = np.argsort(stamps, kind='stable')
    cursor = 0
    while cursor < len(frame):
        end, now = cursor + 1, stamps[order[cursor]]
        while end < len(frame) and stamps[order[end]] == now:
            end += 1
        pending = []
        for i in order[cursor:end]:
            record = frame.iloc[i]
            if pd.isna(record.buyer_id) or pd.isna(record.supplier_id) or record.buyer_id == '' or record.supplier_id == '':
                continue
            key = (str(record.buyer_id), str(record.supplier_id))
            history = histories[key]
            while history and now - history[0][0] > 90 * DAY:
                history.popleft()
            amount, term, bank = amounts[i], terms[i], record.supplier_bank_account
            if not np.isfinite(amount) or amount <= 0:
                continue
            close = [h for h in history if abs(amount - h[1]) / max(amount, h[1], 1.) <= .02]
            same = [h for h in close if pd.notna(bank) and bank == h[3] and np.isfinite(term) and term == h[2]]
            times = np.array(sorted({h[0] for h in same}))
            counts = [sum(now - h[0] <= days * DAY for h in close) for days in [1, 7, 30, 90]]
            recent = sum(now - h[0] <= 7 * DAY for h in same)
            older = len(same) - recent
            cadence = float(np.median(np.diff(times)) / DAY) if len(times) >= 2 else 0.
            age = (now - times[-1]) / DAY if len(times) else 0.
            near = [h for h in same if now - h[0] <= 7 * DAY]
            prior_count, prior_gap = 0, 0.
            if near:
                # Same observable tie policy as parent; no identifier in features.
                reference = min(near, key=lambda h: (abs(amount - h[1]) / max(amount, h[1], 1.), now - h[0], h[1]))
                before = [h for h in same if h[0] < reference[0]]
                prior_count = len(before)
                if before:
                    prior_gap = (reference[0] - max(h[0] for h in before)) / DAY
            result[i] = [*counts, recent, len(same), older,
                (recent + .5) / (len(same) + 1.) if same else 0.,
                ((recent + .5) / 7.) / ((older + .5) / 83.) if same else 0.,
                len({int(h[0] // DAY) for h in same}), float(cadence > 0), cadence,
                min(age / cadence, 100.) if cadence > 0 else 0., prior_count, prior_gap,
                recent / len(history) if history else 0.]
            pending.append((key, (now, amount, term, bank)))
        for key, item in pending:
            histories[key].append(item)
        cursor = end
    if not np.isfinite(result).all():
        raise ValueError('Nonfinite repeat context')
    return pd.DataFrame(result, index=pd.Index(ids, name='transaction_id'), columns=EXTRA)
