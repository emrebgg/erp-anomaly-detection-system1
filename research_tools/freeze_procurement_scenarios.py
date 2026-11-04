"""Explicit developer scenario specifications. Never derives answers from the engine.

Run intentionally when reviewing changes to the fixed regression set. This is not
an independent holdout, expert legal annotation, or a real-hospital benchmark.
"""
from copy import deepcopy
import json
from pathlib import Path

from procurement_legal.examples import examples
from procurement_legal.scenarios import line_case

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/'procurement_legal/evaluation_cases'


def freeze():
    inputs, controls, legal = [], [], []

    def add(id, body, expected):
        inputs.append({'id': id, 'input': body})
        controls.extend({'case_id': id, 'control': key, 'expected': value} for key, value in expected.items())

    def lc(id, mutate, expected):
        body = line_case(); mutate(body); add(id, body, expected)

    def update(table, patch):
        return lambda d: d[table][0].update(patch)

    ok = dict.fromkeys(('line_price', 'line_quantity', 'line_acceptance'), 'no_signal')
    add('two-partial-deliveries', line_case(), ok)
    lc('overprice', update('invoice_lines', {'unit_price': '11'}), {**ok, 'line_price': 'review_candidate'})
    lc('discount', update('invoice_lines', {'unit_price': '9'}), ok)
    lc('overquantity', update('invoice_lines', {'quantity': '12'}), {**ok, 'line_quantity': 'review_candidate', 'line_acceptance': 'review_candidate'})
    lc('fractional-equal', lambda d: [d['order_lines'][0].update(quantity='10.000001'), d['invoice_lines'][0].update(quantity='10.000001'), d['receipt_lines'][1].update(quantity='6.000001')], ok)
    lc('short-delivery', update('receipt_lines', {'quantity': '2'}), {**ok, 'line_acceptance': 'review_candidate'})
    for id, patch in [('different-currency', {'currency': 'USD'}), ('unknown-vat', {'price_basis': 'unknown'}), ('different-vat', {'price_basis': 'including_vat'})]:
        lc(id, update('invoice_lines', patch), {**ok, 'line_price': 'insufficient_evidence'})
    lc('missing-contract', update('order_lines', {'agreement_reference': ''}), {**ok, 'line_price': 'insufficient_evidence'})
    for id, patch in [('different-unit', {'unit': 'kutu'}), ('different-product', {'product_id': 'other'}), ('dangling-order-line', {'order_line_id': 'missing'}), ('dangling-invoice', {'invoice_id': 'missing'})]:
        lc(id, update('invoice_lines', patch), dict.fromkeys(ok, 'insufficient_evidence'))
    for id, patch in [('partial-payment', {'amount': '40'}), ('advance', {'kind': 'advance'}), ('unknown-payment', {'kind': 'unknown'}), ('missing-bank-reference', {'bank_reference': None})]:
        lc(id, update('payments', patch), {**ok, 'line_acceptance': 'insufficient_evidence'})
    lc('same-day', lambda d: d['receipts'][1].update(date='2026-10-05'), {**ok, 'line_acceptance': 'insufficient_evidence'})
    for flag in ('order_lines_complete', 'invoice_lines_complete', 'receipt_lines_complete', 'receipts_complete', 'payments_complete'):
        expected = {**ok, 'line_acceptance': 'insufficient_evidence'}
        if flag in ('order_lines_complete', 'invoice_lines_complete'):
            expected['line_quantity'] = 'insufficient_evidence'
        lc(flag+'-missing', lambda d, flag=flag: d.update({flag: False}), expected)
    lc('credit-unlinked', update('invoice_lines', {'kind': 'credit'}), dict.fromkeys(ok, 'insufficient_evidence'))

    def returned(d, on):
        d['receipts'].append({'id': 'ret', 'order_id': 'o', 'date': on, 'accepted': True})
        d['receipt_lines'].append({**d['receipt_lines'][0], 'id': 'retline', 'receipt_id': 'ret', 'quantity': '2', 'event': 'return'})
    lc('return-before', lambda d: returned(d, '2026-10-04'), {**ok, 'line_acceptance': 'review_candidate'})
    lc('return-after', lambda d: returned(d, '2026-10-06'), ok)

    def twice(d):
        d['invoices'].append({**d['invoices'][0], 'id': 'i2', 'invoice_no': 'DEMO-2'})
        d['invoice_lines'].append({**d['invoice_lines'][0], 'id': 'il2', 'invoice_id': 'i2'})
        d['payments'].append({**d['payments'][0], 'id': 'p2', 'invoice_id': 'i2', 'bank_reference': 'DEMO-BANK-2', 'date': '2026-10-06'})
    lc('two-bills-one-receipt-pool', twice, {**ok, 'line_quantity': 'review_candidate', 'line_acceptance': 'review_candidate'})

    original = {e['id']: e['payload'] for e in examples()['items']}
    for id, checks in [
        ('public_signals', {'invoice_repeat': 'review_candidate', 'payment_repeat': 'review_candidate', 'split_purchase': 'review_candidate'}),
        ('consistent', {'invoice_repeat': 'no_signal', 'payment_repeat': 'no_signal', 'acceptance_before_payment': 'no_signal'}),
        ('incomplete', {'payment_repeat': 'insufficient_evidence', 'acceptance_before_payment': 'insufficient_evidence'}),
        ('private', {'invoice_repeat': 'review_candidate', 'payment_repeat': 'review_candidate'}),
        ('dated_limit', {'direct_22d_limit': 'review_candidate'})]:
        add(id, deepcopy(original[id]), checks)

    # These are legal-reference policy expectations, not verdicts on conduct.
    for id, country, on, eligibility, temporal in [
        ('vuk-current', 'TR', '2026-10-10', 'candidate', 'verified'),
        ('vuk-before-effective', 'TR', '1980-12-31', 'candidate', 'unverified'),
        ('vuk-effective-day', 'TR', '1981-01-01', 'candidate', 'verified'),
        ('vuk-foreign', 'foreign', '2026-10-10', 'out_of_scope', 'verified'),
        ('vuk-unknown-country', 'unknown', '2026-10-10', 'unknown', 'verified'),
        ('vuk-after-verification', 'TR', '2026-11-02', 'candidate', 'unverified')]:
        d = line_case(); d['context'].update(country=country, audit_date=on)
        d.update(orders=[], payments=[], receipts=[], order_lines=[], invoice_lines=[], receipt_lines=[])
        d['invoices'] = [{**d['invoices'][0], 'order_id': None, 'date': on}]
        d['invoices'].append({**d['invoices'][0], 'id': 'i2'})
        add(id, d, {'invoice_repeat': 'review_candidate'})
        legal.append(dict(case_id=id, control='invoice_repeat', source_id='TR-213-230', eligibility=eligibility, temporal_status=temporal))
    for id, patch, method, expected in [
        ('goods-scoped', {}, 'open', 'candidate'),
        ('goods-unknown', {'acceptance_scope': 'unknown', 'acceptance_scope_reference': ''}, 'open', 'unknown'),
        ('goods-direct', {}, 'direct_22d', 'out_of_scope'),
        ('goods-exempt', {'procurement_scope': 'exempt'}, 'open', 'out_of_scope'),
        ('goods-foreign', {'country': 'foreign'}, 'open', 'out_of_scope')]:
        d = line_case(); d['context'].update(patch); d['orders'][0]['method'] = method
        d['receipt_lines'][0]['quantity'] = '2'
        add(id, d, {'line_acceptance': 'review_candidate'})
        legal.append(dict(case_id=id, control='line_acceptance', source_id='TR-GOODS-ACCEPTANCE', eligibility=expected, temporal_status='verified'))
    legal.append(dict(case_id='public_signals', control='payment_repeat', source_id='TR-5018-33', eligibility='candidate', temporal_status='unverified'))
    DEST.mkdir(exist_ok=True)
    for file, value in [('inputs.json', {'schema_version': 1, 'synthetic': True, 'items': inputs}),
                        ('answers.json', {'author': 'developer', 'expert_validated': False, 'independent_holdout': False, 'controls': controls, 'legal_reference_policy': legal})]:
        (DEST/file).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps({'cases': len(inputs), 'control_checks': len(controls), 'legal_policy_checks': len(legal)}))


if __name__ == '__main__':
    freeze()
