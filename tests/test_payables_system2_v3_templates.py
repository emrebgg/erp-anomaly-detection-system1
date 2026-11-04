import json
from payables_system2_v2.protocol import validate
from payables_system2_v3.templates import observations,fallback_verdict,fact_statement
from tests.test_payables_system2_v2_protocol import base


def test_template_preserves_exact_money_and_does_not_assert_partial_payment_is_error():
    fact={'id':'F001','kind':'invoice_allocation_balance','value':{'invoice_total':'1450.07',
        'allocated_total':'870.04','residual':'580.03','currency':'EUR','invoice_status':'open',
        'all_allocations_returned':True,'same_currency':True},'evidence_aliases':['R001','R002']}
    statement=fact_statement(fact)
    assert all(value in statement for value in ['1450.07','870.04','580.03','open'])
    assert 'tek başına yanlış işlem anlamına gelmez' in statement
    result=observations({'computed_facts':[fact]})[0]
    assert result['evidence_aliases']==['R001','R002'] and result['fact_ids']==['F001']


def test_fallback_is_explicitly_abstention_and_validates_complete_source_refs():
    p=base();v=fallback_verdict(p)
    assert v['classification']=='insufficient_evidence'
    assert validate(json.dumps(v),p)==v
    assert all(c['evidence_aliases'] for c in v['claims'])


def test_missing_facts_use_primary_source_without_inventing_fact_ids():
    p=base();p['computed_facts']=[]
    v=fallback_verdict(p)
    assert v['claims'][0]['fact_ids']==[] and v['claims'][0]['evidence_aliases']==['R001']
    assert validate(json.dumps(v),p)


def test_historical_account_conflict_is_not_declared_unauthorized_or_causal():
    statement=fact_statement({'id':'F001','kind':'payment_account_at_date','value':{
        'payment_date':'2026-01-02','matches_observed_effective_account':False,'account_history_events':1},
        'evidence_aliases':['R001']})
    assert '2026-01-02' in statement and 'hayır' in statement
    assert 'kanıtı değildir' in statement
