"""Operational requests, no gold labels, artifact bundles or classifier fitting."""
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

from invoice_benchmark.live import ENGINE_SHA256, LiveInvoiceRequest, analyze, examples
from invoice_benchmark.source import digest


def payload(identity='normal'):
    return next(item['payload'] for item in examples()['items'] if item['id'] == identity)


def run(value):
    return analyze(LiveInvoiceRequest.model_validate(value))


def test_plain_invoice_is_checked_without_orders_or_frozen_model_data():
    request = payload()
    before = deepcopy(request)
    result = run(request)
    assert result['decision'] == 'auto_approve' and not result['findings']
    assert result['scope'] == 'invoice_only'
    assert result['precision'] is None and result['recall'] is None
    assert not result['system2_used']
    assert result['engine_sha256'] == ENGINE_SHA256
    assert result['input_sha256'] == run(request)['input_sha256']
    assert any('mükerrerlik' in value for value in result['not_checked'])
    assert request == before


@pytest.mark.parametrize(('identity', 'decision', 'code'), [
    ('total', 'needs_review', 'TOTAL_MISMATCH'),
    ('quantity', 'needs_review', 'LINE_AMOUNT_MISMATCH'),
    ('duplicate', 'reject', 'DUPLICATE_INVOICE'),
    ('price', 'needs_review', 'PRICE_VARIANCE'),
    ('receipt', 'needs_review', 'QUANTITY_EXCEEDS_RECEIPT'),
])
def test_independent_teaching_inputs_report_observable_evidence(identity, decision, code):
    result = run(payload(identity))
    assert result['decision'] == decision
    assert {finding['code'] for finding in result['findings']} == {code}
    assert result['findings'][0]['evidence']


def test_correcting_the_total_removes_the_finding_and_changes_input_identity():
    request = payload('total')
    before = run(request)
    request['invoice']['total'] = '1200'
    corrected = run(request)
    assert corrected['decision'] == 'auto_approve'
    assert corrected['input_sha256'] != before['input_sha256']


def test_duplicate_history_is_request_local_and_not_learned_across_calls():
    assert run(payload('duplicate'))['decision'] == 'reject'
    assert run(payload('normal'))['decision'] == 'auto_approve'


def test_syntactically_valid_negative_invoice_quantity_is_a_business_finding():
    request = payload()
    request['invoice']['line_items'][0]['quantity'] = '-1'
    assert 'INVALID_LINE_VALUE' in {item['code'] for item in run(request)['findings']}


def test_consistent_negative_discount_is_not_silently_approved():
    request = payload()
    request['invoice'].update(discount='-100', total='1300')
    result = run(request)
    assert result['decision'] == 'needs_review'
    assert {item['code'] for item in result['findings']} == {'NEGATIVE_DISCOUNT'}


def test_excess_discount_is_reviewed_even_when_total_arithmetic_balances():
    request = payload()
    request['invoice'].update(discount='1100', total='100')
    assert 'DISCOUNT_EXCEEDS_SUBTOTAL' in {item['code'] for item in run(request)['findings']}


@pytest.mark.parametrize('location', ['request', 'invoice', 'line', 'history', 'order', 'receipt'])
def test_nested_expected_or_fraud_fields_are_rejected_instead_of_ignored(location):
    request = payload('receipt' if location in ('order', 'receipt') else 'duplicate')
    target = {'request': request, 'invoice': request['invoice'], 'line': request['invoice']['line_items'][0],
              'history': request['history'][0] if request['history'] else {},
              'order': request['purchase_orders'][0] if request['purchase_orders'] else {},
              'receipt': request['receipts'][0] if request['receipts'] else {}}[location]
    target['expected_decision'] = 'auto_approve'
    with pytest.raises(ValidationError):
        LiveInvoiceRequest.model_validate(request)


@pytest.mark.parametrize('value', ['NaN', 'Infinity', '1e20', '9999999999999', '1.00001', '1,00', 1200, True])
def test_money_requires_bounded_decimal_text(value):
    request = payload()
    request['invoice']['total'] = value
    with pytest.raises(ValidationError):
        LiveInvoiceRequest.model_validate(request)


def test_context_identity_and_cutoff_are_validated_before_matching():
    request = payload('price')
    request['purchase_orders'].append(deepcopy(request['purchase_orders'][0]))
    request['purchase_orders'][1]['po_number'] = '1'
    with pytest.raises(ValidationError, match='sipariş numaraları'):
        LiveInvoiceRequest.model_validate(request)
    request = payload('receipt')
    request['receipts'][0]['date'] = '2026-10-17'
    with pytest.raises(ValidationError, match='Gelecekteki'):
        LiveInvoiceRequest.model_validate(request)
    request = payload('receipt')
    request['receipts'][0]['lines'][0]['quantity'] = '-5'
    with pytest.raises(ValidationError, match='negatif'):
        LiveInvoiceRequest.model_validate(request)


def test_receipt_duplicates_do_not_inflate_the_matched_quantity():
    request = payload('receipt')
    request['receipts'].append(deepcopy(request['receipts'][0]))
    with pytest.raises(ValidationError, match='kimlikleri'):
        LiveInvoiceRequest.model_validate(request)
    request['receipts'].pop()
    request['receipts'][0]['lines'].append(deepcopy(request['receipts'][0]['lines'][0]))
    with pytest.raises(ValidationError, match='tekil'):
        LiveInvoiceRequest.model_validate(request)


def test_negative_history_cannot_reduce_cumulative_invoiced_quantity():
    request = payload('duplicate')
    request['history'][0]['line_items'][0]['quantity'] = '-100'
    with pytest.raises(ValidationError, match='Geçmiş bağlamı'):
        LiveInvoiceRequest.model_validate(request)


def test_scope_does_not_silently_ignore_supplied_purchase_context():
    request = payload('price')
    request['scope'] = 'invoice_only'
    with pytest.raises(ValidationError, match='bağlamını boş'):
        LiveInvoiceRequest.model_validate(request)


def test_dates_are_iso_text_not_unix_timestamp_coercions():
    request = payload()
    request['as_of'] = 1792108800
    with pytest.raises(ValidationError, match='YYYY-MM-DD'):
        LiveInvoiceRequest.model_validate(request)


def test_bound_control_engine_and_saved_experiments_remain_unchanged():
    root = Path(__file__).resolve().parents[1]
    assert digest(root / 'invoice_benchmark/controls_v2.py') == ENGINE_SHA256
    for name in ('synb2b_v1', 'invoice_controls_v1', 'invoice_controls_v2'):
        evidence = root / 'docs/benchmarks' / name
        before = {file.name: digest(file) for file in evidence.iterdir()}
        run(payload('duplicate'))
        assert before == {file.name: digest(file) for file in evidence.iterdir()}
