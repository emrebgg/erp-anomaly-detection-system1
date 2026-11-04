"""Focused tests for explicitly linked quantity credits and settlement-time history."""
from copy import deepcopy

import pytest

from procurement_legal.line_matching import evaluate_lines
from procurement_legal.schemas import ReviewRequest
from procurement_legal.scenarios import line_case, line_examples


def results(data, control):
    return [r for r in evaluate_lines(ReviewRequest.model_validate(deepcopy(data))) if r['control'] == control]


def status(data, control):
    return [r['status'] for r in results(data, control)]


def signal_case():
    """The published line_signals payload: 12 invoiced against 10 ordered."""
    return deepcopy(next(e['payload'] for e in line_examples() if e['id'] == 'line_signals'))


def add_credit(data, cid, quantity, *, date='2026-10-06', original='il',
               header_status='credit', line_kind='credit',
               effect='quantity_correction', invoice_patch=None, line_patch=None):
    """Copy the original invoice/line so every unpatched link field remains equal."""
    original_line = next(line for line in data['invoice_lines'] if line['id'] == original)
    source = next(invoice for invoice in data['invoices'] if invoice['id'] == original_line['invoice_id'])
    invoice = {**source, 'id': f'ci-{cid}', 'invoice_no': f'CREDIT-{cid}',
               'date': date, 'status': header_status, 'amount': '1'}
    if invoice_patch:
        invoice.update(invoice_patch)
    data['invoices'].append(invoice)
    line = {**original_line, 'id': f'cl-{cid}', 'invoice_id': invoice['id'],
            'kind': line_kind, 'credit_for_line_id': original,
            'credit_effect': effect, 'quantity': quantity}
    if line_patch:
        line.update(line_patch)
    data['invoice_lines'].append(line)
    return invoice, line


def two_invoice_case():
    """One order line split across two invoices; i2 is partially paid before i1 settles."""
    data = line_case()
    base_invoice = data['invoices'][0]
    base_line = data['invoice_lines'][0]
    data['invoices'] = [
        {**base_invoice, 'id': 'i1', 'invoice_no': 'DEMO-1', 'amount': '40', 'date': '2026-10-02'},
        {**base_invoice, 'id': 'i2', 'invoice_no': 'DEMO-2', 'amount': '60', 'date': '2026-10-02'},
    ]
    data['invoice_lines'] = [
        {**base_line, 'id': 'il1', 'invoice_id': 'i1', 'quantity': '4'},
        {**base_line, 'id': 'il2', 'invoice_id': 'i2', 'quantity': '6'},
    ]
    data['payments'] = [
        {'id': 'pa', 'invoice_id': 'i1', 'date': '2026-10-04', 'amount': '40', 'currency': 'TRY',
         'kind': 'settlement', 'bank_reference': 'BANK-A'},
        {'id': 'pb1', 'invoice_id': 'i2', 'date': '2026-10-03', 'amount': '30', 'currency': 'TRY',
         'kind': 'settlement', 'bank_reference': 'BANK-B1'},
        {'id': 'pb2', 'invoice_id': 'i2', 'date': '2026-10-07', 'amount': '30', 'currency': 'TRY',
         'kind': 'settlement', 'bank_reference': 'BANK-B2'},
    ]
    data['receipts'] = [
        {'id': 'r1', 'order_id': 'o', 'date': '2026-10-02', 'accepted': True},
        {'id': 'r2', 'order_id': 'o', 'date': '2026-10-03', 'accepted': True},
    ]
    data['receipt_lines'] = [
        {'id': 'rl1', 'receipt_id': 'r1', 'order_line_id': 'ol', 'product_id': 'DEMO-PRODUCT',
         'unit': 'adet', 'quantity': '4'},
        {'id': 'rl2', 'receipt_id': 'r2', 'order_line_id': 'ol', 'product_id': 'DEMO-PRODUCT',
         'unit': 'adet', 'quantity': '6'},
    ]
    return data


# --- quantity credits -------------------------------------------------------

def test_verified_partial_quantity_credit_nets_original_quantity():
    data = signal_case()
    add_credit(data, 'a', '2')

    assert status(data, 'line_credit') == ['no_signal']
    # 12 invoiced - 2 credited = 10, exactly the ordered quantity.
    assert status(data, 'line_quantity') == ['no_signal']
    assert status(data, 'line_price') == ['review_candidate']
    assert status(data, 'line_acceptance') == ['review_candidate']


def test_multiple_quantity_credits_accumulate_before_netting():
    data = signal_case()
    add_credit(data, 'a', '1')
    # 12 - 1 = 11 still exceeds the ordered 10.
    assert status(data, 'line_quantity') == ['review_candidate']
    assert status(data, 'line_credit') == ['no_signal']

    add_credit(data, 'b', '2')
    # 12 - 1 - 2 = 9 no longer exceeds the ordered 10.
    assert status(data, 'line_quantity') == ['no_signal']
    assert status(data, 'line_credit') == ['no_signal']


def test_overcredited_original_is_candidate_and_quantity_is_uncertain():
    data = signal_case()
    add_credit(data, 'a', '7')
    add_credit(data, 'b', '6')  # 7 + 6 = 13 > 12

    assert status(data, 'line_credit') == ['review_candidate']
    assert status(data, 'line_quantity') == ['insufficient_evidence']
    assert status(data, 'line_price') == ['insufficient_evidence']
    # Both credits are dated after the payment, so payment-time acceptance is untouched.
    assert status(data, 'line_acceptance') == ['review_candidate']


@pytest.mark.parametrize('effect', ['unknown', 'price_adjustment'])
def test_credit_effect_must_be_quantity_correction(effect):
    data = signal_case()
    add_credit(data, 'a', '2', effect=effect)

    assert status(data, 'line_credit') == ['insufficient_evidence']
    assert status(data, 'line_quantity') == ['insufficient_evidence']
    assert status(data, 'line_price') == ['insufficient_evidence']


def test_credit_header_must_be_a_credit_document():
    data = signal_case()
    add_credit(data, 'a', '2', header_status='issued')

    assert status(data, 'line_credit') == ['insufficient_evidence']
    # The credit row itself abstains, and the original line's quantity also abstains.
    assert status(data, 'line_quantity') == ['insufficient_evidence', 'insufficient_evidence']


def test_credit_line_kind_must_be_credit():
    data = signal_case()
    # A charge line cannot carry a credit link, per the line schema.
    add_credit(data, 'a', '2', line_kind='charge', effect='unknown',
               line_patch={'credit_for_line_id': None})

    assert status(data, 'line_credit') == ['insufficient_evidence']
    assert status(data, 'line_quantity') == ['insufficient_evidence']


@pytest.mark.parametrize('patch', [
    {'date': '2026-10-01'},
    {'line_patch': {'credit_for_line_id': None}},
    {'line_patch': {'credit_for_line_id': 'missing'}},
    {'line_patch': {'order_line_id': 'missing-ol'}},
    {'line_patch': {'unit_price': '11'}},
    {'line_patch': {'price_basis': 'including_vat'}},
    {'line_patch': {'currency': 'USD'}},
    {'line_patch': {'product_id': 'OTHER'}},
    {'line_patch': {'unit': 'kutu'}},
])
def test_unverified_credit_link_never_verifies_or_nets(patch):
    data = signal_case()
    add_credit(data, 'a', '2', **patch)

    assert status(data, 'line_credit') == ['insufficient_evidence']
    assert status(data, 'line_quantity') == ['insufficient_evidence']
    assert status(data, 'line_price') == ['insufficient_evidence']


def test_credit_invoice_must_belong_to_the_same_order():
    data = signal_case()
    data['orders'].append({'id': 'o2', 'buyer_id': 'b', 'supplier_id': 's', 'date': '2026-10-01',
                           'amount': '100', 'currency': 'TRY', 'method': 'open'})
    add_credit(data, 'a', '2', invoice_patch={'order_id': 'o2'})

    assert status(data, 'line_credit') == ['insufficient_evidence']
    assert status(data, 'line_quantity') == ['insufficient_evidence']


def test_credit_outside_order_and_party_chain_is_not_linked():
    data = signal_case()
    # No order on the header, and different parties: the schema cannot check the
    # invoice/order party pair, so the link itself must refuse to verify it.
    add_credit(data, 'a', '2', invoice_patch={'order_id': None, 'buyer_id': 'other-buyer'})

    assert status(data, 'line_credit') == ['insufficient_evidence']
    assert status(data, 'line_quantity') == ['insufficient_evidence']


def test_quantity_nets_only_when_the_link_is_verified():
    verified = signal_case()
    add_credit(verified, 'a', '2')

    unverified = signal_case()
    add_credit(unverified, 'a', '2', line_patch={'unit_price': '11'})

    assert status(verified, 'line_quantity') == ['no_signal']
    assert status(unverified, 'line_quantity') == ['insufficient_evidence']


# --- settlement-time history ------------------------------------------------

def test_credit_after_payment_does_not_invalidate_payment_time_acceptance():
    data = signal_case()
    add_credit(data, 'a', '2', date='2026-10-06')  # payment is 2026-10-05

    assert status(data, 'line_acceptance') == ['review_candidate']

    # A same-day credit is not "after payment" and makes allocation uncertain.
    data['invoices'][-1]['date'] = '2026-10-05'
    assert status(data, 'line_acceptance') == ['insufficient_evidence']


def test_future_unrelated_orphan_receipt_does_not_rewrite_earlier_acceptance():
    data = line_case()
    data['receipts'].append({'id': 'future', 'order_id': 'o', 'date': '2026-10-20', 'accepted': True})
    data['receipt_lines'].append({'id': 'future-line', 'receipt_id': 'future', 'order_line_id': 'orphan',
                                  'product_id': 'DEMO-PRODUCT', 'unit': 'adet', 'quantity': '99'})

    assert status(data, 'line_acceptance') == ['no_signal']

    # Counterfactual: the same orphan receipt before payment would invalidate allocation.
    data['receipts'][-1]['date'] = '2026-10-04'
    assert status(data, 'line_acceptance') == ['insufficient_evidence']


def test_later_partial_payment_does_not_invalidate_earlier_full_settlement():
    data = line_case()
    data['payments'].append({'id': 'p2', 'invoice_id': 'i', 'date': '2026-10-06', 'amount': '30',
                             'currency': 'TRY', 'kind': 'settlement', 'bank_reference': 'DEMO-BANK-2'})

    # The invoice was already fully settled by the 2026-10-05 payment.
    assert status(data, 'line_acceptance') == ['no_signal']


def test_earlier_partial_of_later_settled_invoice_makes_earlier_acceptance_uncertain():
    data = two_invoice_case()

    assert status(data, 'line_acceptance') == ['insufficient_evidence', 'no_signal']
    assert status(data, 'line_quantity') == ['no_signal']


def test_unrelated_pending_credit_does_not_poison_original_order():
    data = line_case()
    data['orders'].append({**data['orders'][0], 'id': 'o2'})
    data['order_lines'].append({**data['order_lines'][0], 'id': 'ol2', 'order_id': 'o2'})
    header, row = add_credit(data, 'a', '2', invoice_patch={'order_id': 'o2'},
                             line_patch={'order_line_id': 'ol2', 'credit_for_line_id': None})
    assert status(data, 'line_credit') == ['insufficient_evidence']
    assert status(data, 'line_quantity') == status(data, 'line_price') == status(data, 'line_acceptance') == ['no_signal']
    # The same unknown credit on the original order DOES require reconciliation.
    header['order_id'] = 'o'; row['order_line_id'] = 'ol'
    assert status(data, 'line_quantity') == ['insufficient_evidence']


def test_cancelled_credit_does_not_create_correction_uncertainty():
    data = line_case(); add_credit(data, 'a', '2', header_status='cancelled')
    assert not status(data, 'line_credit')
    assert status(data, 'line_quantity') == status(data, 'line_price') == status(data, 'line_acceptance') == ['no_signal']


def test_later_partial_of_another_invoice_does_not_block_earlier_acceptance():
    data = two_invoice_case()
    data['payments'][1]['date'] = '2026-10-05'
    data['payments'] = data['payments'][:2]
    outcomes = results(data, 'line_acceptance')
    first = next(c for c in outcomes if ('invoices', 'i1') in c['evidence_keys'])
    assert first['status'] == 'no_signal'


def test_fully_corrected_original_price_is_not_reasserted_as_current_price_alarm():
    data = signal_case(); add_credit(data, 'full', '12')
    assert status(data, 'line_credit') == status(data, 'line_quantity') == ['no_signal']
    assert status(data, 'line_price') == ['insufficient_evidence']


def test_header_only_credit_is_visible_even_without_line_tables():
    from procurement_legal.engine import analyze
    from tests.test_procurement_legal import case
    data = case(); data['invoices'][0]['status'] = 'credit'; data['payments'] = []
    result = analyze(ReviewRequest.model_validate(data))
    assert next(c for c in result['controls'] if c['id'] == 'line_credit')['status'] == 'insufficient_evidence'
    assert any(f['control'] == 'line_credit' for f in result['findings'])


def test_future_duplicate_bank_reference_does_not_rewrite_earlier_snapshot():
    data = line_case()
    data['payments'].append({**data['payments'][0], 'id': 'later', 'date': '2026-10-06'})
    assert status(data, 'line_acceptance') == ['no_signal']
    # A duplicate already present on the settlement day does make it uncertain.
    data['payments'][-1]['date'] = '2026-10-05'
    assert status(data, 'line_acceptance') == ['insufficient_evidence']
