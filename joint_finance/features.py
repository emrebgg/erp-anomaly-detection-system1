"""Full operational joins, no audit log, annotation packet or source identity.

Indexes follow the MIT-licensed FinRCA FinancialSnapshot. Its pinned extractor
supplies observed numeric reconciliation facts; source-only history stays past-only.
Missing whole relations are NaN, never fabricated absent relation findings.
"""
from collections import defaultdict
import csv
from pathlib import Path

import numpy as np
import pandas as pd

from finrca_benchmark import source
from portable_invoices import adapters, features as history
from . import core


def registry(modules):
    return [f for f in modules['registry'].FEATURES if f.feature_type != 'categorical'
            and 'audit_log' not in f.source_tables and f.name not in core.EXCLUDED]


def columns(modules):
    return [*['history__' + c for c in history.COLUMNS],
            *['relation__' + f.name for f in registry(modules)], 'relations_observed']


def snapshot(directory, modules):
    """Never open audit_log, answers, mutation logs, clean tables or curated cases."""
    base = modules['data'].FinancialSnapshot
    schema = modules['schema']
    normalize = modules['features'].norm_reference
    trim = modules['features'].trim_id
    class OperationalSnapshot(base):
        def __init__(self, directory):
            self.directory = Path(directory)
            self.tables, self.by_id = {}, {}
            self.accessed_columns, self.opened_paths, self.issues = set(), [], []
            for table, fields in schema.TABLE_SCHEMAS.items():
                self.tables[table] = []
                if table == 'audit_log':
                    continue
                path = self.directory / (table + '.csv')
                self.opened_paths.append(str(path))
                with path.open(encoding='utf8', newline='') as handle:
                    reader = csv.DictReader(handle)
                    if reader.fieldnames != fields:
                        raise ValueError('Operational schema differs: ' + table)
                    self.tables[table] = list(reader)
                keys = schema.PRIMARY_KEYS[table]
                identities = [tuple(r[k] for k in keys) for r in self.tables[table]]
                if any(not all(k) for k in identities) or len(set(identities)) != len(identities):
                    raise ValueError('Operational primary keys differ: ' + table)
            for table, keys in schema.PRIMARY_KEYS.items():
                if len(keys) == 1:
                    self.by_id[table] = {trim(self.get(table, r, keys[0])) or '': r for r in self.tables[table]}
            groups = {'invoice_lines_by_invoice': ('invoice_lines', 'invoice_id'), 'po_lines_by_po': ('po_lines', 'po_id'),
                'alloc_by_payment': ('payment_allocations', 'payment_id'), 'alloc_by_invoice': ('payment_allocations', 'invoice_id'),
                'approvals_by_invoice': ('approval_events', 'invoice_id'), 'gl_by_source': ('gl_entries', 'source_transaction_id'),
                'gl_by_journal': ('gl_entries', 'journal_id'), 'changes_by_vendor': ('vendor_change_log', 'vendor_id')}
            for attribute, (table, key) in groups.items():
                setattr(self, attribute, self._group(table, key))
            self.audit_by_entity = {}
            self.payments_by_reference, self.banks_by_reference = defaultdict(list), defaultdict(list)
            for table, field, target in [('payments', 'reference_number', self.payments_by_reference),
                                          ('bank_transactions', 'payment_reference', self.banks_by_reference)]:
                for row in self.tables[table]:
                    if key := normalize(self.get(table, row, field)):
                        target[key].append(row)

        def get(self, table, row, field):
            if table == 'audit_log':
                raise ValueError('Audit log is outside the joint model evidence boundary')
            return super().get(table, row, field)
    return OperationalSnapshot(directory)


def expand_history(x, modules):
    relations = pd.DataFrame(np.nan, index=x.index, columns=['relation__' + f.name for f in registry(modules)])
    result = pd.concat([x.rename(columns=lambda name: 'history__' + name), relations], axis=1)
    result['relations_observed'] = 0.
    return validate(result[columns(modules)], modules)


def synb2b(raw, modules):
    return expand_history(history.build(adapters.synb2b(raw)), modules)


def validate(frame, modules):
    if list(frame) != columns(modules) or frame.index.has_duplicates or frame.empty:
        raise ValueError('Joint feature schema or case identities differ')
    values = frame.to_numpy(dtype=float)
    if np.isinf(values).any():
        raise ValueError('Infinite joint feature input')
    return frame.astype(float)


def finrca(directory, routes, ledger_id, modules):
    if any(set(r) != {'case_id', 'primary_entity_type', 'primary_entity_id'} for r in routes):
        raise ValueError('Unwhitelisted routing fields')
    if len({r['case_id'] for r in routes}) != len(routes) or any(r['primary_entity_type'].lower() not in core.SUPPORTED for r in routes):
        raise ValueError('Duplicate case or unsupported primary type')
    data = snapshot(directory, modules)
    source.audit_tables(data, modules['schema'])
    # No annotation/split/type enters the published feature extractor.
    relational = modules['features'].extract_frame(data, routes).set_index('case_id')
    selected = relational[[f.name for f in registry(modules)]].rename(columns=lambda name: 'relation__' + name)
    events, rejected = adapters.finrca(pd.DataFrame(data.tables['invoices']), ledger_id)
    past = history.build(events)
    invoice_ids = [r['primary_entity_id'] if r['primary_entity_type'].lower() == 'invoice' else '__NO_INVOICE_HISTORY__' for r in routes]
    local = past.reindex(invoice_ids).set_axis(relational.index).rename(columns=lambda name: 'history__' + name)
    result = pd.concat([local, selected], axis=1)
    result['relations_observed'] = 1.
    audit = data.audit()
    if audit['status'] != 'PASS' or any('audit_log' in p for p in audit['opened_paths']):
        raise ValueError('Joint operational access audit failed')
    return validate(result[columns(modules)], modules), {'source_access': audit,
        'rejected_positive_history_invoices': rejected,
        'history_rows_available': int(local['history__buyer_history_count'].notna().sum()),
        'cases': len(result), 'operational_tables': 13, 'target_labels_used': False}
