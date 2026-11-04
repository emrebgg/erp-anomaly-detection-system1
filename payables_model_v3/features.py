"""Numeric sequence context using strictly earlier operational records only.

Identifiers group and align rows; neither their spelling nor order is a feature.
All rows at one timestamp see the same pre-batch history. Backfilled earlier
records require recomputation; this is event-time analysis, not an arrival log.
"""
from collections import defaultdict, deque

import numpy as np
import pandas as pd

from invoice_benchmark.features import RAW_FIELDS, _timestamps

DAY = 86400.
COLUMNS = ['v3__' + n for n in [
    'gap_count', 'gap_cv', 'gap_mad_ratio', 'recency_deviation',
    'weekday_fraction', 'amount_step_median', 'amount_step_mad',
    'second_known', 'second_relative_gap', 'gap_margin', 'second_age_days',
    'candidate_age_separation_over_cadence', 'best_predecessor_gap',
    'best_predecessor_known', 'best_age_phase_error', 'amount_step_count',
]]


def key(value):
    return None if pd.isna(value) or value == '' else str(value)


def relative(a, b):
    return abs(a - b) / max(a, b, 1.)


def build(raw):
    required = ['transaction_id', *RAW_FIELDS]
    frame = raw.loc[:, required].copy(deep=True)
    identities = frame.transaction_id.astype(str)
    if frame.transaction_id.isna().any() or identities.duplicated().any():
        raise ValueError('Unique nonmissing invoice identities required')
    stamps = _timestamps(frame.timestamp)
    amounts = pd.to_numeric(frame.amount, errors='coerce').to_numpy(float)
    terms = pd.to_numeric(frame.payment_terms_days, errors='coerce').to_numpy(float)
    buyers, suppliers, banks = ([key(v) for v in frame[c]] for c in
                                ['buyer_id', 'supplier_id', 'supplier_bank_account'])
    values = np.zeros((len(frame), len(COLUMNS)))
    history = defaultdict(deque)
    order = np.argsort(stamps, kind='stable')
    cursor = 0
    while cursor < len(frame):
        end, now = cursor + 1, stamps[order[cursor]]
        while end < len(frame) and stamps[order[end]] == now:
            end += 1
        pending = []
        for i in order[cursor:end]:
            buyer, supplier, bank = buyers[i], suppliers[i], banks[i]
            amount, term = amounts[i], terms[i]
            if buyer is None or supplier is None:
                continue
            events = history[(buyer, supplier)]
            while events and now - events[0][0] > 90 * DAY:
                events.popleft()
            # At most the last 21 distinct timestamps define historical cadence.
            by_time = defaultdict(list)
            for event in events:
                if np.isfinite(event[1]) and event[1] > 0:
                    by_time[event[0]].append(event[1])
            times = np.array(sorted({e[0] for e in events})[-21:])
            gaps = np.diff(times) / DAY
            cadence = float(np.median(gaps)) if len(gaps) else 0.
            mad = float(np.median(abs(gaps - cadence))) if len(gaps) else 0.
            row = dict.fromkeys(COLUMNS, 0.)
            row['v3__gap_count'] = len(gaps)
            if len(gaps):
                row['v3__gap_cv'] = float(np.std(gaps) / max(np.mean(gaps), .25))
                row['v3__gap_mad_ratio'] = mad / max(cadence, .25)
                row['v3__recency_deviation'] = min(abs((now - times[-1]) / DAY - cadence) / max(mad, .25), 100.)
            if len(times):
                row['v3__weekday_fraction'] = float(np.mean((times // DAY) % 7 == (now // DAY) % 7))
            medians = [float(np.median(by_time[t])) for t in times if by_time[t]]
            steps = np.array([relative(a, b) for a, b in zip(medians, medians[1:])])
            row['v3__amount_step_count'] = len(steps)
            if len(steps):
                middle = float(np.median(steps))
                row['v3__amount_step_median'] = middle
                row['v3__amount_step_mad'] = float(np.median(abs(steps - middle)))
            valid_amount = np.isfinite(amount) and amount > 0
            # Same bank/terms supports candidate evidence, not an anomaly label.
            candidates = [e for e in events if now - e[0] <= 7 * DAY
                          and np.isfinite(e[1]) and e[1] > 0 and bank is not None
                          and bank == e[2] and np.isfinite(term) and term == e[3]] if valid_amount else []
            candidates.sort(key=lambda e: (relative(amount, e[1]), now - e[0], e[1], e[4], e[5]))
            if candidates:
                best = candidates[0]
                row['v3__best_predecessor_gap'] = best[4]
                row['v3__best_predecessor_known'] = best[5]
                if cadence:
                    phase = (now - best[0]) / DAY / cadence
                    row['v3__best_age_phase_error'] = abs(phase - round(phase))
                if len(candidates) > 1:
                    second = candidates[1]
                    row['v3__second_known'] = 1.
                    row['v3__second_relative_gap'] = relative(amount, second[1])
                    row['v3__gap_margin'] = relative(amount, second[1]) - relative(amount, best[1])
                    row['v3__second_age_days'] = (now - second[0]) / DAY
                    row['v3__candidate_age_separation_over_cadence'] = min(abs(best[0] - second[0]) / DAY / cadence, 100.) if cadence else 0.
            # Cache what was observable when this prior candidate arrived.
            predecessor_gap = relative(amount, candidates[0][1]) if candidates else 0.
            pending.append(((buyer, supplier), (now, amount, bank, term, predecessor_gap, float(bool(candidates)))))
            values[i] = [row[n] for n in COLUMNS]
        for group, event in pending:
            history[group].append(event)
        cursor = end
    if not np.isfinite(values).all():
        raise ValueError('Nonfinite V3 features')
    return pd.DataFrame(values.astype('float32'), index=pd.Index(identities, name='transaction_id'), columns=COLUMNS)
