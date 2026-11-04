"""Developer acceptance cases for bank/ERP reconciliation, not a legal benchmark."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from payables_system2.protocol import digest
from procurement_legal.corpus import Corpus
from procurement_payment.core import assemble, validate_review
from procurement_payment.examples import example

OUT = Path(__file__).resolve().parents[1] / 'docs/research/2026-11-03/payment-controls-v1'


def cases():
    rows = []
    def add(name, data, control, expected):
        rows.append({'id': name, 'input': deepcopy(data), 'control': control, 'expected_statuses': expected})
    for amount, expected in [('0.01', 'review_candidate'), ('900.00', 'review_candidate'), ('999.99', 'review_candidate'),
                             ('1000.00', 'no_signal'), ('1000.01', 'review_candidate'), ('1200.00', 'review_candidate')]:
        for complete in (True, False):
            d = example('balanced'); d['bank_transactions'][0]['amount'] = amount; d['allocations_complete'] = complete
            add('bank-total-' + amount + '-' + str(complete), d, 'allocation_amount', [expected if complete else 'insufficient_evidence'])
    for field in ('account_id', 'transaction_key', 'bank_reference', 'source_reference'):
        d = example('balanced'); d['bank_transactions'][0][field] = ''
        add('missing-' + field, d, 'allocation_amount', ['insufficient_evidence'])
    for field, val in [('status', 'pending'), ('status', 'reversed'), ('direction', 'credit'), ('transaction_type', 'batch'), ('purpose', 'other')]:
        d = example('balanced'); d['bank_transactions'][0][field] = val
        add('excluded-' + field + '-' + val, d, 'allocation_amount', ['excluded'])
    for field in ('direction', 'transaction_type', 'purpose'):
        d = example('balanced'); d['bank_transactions'][0][field] = 'unknown'
        add('unknown-' + field, d, 'allocation_amount', ['insufficient_evidence'])
    for field in ('payments_complete', 'bank_extract_complete'):
        d = example(); d[field] = False
        add('complete-' + field, d, 'allocation_amount', ['insufficient_evidence'])
    for currency in ('USD', 'EUR', 'GBP'):
        d = example(); d['payments'][0]['currency'] = currency
        add('currency-' + currency, d, 'allocation_amount', ['insufficient_evidence'])
    for field in ('buyer_id', 'supplier_id'):
        for mapped in (True, False):
            d = example('balanced'); d['bank_transactions'][0][field] = 'FARKLI-KOD'
            if not mapped: d['bank_transactions'][0]['party_mapping_reference'] = ''
            add('party-' + field + '-' + str(mapped), d, 'allocation_parties', ['review_candidate' if mapped else 'insufficient_evidence'])
    for kind in ('advance', 'unknown'):
        d = example(); d['payments'][0]['kind'] = kind
        add('payment-kind-' + kind, d, 'allocation_amount', ['insufficient_evidence'])
    for second, expected in [('299.99', 'no_signal'), ('300.00', 'no_signal'), ('300.01', 'review_candidate'), ('600.00', 'review_candidate')]:
        d = example('balanced')
        d['payments'][0]['amount'] = d['bank_transactions'][0]['amount'] = '300.00'
        d['payments'][1].update(invoice_id='FATURA-01', amount=second)
        b = deepcopy(d['bank_transactions'][0]); b.update(id='BANKA-02', account_id='HESAP-02', transaction_key='HAREKET-02', amount=second)
        d['bank_transactions'].append(b); d['allocations'][1]['bank_transaction_id'] = 'BANKA-02'
        add('invoice-total-' + second, d, 'invoice_payment_total', [expected])
    d = example('balanced'); pending = deepcopy(d['bank_transactions'][0]); pending.update(id='PENDING', status='pending'); d['bank_transactions'].append(pending)
    add('pending-state-same-key', d, 'shared_reference', ['no_signal'])
    d = example('balanced'); original = deepcopy(d['bank_transactions'][0]); original['id'] = 'DUPLICATE'; d['bank_transactions'].append(original)
    add('duplicate-real-bank-key', d, 'shared_reference', ['insufficient_evidence'])
    d = example('balanced'); reverse = deepcopy(d['bank_transactions'][0]); reverse.update(id='REV', direction='credit', reversal_of_id='BANKA-01'); d['bank_transactions'].append(reverse)
    add('bank-reversal-needs-netting', d, 'shared_reference', ['insufficient_evidence'])
    d = example('balanced'); reverse = deepcopy(d['bank_transactions'][0]); reverse.update(id='REV', direction='credit', reversal_of_id='EKSIK'); d['bank_transactions'].append(reverse)
    add('dangling-bank-reversal', d, 'bank_reversal_link', ['insufficient_evidence'])
    d = example('balanced'); d['invoices'][0]['date'] = '2026-10-06'
    add('preinvoice-transfer', d, 'allocation_amount', ['insufficient_evidence'])
    for complete in (True, False):
        d = example('balanced'); d['allocations'] = []; d['allocations_complete'] = complete
        add('unmatched-bank-' + str(complete), d, 'bank_link', ['review_candidate' if complete else 'insufficient_evidence'])
    d = example('balanced'); d['invoices'] = []
    add('missing-invoices', d, 'allocation_amount', ['insufficient_evidence'])
    d = example('unresolved')
    add('reference-without-bank-evidence', d, 'shared_reference', ['insufficient_evidence'])
    for name in ('private_hospital', 'private_company'):
        d = example(); d['context'].update(institution_type=name, budget_scope='exempt')
        add('operational-check-' + name, d, 'allocation_amount', ['review_candidate'])
    return rows


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def run():
    corpus = Corpus(); inputs = cases()
    OUT.mkdir(parents=True, exist_ok=False)
    save(OUT / 'plan.json', {'kind': 'developer_controlled_acceptance', 'legal_validation': False, 'independent_test': False,
                           'scope': 'Bank/invoice totals, legitimate multi-invoice allocation, references, parties, reversals, scope and source abstention',
                           'labels': 'Explicit developer expectations; no expert labels or real institution data', 'case_count': len(inputs)})
    save(OUT / 'inputs-and-expectations.json', inputs)
    results = []
    for row in inputs:
        value = assemble(row['input'], 'a' * 64, corpus)
        validate_review(value, 'a' * 64)
        actual = [c['status'] for c in value['checks'] if c['control'] == row['control']]
        passed = actual == row['expected_statuses']
        assert value['source_promotion_allowed'] is False and value['confirmed_violation_count'] is None
        assert all(e['legal_state'] in ('insufficient_basis', 'no_legal_basis') and e['legal_verdict'] == 'not_determined' for e in value['entries'])
        results.append({'id': row['id'], 'passed': passed, 'actual': actual, 'expected': row['expected_statuses'], 'result': value})
    report = {'passed': all(r['passed'] for r in results), 'checks': len(results), 'distinct_inputs': len({digest(r['input']) for r in inputs}),
              'legal_validation': False, 'semantic_validation': False, 'independent_test': False, 'source_promotion_allowed': False,
              'failures': [r['id'] for r in results if not r['passed']]}
    save(OUT / 'results.json', results); save(OUT / 'report.json', report)
    save(OUT / 'manifest.json', {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.glob('*.json'))})
    print(json.dumps(report))
    if not report['passed']: raise ValueError('payment_acceptance_failed')


def verify():
    manifest = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
    assert all(sha256((OUT / name).read_bytes()).hexdigest() == expected for name, expected in manifest.items())
    for r in json.loads((OUT / 'results.json').read_text(encoding='utf-8')): validate_review(r['result'], 'a' * 64)
    print('Payment acceptance files and saved results verified.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['run', 'verify'])
    if parser.parse_args().action == 'run': run()
    else: verify()
