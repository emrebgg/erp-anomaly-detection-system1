"""Unresolved ERP reversals cannot establish a completed settlement."""
from copy import deepcopy

import pytest

from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_rag.rationales_v2 import packet


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


def case():
    value = deepcopy(next(e['payload'] for e in examples()['items'] if e['id'] == 'consistent'))
    value['receipts'] = []
    return value


@pytest.mark.parametrize('reference', ['BANK-DEMO-1', 'REVERSAL-OWN-REF', None])
@pytest.mark.parametrize('amount', ['12000.00', '1.00'])
def test_unreconciled_invoice_reversal_blocks_acceptance_promotion(corpus, reference, amount):
    value = case()
    value['payments'].append({**value['payments'][0], 'id': 'REV', 'status': 'reversed',
                              'bank_reference': reference, 'amount': amount})
    result = analyze(ReviewRequest.model_validate(value), corpus=corpus)
    findings = [f for f in result['findings'] if f['control'] == 'acceptance_before_payment']
    assert len(findings) == 1
    finding = findings[0]
    assert finding['status'] == 'insufficient_evidence'
    assert finding['legal_verdict'] == 'not_determined'
    reverse = next(e for e in result['evidence'] if e['table'] == 'payments' and e['record']['id'] == 'REV')
    linked = {e for fact in result['facts'] if fact['id'] in finding['fact_ids'] for e in fact['evidence_ids']}
    assert reverse['id'] in linked
    context = packet(result, finding['id'], corpus)
    assert any(e['record']['id'] == 'REV' for e in context['records'])
    assert context['finding_status'] == 'insufficient_evidence'


def test_other_invoice_reversal_does_not_hide_missing_acceptance(corpus):
    value = case()
    value['invoices'].append({**value['invoices'][0], 'id': 'OTHER', 'invoice_no': 'OTHER', 'order_id': None})
    value['payments'].append({**value['payments'][0], 'id': 'REV', 'invoice_id': 'OTHER', 'status': 'reversed'})
    result = analyze(ReviewRequest.model_validate(value), corpus=corpus)
    finding = next(f for f in result['findings'] if f['control'] == 'acceptance_before_payment')
    assert finding['status'] == 'review_candidate'
