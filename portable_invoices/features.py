"""Currency-isolated, past-only features; amounts enter only through ratios."""
from collections import defaultdict, deque
import json

import numpy as np
import pandas as pd

from invoice_benchmark.features import build_features as base_features
from .schema import FIELDS

BASE = ['payment_terms_days', 'payment_terms_missing',
    'buyer_history_count', 'buyer_age_days', 'buyer_recency_days', 'buyer_history_known',
    'supplier_history_count', 'supplier_age_days_past', 'supplier_recency_days', 'supplier_history_known',
    'edge_history_count', 'edge_age_days', 'edge_recency_days', 'edge_history_known',
    'edge_amount_history_count', 'edge_amount_ratio_to_median', 'edge_amount_context_known',
    'edge_terms_history_count', 'edge_terms_mean', 'edge_terms_std', 'edge_terms_delta', 'edge_terms_context_known',
    'supplier_history_30d_count', 'supplier_buyers_30d_count', 'supplier_buyer_concentration_30d', 'supplier_history_30d_known',
    'buyer_new_supplier_count_7d', 'buyer_new_supplier_history_known']
EXTRA = ['recent7_count', 'near7_count', 'closest7_gap', 'closest7_age_days', 'closest7_known',
         'closest7_terms_match', 'closest7_terms_known', 'closest30_gap', 'closest30_age_days', 'closest30_known',
         'cadence90_days', 'last_terms_match', 'last_terms_known']
COLUMNS = BASE + EXTRA
DAY = 86400.


def build(events):
    if list(events) != FIELDS or events.record_id.duplicated().any():
        raise ValueError('Feature input must equal the canonical schema')
    ids = events.record_id.astype(str).tolist()
    # Namespaces are grouping keys only, never numerical/categorical predictors.
    buyers = [json.dumps([c, b], ensure_ascii=True) for c, b in zip(events.currency, events.buyer_id)]
    suppliers = [json.dumps([c, s], ensure_ascii=True) for c, s in zip(events.currency, events.supplier_id)]
    stamps = pd.to_datetime(events.observed_at, utc=True, format='ISO8601').dt.as_unit('ns').astype('int64').to_numpy() / 1e9
    amounts = np.asarray([float(a) for a in events.amount], float)
    term = pd.to_numeric(events.payment_terms_days, errors='coerce').to_numpy(float)
    if not np.isfinite(stamps).all() or not np.isfinite(amounts).all() or (amounts <= 0).any():
        raise ValueError('Invalid canonical time/amount')
    raw = pd.DataFrame({'transaction_id': ids, 'timestamp': stamps, 'buyer_id': buyers, 'supplier_id': suppliers,
        'amount': amounts, 'payment_terms_days': term, 'supplier_bank_account': None,
        'supplier_category': None, 'buyer_country': None})
    result = base_features(raw)[BASE]
    values = np.zeros((len(events), len(EXTRA)))
    histories = defaultdict(deque)
    order = np.argsort(stamps, kind='stable')
    cursor = 0
    while cursor < len(order):
        end = cursor + 1
        now = stamps[order[cursor]]
        while end < len(order) and stamps[order[end]] == now:
            end += 1
        pending = []
        for i in order[cursor:end]:
            key = buyers[i], suppliers[i]
            history = histories[key]
            while history and now - history[0][0] > 90 * DAY:
                history.popleft()
            row = dict.fromkeys(EXTRA, 0.)
            recent = [h for h in history if now - h[0] <= 7 * DAY]
            month = [h for h in history if now - h[0] <= 30 * DAY]
            row['recent7_count'] = len(recent)
            gap = lambda h: abs(amounts[i] - h[1]) / max(amounts[i], h[1])
            row['near7_count'] = sum(gap(h) <= .01 + 1e-12 for h in recent)
            for prefix, references in [('closest7', recent), ('closest30', month)]:
                if references:
                    best = min(references, key=lambda h: (round(gap(h), 12), -h[0], h[3]))
                    row[prefix + '_gap'] = gap(best)
                    row[prefix + '_age_days'] = (now - best[0]) / DAY
                    row[prefix + '_known'] = 1.
                    if prefix == 'closest7' and np.isfinite(term[i]) and np.isfinite(best[2]):
                        row['closest7_terms_known'] = 1.
                        row['closest7_terms_match'] = float(term[i] == best[2])
            timestamps = sorted({h[0] for h in history})[-21:]
            row['cadence90_days'] = float(np.median(np.diff(timestamps)) / DAY) if len(timestamps) > 1 else 0.
            if history and np.isfinite(term[i]):
                last_time = history[-1][0]
                last = [h[2] for h in history if h[0] == last_time and np.isfinite(h[2])]
                if last:
                    row['last_terms_known'] = 1.
                    row['last_terms_match'] = float(any(t == term[i] for t in last))
            values[i] = [row[c] for c in EXTRA]
            # Tie-break uses economic terms, never raw record IDs.
            pending.append((key, (now, amounts[i], term[i], (amounts[i], str(term[i])))))
        for key, entry in pending:
            histories[key].append(entry)
        cursor = end
    result = result.join(pd.DataFrame(values, columns=EXTRA, index=result.index))
    if list(result) != COLUMNS or not np.isfinite(result.to_numpy()).all():
        raise ValueError('Portable numeric feature registry differs')
    return result
