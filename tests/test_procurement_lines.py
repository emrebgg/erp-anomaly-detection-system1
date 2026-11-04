from copy import deepcopy
import pytest
from pydantic import ValidationError

from procurement_legal.engine import analyze
from procurement_legal.line_matching import evaluate_lines
from procurement_legal.schemas import ReviewRequest
from procurement_legal.scenarios import line_case


def checks(data, control):
    return [r for r in evaluate_lines(ReviewRequest.model_validate(data)) if r['control'] == control]


def status(data, control):
    return [r['status'] for r in checks(data, control)]


def test_two_partial_deliveries_cover_full_payment():
    for control in ('line_price', 'line_quantity', 'line_acceptance'):
        assert status(line_case(), control) == ['no_signal']


def test_overprice_overquantity_and_acceptance_are_separate_controls():
    data = line_case(); data['invoice_lines'][0].update(quantity='12', unit_price='11')
    for c in ('line_price', 'line_quantity', 'line_acceptance'):
        assert status(data, c) == ['review_candidate']


@pytest.mark.parametrize('patch', [{'currency': 'USD'}, {'price_basis': 'including_vat'}, {'price_basis': 'unknown'}])
def test_incomparable_price_abstains(patch):
    data = line_case(); data['invoice_lines'][0].update(patch)
    assert status(data, 'line_price') == ['insufficient_evidence']


@pytest.mark.parametrize('patch', [{'unit': 'kutu'}, {'product_id': 'different'}, {'order_line_id': 'missing'}, {'invoice_id': 'missing'}])
def test_mismatched_or_missing_document_line_never_guessed(patch):
    data = line_case(); data['invoice_lines'][0].update(patch)
    for c in ('line_price', 'line_quantity', 'line_acceptance'):
        assert status(data, c) == ['insufficient_evidence']


@pytest.mark.parametrize('patch', [{'amount': '40'}, {'kind': 'advance'}, {'kind': 'unknown'}, {'bank_reference': None}])
def test_partial_or_advance_payment_does_not_invent_paid_quantity(patch):
    data = line_case(); data['payments'][0].update(patch)
    assert status(data, 'line_acceptance') == ['insufficient_evidence']


def test_same_day_receipt_order_is_uncertain():
    data = line_case(); data['receipts'][1]['date'] = data['payments'][0]['date']
    assert status(data, 'line_acceptance') == ['insufficient_evidence']


def test_returns_before_payment_reduce_quantity_but_later_returns_do_not_rewrite_history():
    data = line_case()
    data['receipts'].append({'id': 'return', 'order_id': 'o', 'date': '2026-10-04', 'accepted': True})
    data['receipt_lines'].append({**data['receipt_lines'][0], 'id': 'return-line', 'receipt_id': 'return', 'quantity': '2', 'event': 'return'})
    assert status(data, 'line_acceptance') == ['review_candidate']
    data['receipts'][-1]['date'] = '2026-10-06'
    assert status(data, 'line_acceptance') == ['no_signal']


def test_multiple_invoices_cannot_reuse_same_accepted_goods():
    data = line_case()
    data['invoices'].append({**data['invoices'][0], 'id': 'i2', 'invoice_no': 'DEMO-2'})
    data['invoice_lines'].append({**data['invoice_lines'][0], 'id': 'il2', 'invoice_id': 'i2'})
    data['payments'].append({**data['payments'][0], 'id': 'p2', 'invoice_id': 'i2', 'bank_reference': 'DEMO-BANK-2', 'date': '2026-10-06'})
    assert status(data, 'line_acceptance') == ['no_signal', 'review_candidate']
    assert status(data, 'line_quantity') == ['review_candidate']


def test_partially_paid_other_invoice_makes_receipt_allocation_uncertain():
    data = line_case()
    data['invoices'].append({**data['invoices'][0], 'id': 'i2', 'invoice_no': 'DEMO-2'})
    data['invoice_lines'].append({**data['invoice_lines'][0], 'id': 'il2', 'invoice_id': 'i2'})
    data['payments'].append({**data['payments'][0], 'id': 'p2', 'invoice_id': 'i2', 'amount': '20', 'bank_reference': 'DEMO-BANK-2'})
    assert set(status(data, 'line_acceptance')) == {'insufficient_evidence'}


@pytest.mark.parametrize('quantity,expected', [('10', 'no_signal'), ('12', 'review_candidate')])
def test_other_buyers_bank_reference_does_not_change_paid_acceptance(quantity, expected):
    data = line_case()
    data['invoice_lines'][0]['quantity'] = quantity
    original = checks(data, 'line_acceptance')
    data['invoices'].append({**deepcopy(data['invoices'][0]), 'id': 'other-invoice',
                            'order_id': None, 'buyer_id': 'other-hospital'})
    data['payments'].append({**deepcopy(data['payments'][0]), 'id': 'other-payment',
                            'invoice_id': 'other-invoice'})
    assert status(data, 'line_acceptance') == [expected]
    assert checks(data, 'line_acceptance') == original


def test_same_buyers_repeated_bank_reference_still_requires_reconciliation():
    data = line_case()
    data['invoice_lines'][0]['quantity'] = '12'
    data['invoices'].append({**deepcopy(data['invoices'][0]), 'id': 'other-invoice',
                            'order_id': None})
    data['payments'].append({**deepcopy(data['payments'][0]), 'id': 'other-payment',
                            'invoice_id': 'other-invoice'})
    assert status(data, 'line_acceptance') == ['insufficient_evidence']


def test_repeated_reference_with_unknown_buyer_still_requires_reconciliation():
    data = line_case()
    data['invoice_lines'][0]['quantity'] = '12'
    data['payments'].append({**deepcopy(data['payments'][0]), 'id': 'unlinked-payment',
                            'invoice_id': 'missing-invoice'})
    assert status(data, 'line_acceptance') == ['insufficient_evidence']


@pytest.mark.parametrize('flag', ['order_lines_complete', 'invoice_lines_complete', 'receipt_lines_complete', 'receipts_complete', 'payments_complete'])
def test_incomplete_history_abstains(flag):
    data = line_case(); data[flag] = False
    assert status(data, 'line_acceptance') == ['insufficient_evidence']


@pytest.mark.parametrize('field,value', [('quantity', True), ('quantity', 'NaN'), ('quantity', '0'), ('unit_price', False), ('unit_price', '-1')])
def test_invalid_numeric_input_rejected(field, value):
    data = line_case(); data['invoice_lines'][0][field] = value
    with pytest.raises(ValidationError): ReviewRequest.model_validate(data)


def test_credit_without_original_link_abstains():
    data = line_case(); data['invoice_lines'][0]['kind'] = 'credit'
    assert status(data, 'line_quantity') == status(data, 'line_acceptance') == ['insufficient_evidence']


def test_legal_scope_and_operational_quantity_remain_independent():
    data = line_case(); data['invoice_lines'][0]['quantity'] = '12'
    data['orders'][0]['method'] = 'direct_22d'
    result = analyze(ReviewRequest.model_validate(data))
    f = next(f for f in result['findings'] if f['control'] == 'line_acceptance')
    assert f['status'] == 'review_candidate'
    assert f['legal_references'][-1]['applicability']['eligibility'] == 'out_of_scope'
    assert result['legal_validation'] is False
