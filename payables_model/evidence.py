"""Bounded operational-record retrieval; no publisher answers or case packages."""
import numpy as np
import pandas as pd

TABLES = {
    'invoices': ['invoice_id', 'vendor_id', 'invoice_number', 'invoice_date', 'due_date', 'currency', 'invoice_total', 'status'],
    'payments': ['payment_id', 'vendor_id', 'payment_date', 'payment_currency', 'payment_amount', 'settlement_status', 'reference_number', 'bank_account_id'],
    'payment_allocations': ['payment_id', 'invoice_id', 'allocated_amount', 'allocation_date'],
    'bank_transactions': ['bank_transaction_id', 'transaction_date', 'amount', 'currency', 'direction', 'payment_reference', 'counterparty_token', 'status'],
    'vendors': ['vendor_id', 'bank_account_token', 'updated_at'],
    'vendor_change_log': ['change_id', 'vendor_id', 'field_changed', 'old_value', 'new_value', 'changed_at'],
    'gl_entries': ['journal_id', 'journal_line_id', 'source_transaction_id', 'posting_date', 'accounting_period', 'debit', 'credit', 'currency'],
}
FORBIDDEN_KEYS = {'actual_y', 'actual_type', 'actual_class', 'evaluation', 'failure_type', 'fraud_injected',
    'fraud_topology', 'expected_answer', 'expected_resolution', 'causal_edges', 'mutation_log', 'ground_truth', 'scenario_variant'}


def assert_no_answers(value):
    if isinstance(value, dict):
        if FORBIDDEN_KEYS & set(value):
            raise ValueError('Evaluator answer found in System2 packet')
        for item in value.values():
            assert_no_answers(item)
    elif isinstance(value, list):
        for item in value:
            assert_no_answers(item)


def syn_records(folder, identity):
    fields = ['transaction_id', 'buyer_id', 'supplier_id', 'timestamp', 'amount', 'payment_terms_days', 'supplier_bank_account']
    raw = pd.read_parquet(folder / 'operational.parquet', columns=fields)
    current = raw.loc[raw.transaction_id.eq(identity)]
    if len(current) != 1:
        raise ValueError('Primary transaction not unique')
    row = current.iloc[0]
    past = raw.loc[raw.buyer_id.eq(row.buyer_id) & raw.supplier_id.eq(row.supplier_id) & raw.timestamp.lt(row.timestamp)].copy()
    past['gap'] = (past.amount - row.amount).abs() / max(abs(float(row.amount)), 1.)
    chosen = past.sort_values(['gap', 'timestamp', 'transaction_id'], ascending=[True, False, True], kind='stable').head(5)
    records = [{'table': 'transactions', 'record_id': row.transaction_id, 'role': 'primary', 'fields': row[fields].to_dict()}]
    records += [{'table': 'transactions', 'record_id': r.transaction_id, 'role': 'prior_same_buyer_supplier', 'fields': r[fields].to_dict()} for _, r in chosen.iterrows()]
    # pandas scalars are converted through JSON; no extra source columns survive.
    import json
    return json.loads(pd.Series(records).to_json(orient='values')), []


def fin_records(folder, route):
    tables = {name: pd.read_csv(folder / 'full' / (name + '.csv'), usecols=fields, dtype=str, keep_default_na=False)
              for name, fields in TABLES.items()}
    kind, identity = route['primary_entity_type'].lower(), route['primary_entity_id']
    invoice_ids, payment_ids, bank_ids, journal_ids = set(), set(), set(), set()
    if kind == 'invoice': invoice_ids.add(identity)
    elif kind == 'payment': payment_ids.add(identity)
    elif kind == 'bank_transaction': bank_ids.add(identity)
    elif kind == 'gl_journal': journal_ids.add(identity)
    else: raise ValueError('Unsupported evidence root')
    if journal_ids:
        refs = set(tables['gl_entries'].loc[tables['gl_entries'].journal_id.isin(journal_ids), 'source_transaction_id'])
        invoice_ids |= refs & set(tables['invoices'].invoice_id)
        payment_ids |= refs & set(tables['payments'].payment_id)
    if bank_ids:
        refs = set(tables['bank_transactions'].loc[tables['bank_transactions'].bank_transaction_id.isin(bank_ids), 'payment_reference']) - {''}
        payment_ids |= set(tables['payments'].loc[tables['payments'].reference_number.isin(refs) | tables['payments'].payment_id.isin(refs), 'payment_id'])
    allocations = tables['payment_allocations']
    # Two bounded relationship passes connect invoice -> payment -> other invoices.
    for _ in range(2):
        connected = allocations.loc[allocations.invoice_id.isin(invoice_ids) | allocations.payment_id.isin(payment_ids)]
        invoice_ids |= set(connected.invoice_id)
        payment_ids |= set(connected.payment_id)
    invoices = tables['invoices'].loc[tables['invoices'].invoice_id.isin(invoice_ids)]
    if len(invoices):
        # Candidate duplicate evidence is drawn from operations, never the label.
        related = tables['invoices'].loc[tables['invoices'].vendor_id.isin(set(invoices.vendor_id))].copy()
        amount = pd.to_numeric(related.invoice_total, errors='coerce')
        current_amount = pd.to_numeric(invoices.invoice_total, errors='coerce').dropna().to_numpy()
        if len(current_amount):
            related['gap'] = np.min(np.abs(amount.to_numpy()[:, None] - current_amount[None, :]), axis=1)
            invoice_ids |= set(related.sort_values(['gap', 'invoice_id'], kind='stable').head(10).invoice_id)
    payments = tables['payments'].loc[tables['payments'].payment_id.isin(payment_ids)]
    refs = set(payments.reference_number) | payment_ids
    refs.discard('')
    bank_ids |= set(tables['bank_transactions'].loc[tables['bank_transactions'].payment_reference.isin(refs), 'bank_transaction_id'])
    vendors = set(invoices.vendor_id) | set(payments.vendor_id)
    primary_refs = invoice_ids | payment_ids
    journal_ids |= set(tables['gl_entries'].loc[tables['gl_entries'].source_transaction_id.isin(primary_refs), 'journal_id'])
    masks = {'invoices': tables['invoices'].invoice_id.isin(invoice_ids),
        'payments': tables['payments'].payment_id.isin(payment_ids),
        'payment_allocations': allocations.invoice_id.isin(invoice_ids) | allocations.payment_id.isin(payment_ids),
        'bank_transactions': tables['bank_transactions'].bank_transaction_id.isin(bank_ids),
        'vendors': tables['vendors'].vendor_id.isin(vendors),
        'vendor_change_log': tables['vendor_change_log'].vendor_id.isin(vendors),
        'gl_entries': tables['gl_entries'].journal_id.isin(journal_ids)}
    keys = {'invoices': 'invoice_id', 'payments': 'payment_id', 'payment_allocations': 'payment_id',
        'bank_transactions': 'bank_transaction_id', 'vendors': 'vendor_id', 'vendor_change_log': 'change_id', 'gl_entries': 'journal_line_id'}
    records, truncated = [], []
    primary_table, primary_key = {'invoice': ('invoices', 'invoice_id'), 'payment': ('payments', 'payment_id'),
        'bank_transaction': ('bank_transactions', 'bank_transaction_id'), 'gl_journal': ('gl_entries', 'journal_id')}[kind]
    for table, mask in masks.items():
        subset = tables[table].loc[mask].sort_values(keys[table], kind='stable')
        if table == primary_table:
            subset = subset.assign(_primary=subset[primary_key].eq(identity)).sort_values('_primary', ascending=False, kind='stable').drop(columns='_primary')
        if len(subset) > 30: truncated.append({'table': table, 'available': len(subset), 'returned': 30})
        records.extend({'table': table, 'record_id': r[keys[table]], 'role': 'primary' if table == primary_table and r[primary_key] == identity else 'operational_link_or_candidate', 'fields': r}
                       for r in subset.head(30).to_dict('records'))
    return records, truncated
