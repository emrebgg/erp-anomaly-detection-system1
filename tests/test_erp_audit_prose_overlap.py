"""Overlap of the two text checkers (prose_lint, prose_audit) on every stored accepted draft.

Documented in docs/TEKNIK_BORC_2026-12-17.md §1. Both get the same party sets (all supplier/buyer ids of the
ledger); record ids and known numbers are not given, so only the role and severity families are compared.
A change in these counts means one checker moved: update the document before merging the checkers.
"""
import json
from collections import Counter

from erp_audit.benchmark import REPORT
from erp_audit.prose_audit import audit
from erp_audit.prose_lint import lint
from erp_audit.synth import generate

FAMILY = {'supplier_called_buyer': 'role', 'buyer_called_supplier': 'role', 'role': 'role',
          'unhedged_severe_claim': 'severity', 'verdict': 'severity', 'unhedged': 'severity'}


def test_role_family_agrees_and_severity_differs_only_on_two_audit_false_alarms():
    parties, table, audit_only = {}, Counter(), []
    for path in sorted(REPORT.glob('llm_*.json')):
        for row in json.loads(path.read_text(encoding='utf-8')).get('rows', []):
            if row.get('status') != 'llm_draft' or not row.get('output'):
                continue
            if row['seed'] not in parties:
                led = generate(row['seed'])
                parties[row['seed']] = ({x['supplier_id'] for t in ('orders', 'invoices') for x in led[t]},
                                        {x['buyer_id'] for t in ('orders', 'invoices') for x in led[t]})
            suppliers, buyers = parties[row['seed']]
            a = {FAMILY.get(w['code']) for w in audit(row['output'], supplier_ids=suppliers, buyer_ids=buyers)}
            b = {FAMILY.get(w['code']) for w in lint(row['output'], suppliers, buyers)}
            for family in ('role', 'severity'):
                table[family, family in b, family in a] += 1
            if 'severity' in a - b:
                audit_only.append((path.name, row['seed'], row['alert']))
    assert sum(table['role', x, y] for x in (0, 1) for y in (0, 1)) == 751
    assert table['role', True, True] == 31 and table['role', True, False] == table['role', False, True] == 0
    assert table['severity', True, True] == table['severity', True, False] == 0
    # "kamu zararı oluşup oluşmadığının belirlenmesi": a hedge prose_audit's HEDGE list misses.
    assert audit_only == [('llm_prompt_roles2_951.json', 952, 'E00040'), ('llm_prompt_roles2_951.json', 953, 'E00040')]
