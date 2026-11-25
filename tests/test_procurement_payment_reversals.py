"""Invoice-level reversal ambiguity survives every bank-reference form."""
import pytest
from pydantic import ValidationError

from procurement_legal.corpus import Corpus
from procurement_payment.core import compute
from procurement_payment.examples import example
from procurement_payment.schemas import PaymentRequest


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


@pytest.mark.parametrize('reference', ['ORTAK-REF-01', 'REVERSAL-OWN-REF', None])
@pytest.mark.parametrize('amount', ['600.00', '1.00'])
def test_erp_reversal_is_not_ignored_or_implicitly_netted(corpus, reference, amount):
    data = example('balanced')
    data['payments'].append({**data['payments'][0], 'id': 'REV', 'status': 'reversed',
                             'bank_reference': reference, 'amount': amount})
    value = compute(data, 'a' * 64, corpus)
    for control in ('allocation_amount', 'allocation_parties', 'invoice_payment_total', 'shared_reference'):
        checks = [c for c in value['checks'] if c['control'] == control]
        assert checks and all(c['status'] == 'insufficient_evidence' for c in checks)
    affected = [e for e in value['entries'] if e['control'] in ('allocation_amount', 'invoice_payment_total')
                and any('ters kayıt' in question['text'] for question in e['questions'])]
    assert affected and all('P:REV' in e['evidence_ids'] for e in affected)
    assert all(e['legal_verdict'] == 'not_determined' for e in value['entries'])


def test_unrelated_invoice_and_bank_remain_separately_reconciled(corpus):
    data = example('balanced')
    data['bank_transactions'][0]['amount'] = '600.00'
    second = {**data['bank_transactions'][0], 'id': 'BANK-2', 'amount': '400.00',
              'transaction_key': 'SECOND-KEY', 'bank_reference': 'SECOND-REF'}
    data['bank_transactions'].append(second)
    data['payments'][1]['bank_reference'] = 'SECOND-REF'
    data['allocations'][1]['bank_transaction_id'] = 'BANK-2'
    data['payments'].append({**data['payments'][0], 'id': 'REV', 'status': 'reversed', 'bank_reference': None})
    value = compute(data, 'a' * 64, corpus)
    for control in ('allocation_amount', 'allocation_parties', 'invoice_payment_total'):
        assert sorted(c['status'] for c in value['checks'] if c['control'] == control) == ['insufficient_evidence', 'no_signal']


def test_orphan_reversal_stays_visible_without_inventing_an_original(corpus):
    data = example('balanced')
    data['payments'].append({**data['payments'][0], 'id': 'REV', 'invoice_id': 'MISSING',
                             'status': 'reversed', 'bank_reference': None})
    value = compute(data, 'a' * 64, corpus)
    entry = next(e for e in value['entries'] if e['control'] == 'payment_link')
    assert entry['status'] == 'insufficient_evidence'
    assert entry['evidence_ids'] == ['P:REV']
    assert all(c['status'] == 'no_signal' for c in value['checks'] if c['control'] == 'invoice_payment_total')


def test_credit_cannot_be_the_original_debit_of_another_credit():
    data = example('balanced')
    bank = data['bank_transactions'][0]
    data['bank_transactions'].extend([
        {**bank, 'id': 'REFUND-1', 'transaction_key': 'REFUND-KEY-1', 'direction': 'credit', 'reversal_of_id': 'REFUND-2'},
        {**bank, 'id': 'REFUND-2', 'transaction_key': 'REFUND-KEY-2', 'direction': 'credit'},
    ])
    with pytest.raises(ValidationError, match='asıl borç hareketine'):
        PaymentRequest.model_validate(data)


def test_unknown_original_direction_remains_an_evidence_gap(corpus):
    data = example('balanced')
    data['bank_transactions'][0]['direction'] = 'unknown'
    data['bank_transactions'].append({**data['bank_transactions'][0], 'id': 'REFUND',
                                      'direction': 'credit', 'reversal_of_id': 'BANKA-01'})
    value = compute(data, 'a' * 64, corpus)
    assert next(c for c in value['checks'] if c['control'] == 'allocation_amount')['status'] == 'insufficient_evidence'
