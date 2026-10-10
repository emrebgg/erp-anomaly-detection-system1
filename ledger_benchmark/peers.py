"""Training-only peer norms for complete accounting entries; no labels or text."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

GROUPS = ('signature', 'users', 'signature_users')
MEASURES = ('support_log', 'unknown', 'lag_median', 'lag_q90', 'lag_q99',
            'lag_delta', 'lag_scaled_delta', 'amount_delta',
            'amount_scaled_delta', 'weekday_surprisal', 'hour_surprisal')
PEER_COLUMNS = [f'peer_{group}_{measure}' for group in GROUPS for measure in MEASURES]


@dataclass
class PeerReference:
    groups: dict
    fallback: dict
    minimum_support: int = 30


def _documents(lines):
    x = lines[['posting_id', 'gl_account', 'cd_flag', 'user', 'amount',
               'entered_date', 'document_date']].copy()
    x['posting_id'] = x.posting_id.astype(str)
    x['direction'] = x.gl_account.astype(str).str.strip() + ':' + x.cd_flag.astype(str).str.strip().str.upper()
    x['user_key'] = x.user.astype(str).str.strip()
    x['amount_abs'] = pd.to_numeric(x.amount, errors='raise').abs()
    x['entered_date'] = pd.to_datetime(x.entered_date, errors='raise')
    x['document_date'] = pd.to_datetime(x.document_date, errors='raise')
    grouped = x.groupby('posting_id', sort=True)
    result = grouped.agg(entered=('entered_date', 'max'), document=('document_date', 'min'),
                         gross=('amount_abs', 'sum'))
    result['signature'] = grouped.direction.agg(lambda a: tuple(sorted(set(a))))
    result['users'] = grouped.user_key.agg(lambda a: tuple(sorted(set(a))))
    result['signature_users'] = list(zip(result.signature, result.users))
    result['lag'] = (result.entered.dt.normalize() - result.document.dt.normalize()).dt.days.clip(-3650, 3650)
    result['log_amount'] = np.log1p(result.gross)
    result['weekday'] = result.entered.dt.dayofweek
    result['hour'] = result.entered.dt.hour
    return result


def _stats(frame):
    lag = frame.lag.to_numpy(float)
    amount = frame.log_amount.to_numpy(float)
    n = len(frame)
    return {'n': n, 'lag_median': float(np.median(lag)),
            'lag_q90': float(np.quantile(lag, .9)), 'lag_q99': float(np.quantile(lag, .99)),
            'lag_scale': float(max(np.quantile(lag, .75) - np.quantile(lag, .25), 1.)),
            'amount_median': float(np.median(amount)),
            'amount_scale': float(max(np.quantile(amount, .75) - np.quantile(amount, .25), .25)),
            'weekdays': (np.bincount(frame.weekday, minlength=7) + 1) / (n + 7),
            'hours': (np.bincount(frame.hour, minlength=24) + 1) / (n + 24)}


def fit_peers(train_lines, minimum_support=30):
    docs = _documents(train_lines)
    if docs.empty:
        raise ValueError('Peer norms require nonempty training entries')
    groups = {group: {key: _stats(part) for key, part in docs.groupby(group, sort=False)}
              for group in GROUPS}
    return PeerReference(groups, _stats(docs), minimum_support)


def build_peer_features(lines, reference):
    docs = _documents(lines)
    features = pd.DataFrame(index=docs.index)
    for group in GROUPS:
        rows = []
        for row in docs.itertuples():
            known = reference.groups[group].get(getattr(row, group))
            stats = known if known is not None and known['n'] >= reference.minimum_support else reference.fallback
            lag_delta = row.lag - stats['lag_median']
            amount_delta = row.log_amount - stats['amount_median']
            rows.append([np.log1p(known['n']) if known else 0., float(known is None),
                         stats['lag_median'], stats['lag_q90'], stats['lag_q99'],
                         lag_delta, lag_delta / stats['lag_scale'], amount_delta,
                         amount_delta / stats['amount_scale'],
                         -np.log(stats['weekdays'][row.weekday]), -np.log(stats['hours'][row.hour])])
        part = pd.DataFrame(rows, index=docs.index,
                            columns=[f'peer_{group}_{measure}' for measure in MEASURES])
        features = features.join(part)
    features.index.name = 'entry_id'
    if not np.isfinite(features.to_numpy(float)).all():
        raise ValueError('Peer features must be finite')
    return features.reindex(columns=PEER_COLUMNS)
