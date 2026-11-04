from pathlib import Path
import json

import pandas as pd
import pytest

from payables_model.evidence import assert_no_answers
from payables_system2_v2.retrieval import Retriever,TABLES,mask_identifiers
from payables_system2_v2.fusion import combine


def test_syn_history_is_prior_only_and_comparisons_are_exact(tmp_path):
    frame=pd.DataFrame({'transaction_id':['prior','primary','same_time','future'],
        'buyer_id':['B']*4,'supplier_id':['S']*4,'timestamp':[100000.,200000.,200000.,300000.],
        'amount':[100.,101.,101.,101.],'payment_terms_days':[30]*4,
        'supplier_bank_account':['OLD','NEW','NEW','NEW'],'fraud_injected':[0,1,1,1]})
    frame.to_parquet(tmp_path/'operational.parquet')
    bundle=Retriever().syn(tmp_path,'primary');p=bundle['payload']
    assert_no_answers(p)
    assert [r['record_id'] for r in bundle['canonical_records']]==['primary','prior']
    fact=next(f for f in p['computed_facts'] if f['kind']=='transaction_comparison')
    assert fact['value']['relative_amount_difference_pct']==pytest.approx(100/101,abs=1e-6)
    assert fact['value']['elapsed_days']>0
    assert 'near_amount_recent_transaction' in bundle['candidate_signals']
    assert 'historical_account_deviation' in bundle['candidate_signals']
    assert 'fraud_injected' not in json.dumps(p)
    assert 'OLD' not in json.dumps(p['records'])


def write_tables(folder,values):
    full=folder/'full';full.mkdir()
    for table,fields in TABLES.items():
        rows=[{name:str(row.get(name,'')) for name in fields} for row in values.get(table,[])]
        pd.DataFrame(rows,columns=fields).to_csv(full/(table+'.csv'),index=False)


def test_financial_retrieval_closes_allocations_and_preserves_decimal_sums(tmp_path):
    values={'invoices':[{'invoice_id':'I1','vendor_id':'V1','invoice_number':'N1','invoice_total':'0.30',
                        'currency':'EUR','invoice_date':'2026-01-01','status':'paid'}],
      'payments':[{'payment_id':'P1','vendor_id':'V1','payment_amount':'0.10','payment_currency':'EUR','payment_date':'2026-01-02','bank_account_id':'A1','reference_number':'REF1'},
                  {'payment_id':'P2','vendor_id':'V1','payment_amount':'0.20','payment_currency':'EUR','payment_date':'2026-01-03','bank_account_id':'A1','reference_number':'REF2'}],
      'payment_allocations':[{'payment_id':'P1','invoice_id':'I1','allocated_amount':'0.10'},
                             {'payment_id':'P2','invoice_id':'I1','allocated_amount':'0.20'}],
      'bank_transactions':[{'bank_transaction_id':'B1','payment_reference':'REF1','amount':'0.10','currency':'EUR','direction':'debit','counterparty_token':'A1'}],
      'vendors':[{'vendor_id':'V1','bank_account_token':'A1'}]}
    write_tables(tmp_path,values)
    bundle=Retriever().financial(tmp_path,{'primary_entity_type':'invoice','primary_entity_id':'I1'})
    p=bundle['payload'];assert_no_answers(p)
    fact=next(f for f in p['computed_facts'] if f['kind']=='invoice_allocation_balance')
    assert fact['value']['allocated_total']=='0.30' and fact['value']['residual']=='0.00'
    assert fact['value']['all_allocations_returned']
    assert bundle['safe_downgrade_families']==['payment_balance']
    assert len([r for r in bundle['canonical_records'] if r['table']=='payments'])==2


def test_masking_preserves_identifier_equalities_without_semantic_hints():
    a=mask_identifiers({'bank_account_id':'SUPERSEDED_BAD_ACCOUNT','amount':'12.50'})
    b=mask_identifiers({'old_value':'SUPERSEDED_BAD_ACCOUNT'})
    assert a['bank_account_id']==b['old_value']
    assert 'SUPERSEDED' not in a['bank_account_id'] and a['amount']=='12.50'


def test_llm_normal_cannot_silence_ml_alarm_without_verified_counterevidence():
    row={'baseline_class':'invoice_repeat','baseline_alarm':True,'available':True,'score':.9,'threshold':.8}
    bundle={'payload':{'computed_facts':[]},'safe_downgrade_families':[],'candidate_signals':[]}
    response={'status':'ok','verdict':{'classification':'normal','claims':[],'counterevidence':[]}}
    assert combine(row,response,bundle)['classification']=='invoice_repeat'
    assert combine(row,{'status':'error'},bundle)['classification']=='invoice_repeat'


def test_verified_balanced_invoice_can_be_counterevidence_but_abstention_cannot():
    row={'baseline_class':'payment_balance','baseline_alarm':True,'available':True,'score':.9,'threshold':.8}
    f={'id':'F001','kind':'invoice_allocation_balance','value':{'all_allocations_returned':True,'same_currency':True,'residual':'0.00'}}
    bundle={'payload':{'computed_facts':[f]},'safe_downgrade_families':['payment_balance'],'candidate_signals':[]}
    response={'status':'ok','verdict':{'classification':'normal','claims':[],'counterevidence':[{'fact_ids':['F001']}]}}
    assert combine(row,response,bundle)['classification']=='normal'
    assert combine(row,response,bundle,rescue_only=True)['classification']=='payment_balance'
    response['verdict']['classification']='insufficient_evidence'
    assert combine(row,response,bundle)['classification']=='payment_balance'
