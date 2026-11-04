"""Index duplicate-invoice candidates without altering pinned publisher bytes.

The original loop filters the entire invoice table by vendor. The compiled
copy replaces exactly that iterable with a vendor index, preserving order and
the original filtering expressions. No process-global monkeypatch is used.
"""
import ast
from collections import defaultdict
from functools import lru_cache
import inspect
import textwrap

import pandas as pd
from joint_finance import features as base
from joint_finance_v2 import features as enriched
from portable_invoices import adapters, features as history
from finrca_benchmark import source


def extractor_class(module):
    tree = ast.parse(textwrap.dedent(inspect.getsource(module.FeatureExtractor.extract)))
    changes = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.For) and ast.unparse(node.iter) == "self.s.tables['invoices']":
            node.iter = ast.parse('self._invoices_by_vendor.get(vendor_id, [])', mode='eval').body
            changes += 1
    if changes != 1:
        raise ValueError('Pinned duplicate loop changed; optimization refused')
    ast.fix_missing_locations(tree)
    namespace = dict(vars(module))
    for name in ['parse_decimal', 'parse_date', 'parse_ts', 'norm_text', 'norm_status',
                 'norm_reference', 'trim_id', 'reference_similarity']:
        namespace[name] = lru_cache(maxsize=100000)(namespace[name])
    exec(compile(tree, '<indexed-public-finrca-extract>', 'exec'), namespace)

    class IndexedExtractor(module.FeatureExtractor):
        extract = namespace['extract']

        def __init__(self, snapshot):
            super().__init__(snapshot)
            self._invoices_by_vendor = defaultdict(list)
            for row in snapshot.tables['invoices']:
                vendor = module.trim_id(snapshot.get('invoices', row, 'vendor_id'))
                self._invoices_by_vendor[vendor].append(row)
            self._eligible = {id(row): super(IndexedExtractor, self)._eligible_bank(row)
                              for row in snapshot.tables['bank_transactions']}

        def _eligible_bank(self, row):
            return self._eligible[id(row)]

    return IndexedExtractor


def finrca(directory, routes, ledger_id, modules):
    required = {'case_id', 'primary_entity_type', 'primary_entity_id'}
    if any(set(r) != required for r in routes) or len({r['case_id'] for r in routes}) != len(routes):
        raise ValueError('Unique whitelisted routes required')
    if any(r['primary_entity_type'].lower() not in {'invoice','payment','bank_transaction','gl_journal'} for r in routes):
        raise ValueError('Unsupported operational entity')
    data = base.snapshot(directory, modules)
    source.audit_tables(data, modules['schema'])
    engine = extractor_class(modules['features'])(data)
    relations = pd.DataFrame([engine.extract(r) for r in routes]).set_index('case_id')
    selected = relations[[f.name for f in base.registry(modules)]].rename(columns=lambda c: 'relation__'+c)
    events, rejected = adapters.finrca(pd.DataFrame(data.tables['invoices']), ledger_id)
    past = history.build(events)
    invoice_ids = [r['primary_entity_id'] if r['primary_entity_type'].lower() == 'invoice'
                   else '__NO_INVOICE_HISTORY__' for r in routes]
    local = past.reindex(invoice_ids).set_axis(relations.index).rename(columns=lambda c: 'history__'+c)
    result = pd.concat([local, selected], axis=1)
    result['relations_observed'] = 1.
    audit = data.audit()
    if audit['status'] != 'PASS' or any('audit_log' in p for p in audit['opened_paths']):
        raise ValueError('Operational access boundary violated')
    return enriched.extend(base.validate(result[base.columns(modules)], modules), None, modules), {
        'source_access': audit, 'rejected_positive_history_invoices': rejected,
        'cases': len(result), 'target_labels_used': False, 'optimization': 'vendor index and bounded pure normalization caches'}
