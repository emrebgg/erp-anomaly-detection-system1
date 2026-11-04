"""A resolved reference subgroup must not claim excluded movements reconciled."""
from copy import deepcopy
import pytest
from procurement_payment.examples import example
from procurement_payment.core import compute


def mixed_bank_case(patch=None):
    body=example('balanced')
    first=body['bank_transactions'][0];first['amount']='600.00'
    second={**deepcopy(first),'id':'BANKA-02','transaction_key':'GERCEK-HAREKET-02',
            'amount':'400.00','status':'pending',**(patch or {})}
    body['bank_transactions'].append(second)
    body['allocations'][1]['bank_transaction_id']=second['id']
    return body


def shared(value):
    return next(c for c in value['checks'] if c['control']=='shared_reference')


def test_mixed_scope_reference_only_claims_the_evaluated_bank_movements_reconciled():
    value=compute(mixed_bank_case(),'0'*64)
    check=shared(value)
    assert check['status']=='no_signal'  # Reference reuse alone is never duplicate-cash evidence.
    assert '1 banka hareketi' in check['observation']
    assert '1 hareket' in check['observation'] and 'kontrolün dışında' in check['observation']
    assert 'Kontrol dışındaki hareketlerin mutabakatı doğrulanmadı' in check['observation']
    assert any(c['control']=='invoice_payment_total' and c['status']=='insufficient_evidence' for c in value['checks'])


@pytest.mark.parametrize('patch', [{'status':'pending'}, {'status':'reversed'},
    {'status':'posted','direction':'credit'}, {'status':'posted','purpose':'other'},
    {'status':'posted','transaction_type':'batch'}])
def test_each_excluded_bank_kind_is_outside_the_reconciliation_claim(patch):
    check=shared(compute(mixed_bank_case(patch),'0'*64))
    assert check['status']=='no_signal'
    assert 'Yalnız kapsam içindeki 1 banka hareketi' in check['observation']
    assert '1 hareket bu kontrolün dışında' in check['observation']


@pytest.mark.parametrize('account',['HESAP-01','OTHER-ACCOUNT'])
def test_all_in_scope_movements_keep_the_original_resolved_observation(account):
    body=mixed_bank_case({'status':'posted','account_id':account})
    check=shared(compute(body,'0'*64))
    assert check['status']=='no_signal'
    assert check['observation']=='Ortak referansın banka hareketleri ve belgeli fatura dağıtımları mutabık; referans tekrarı tek başına alarm üretilmedi.'


def test_an_unlinked_pending_version_cannot_change_the_reference_group():
    body=example('balanced');expected=shared(compute(body,'0'*64))
    body['bank_transactions'].append({**body['bank_transactions'][0],'id':'unlinked','status':'pending'})
    assert shared(compute(body,'0'*64))==expected


def test_all_excluded_and_unknown_reconciliation_never_claim_success():
    body=mixed_bank_case();body['bank_transactions'][0]['status']='pending'
    check=shared(compute(body,'0'*64));assert check['status']=='excluded'
    assert 'mutabık' not in check['observation']
    body=mixed_bank_case();body['bank_transactions'][0]['source_reference']=''
    check=shared(compute(body,'0'*64));assert check['status']=='insufficient_evidence'
    assert 'mutabık' not in check['observation'] and check['missing_information']


def test_another_buyers_same_reference_does_not_change_the_group():
    body=mixed_bank_case();expected=shared(compute(body,'0'*64))
    body['invoices'].append({**body['invoices'][0],'id':'outside-invoice','buyer_id':'other-buyer'})
    body['payments'].append({**body['payments'][0],'id':'outside-payment','invoice_id':'outside-invoice'})
    body['bank_transactions'].append({**body['bank_transactions'][0],'id':'outside-bank','buyer_id':'other-buyer','transaction_key':'outside-key'})
    body['allocations'].append({'id':'outside-allocation','payment_id':'outside-payment','bank_transaction_id':'outside-bank','reference':'Synthetic external allocation'})
    actual=next(c for c in compute(body,'0'*64)['checks'] if c['id']==expected['id'])
    assert actual==expected


def test_counts_follow_distinct_linked_bank_movements_not_payment_rows():
    body=mixed_bank_case()
    body['invoices'].append({**body['invoices'][0],'id':'third-invoice'})
    body['payments'].append({**body['payments'][0],'id':'third-payment','invoice_id':'third-invoice'})
    body['bank_transactions'].append({**body['bank_transactions'][0],'id':'third-bank','transaction_key':'third-key'})
    body['allocations'].append({'id':'third-allocation','payment_id':'third-payment','bank_transaction_id':'third-bank','reference':'Synthetic third allocation'})
    check=shared(compute(body,'0'*64))
    assert '2 banka hareketi' in check['observation'] and '1 hareket bu kontrolün dışında' in check['observation']
    for key in ('bank_transactions','payments','allocations','invoices'):body[key].reverse()
    assert shared(compute(body,'0'*64))==check


def test_no_new_model_law_role_or_duplicate_cash_accusation_is_created():
    value=compute(mixed_bank_case(),'0'*64)
    assert value['llm_role']=='follow_up_selection_only' and value['source_promotion_allowed'] is False
    assert value['confirmed_violation_count'] is None and value['legal_validation'] is False
    assert not any(e['control']=='shared_reference' for e in value['entries'])
