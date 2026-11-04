"""Same local-record fields in both views; additional context only in full."""
import numpy as np
import pandas as pd

LOCAL = ['local__' + c for c in ['amount', 'subtotal', 'tax', 'shipping', 'terms', 'due_days',
    'received_days', 'weekday_sin', 'weekday_cos', 'hour_sin', 'hour_cos',
    'kind_invoice', 'kind_payment', 'kind_bank', 'kind_journal', 'journal_balance']]


def number(value):
    return pd.to_numeric(value, errors='coerce')


def row_values(kind, row):
    values = dict.fromkeys(LOCAL, np.nan)
    for name in ['invoice', 'payment', 'bank', 'journal']:
        values['local__kind_' + name] = float(kind == name)
    amount = row.get('amount', row.get('invoice_total', row.get('payment_amount')))
    values['local__amount'] = number(amount)
    for field in ['subtotal', 'tax', 'shipping']:
        values['local__' + field] = number(row.get(field))
    values['local__terms'] = number(row.get('payment_terms_days', row.get('payment_terms')))
    date = pd.to_datetime(row.get('date'), utc=True, errors='coerce')
    if pd.notna(date):
        values['local__weekday_sin'] = np.sin(2 * np.pi * date.dayofweek / 7)
        values['local__weekday_cos'] = np.cos(2 * np.pi * date.dayofweek / 7)
        values['local__hour_sin'] = np.sin(2 * np.pi * date.hour / 24)
        values['local__hour_cos'] = np.cos(2 * np.pi * date.hour / 24)
        for key, raw_key in [('due_days', 'due_date'), ('received_days', 'received_date')]:
            other = pd.to_datetime(row.get(raw_key), utc=True, errors='coerce')
            if pd.notna(other):
                values['local__' + key] = (other - date).total_seconds() / 86400
    if kind == 'journal':
        values['local__journal_balance'] = number(row.get('balance'))
    return values


def syn_local(raw, identities):
    # No evaluation columns survive this whitelist, even if the caller passes them.
    inputs = raw[['transaction_id', 'timestamp', 'amount', 'payment_terms_days']].copy()
    if inputs.transaction_id.duplicated().any():
        raise ValueError('Duplicate transaction identity')
    inputs = inputs.set_index('transaction_id').loc[list(identities)]
    result = pd.DataFrame(np.nan, index=pd.Index(identities), columns=LOCAL)
    result['local__amount'] = pd.to_numeric(inputs.amount, errors='coerce').to_numpy()
    result['local__terms'] = pd.to_numeric(inputs.payment_terms_days, errors='coerce').to_numpy()
    dates = pd.to_datetime(inputs.timestamp, unit='s', utc=True, errors='coerce')
    for period, value in [('weekday', dates.dt.dayofweek / 7), ('hour', dates.dt.hour / 24)]:
        result['local__' + period + '_sin'] = np.sin(2 * np.pi * value).to_numpy()
        result['local__' + period + '_cos'] = np.cos(2 * np.pi * value).to_numpy()
    for kind in ['invoice', 'payment', 'bank', 'journal']:
        result['local__kind_' + kind] = float(kind == 'invoice')
    return result.astype('float32')


def fin_local(folder, routes, identities):
    definitions = {
        'invoice': ('invoices', 'invoice_id', ['invoice_id', 'invoice_total', 'subtotal', 'tax', 'shipping', 'payment_terms', 'invoice_date', 'due_date', 'received_date']),
        'payment': ('payments', 'payment_id', ['payment_id', 'payment_amount', 'payment_date']),
        'bank_transaction': ('bank_transactions', 'bank_transaction_id', ['bank_transaction_id', 'amount', 'transaction_date']),
        'gl_journal': ('gl_entries', 'journal_id', ['journal_id', 'debit', 'credit', 'posting_date']),
    }
    tables = {kind: pd.read_csv(folder / (table + '.csv'), usecols=fields, dtype=str, keep_default_na=False)
              for kind, (table, _, fields) in definitions.items()}
    lookups = {}
    for kind, (_, key, _) in definitions.items():
        if kind == 'gl_journal':
            table = tables[kind].assign(debit=lambda x: pd.to_numeric(x.debit), credit=lambda x: pd.to_numeric(x.credit))
            grouped = table.groupby(key).agg({'debit': 'sum', 'credit': 'sum', 'posting_date': 'min'})
            lookups[kind] = {str(i): {'amount': r.debit, 'balance': r.debit - r.credit, 'date': r.posting_date} for i, r in grouped.iterrows()}
        else:
            if tables[kind][key].duplicated().any():
                raise ValueError('Primary record not unique')
            date_field = {'invoice': 'invoice_date', 'payment': 'payment_date', 'bank_transaction': 'transaction_date'}[kind]
            lookups[kind] = {r[key]: {**r, 'date': r[date_field]} for r in tables[kind].to_dict('records')}
    routed = {}
    for route in routes:
        if set(route) != {'case_id', 'primary_entity_type', 'primary_entity_id'} or route['case_id'] in routed:
            raise ValueError('Unsafe or duplicate route')
        kind = route['primary_entity_type'].lower()
        if kind not in definitions or route['primary_entity_id'] not in lookups[kind]:
            raise ValueError('Unsupported primary record')
        native_kind = {'bank_transaction': 'bank', 'gl_journal': 'journal'}.get(kind, kind)
        routed[route['case_id']] = row_values(native_kind, lookups[kind][route['primary_entity_id']])
    if set(routed) != set(identities):
        raise ValueError('Local routes and contextual features differ')
    return pd.DataFrame([routed[i] for i in identities], index=pd.Index(identities), columns=LOCAL).astype('float32')


def combine(context, local):
    if not context.index.equals(local.index) or len(context.columns) != 232 or list(local) != LOCAL:
        raise ValueError('Local and contextual schemas differ')
    result = pd.concat([context.astype('float32'), local], axis=1)
    if result.index.has_duplicates or np.isinf(result.to_numpy(float)).any():
        raise ValueError('Invalid model input')
    return result
