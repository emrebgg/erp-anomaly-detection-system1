from copy import deepcopy
from decimal import Decimal
import json

import numpy as np
import pytest

from procurement_desktop import invoice_evaluation as ev, invoice_workflow as flow
from tests.test_invoice_workflow import client, prepared, wait_for, FakeClient


def sample_job(support=12):
    ids = [f'{group}-{i}' for group in ('tp','fp','fn','tn') for i in range(support)]
    return {'labels': {i:i.startswith(('tp','fn')) for i in ids}, 'index': dict(zip(ids,range(len(ids)))),
            'records': [{'transaction_id': i} for i in ids], 'predicted': np.array([i.startswith(('tp','fp')) for i in ids]),
            'values': np.array([.8 if i.startswith(('tp','fp')) else .2 for i in ids]),
            'state': {'run_id': '00000000-0000-4000-8000-000000000001', 'summary': {'input_sha256':'1'*64,'model_sha256':'2'*64,'threshold':.5}}}


def test_selection_is_frozen_balanced_unique_and_not_test_accuracy():
    job = sample_job(); first = ev.select(job, 'frozen')
    assert first == ev.select(job,'frozen')
    assert first['selected_counts'] == dict.fromkeys(('tp','fp','fn','tn'),10)
    assert len({e['record_id'] for e in first['entries']}) == 40
    assert first['population_accuracy_estimate'] is False and first['new_independent_test'] is False
    assert first['semantic_accuracy'] is None and first['expert_identity_verified'] is False
    changed = deepcopy(first); changed['entries'][0]['source_label'] ^= True
    with pytest.raises(ValueError): ev.validate_selection(changed, job)
    assert ev.select(sample_job(2),'frozen')['actual_size'] == 8
    assert not ev.select(sample_job(2),'frozen')['sufficient_support']
    job['labels'] = None
    with pytest.raises(ValueError): ev.select(job)


@pytest.mark.parametrize('token,value,precision,percent,ambiguous', [
    ('1.234,56','1234.56',2,False,False), ('1,234.56','1234.56',2,False,False),
    ('0,352085','0.352085',6,False,False), ('% 35,21','35.21',2,True,False),
    ('1.234','1.234',3,False,True), ('3.33e-5','0.0000333',7,False,False),
])
def test_localized_numbers_and_scientific_rounding(token,value,precision,percent,ambiguous):
    choices, got_percent, got_ambiguous = ev.interpretations(token)
    assert (Decimal(value),precision) in choices
    assert (got_percent,got_ambiguous) == (percent,ambiguous)


def test_numeric_audit_distinguishes_unknown_ambiguous_and_masked_ids():
    record = {'transaction_id':'TX999999','buyer_id':'B888888','supplier_id':'S777777','supplier_bank_account':'BANK666666','timestamp':1704067200.0}
    packet = {'record_id':'TX999999','inference':{'record':record,'references':[]}}
    supplied = {'case_facts':{**record,'amount':1234.56},'findings':[{'facts':[{'label':'7 günde tekrar','value':2}], 'score':.352085}]}
    receipt = {'request':{'messages':[{'content':json.dumps(supplied)}]}}
    result = ev.numeric_audit('TX999999 B888888 1.234,56 ve %35,21; 1.234; 99991; 2024-01-01; 7 gün.',packet,receipt)
    assert [m['status'] for m in result['mentions']] == ['value_matched','value_matched','ambiguous','unverified','value_matched']
    assert result['dates'] == [{'token':'2024-01-01','status':'value_matched'}]
    assert not result['field_meaning_or_units_validated'] and not result['written_number_words_checked']
    assert not any(p.endswith('timestamp') or p.endswith('transaction_id') for p,_ in ev.number_sources(supplied))


def evaluation_base(client):
    identity, base = prepared(client)
    job = client.app.state.invoice_pipeline.store.archive(identity)
    job['labels'] = {record['transaction_id']: i == 0 for i,record in enumerate(job['records'])}
    return identity,base+'/evaluation'


def test_masked_sample_separate_review_conflict_reveal_and_raw_bundle(client):
    identity, base = evaluation_base(client)
    assert client.get(base).json()['sample'] is None
    assert client.post(base+'/prepare').status_code == 200
    status = wait_for(lambda:client.get(base),lambda v: v['job']['state'] != 'running')
    assert status['job']['state']=='completed'
    sample = status['sample']; selected = sample['entries'][0]['record_id']
    assert sample['actual_size']==3 and not sample['sufficient_support']
    assert not FakeClient.calls and all('outcome' not in e for e in sample['entries'])
    record = client.get(base+'/record',params={'record_id':selected}).json()
    assert 'source_label' not in record['inference'] and 'source_label' not in record
    assert record['target_labels_hidden'] and record['researcher_review']['role']=='project_researcher'
    assert record['view_sha256']==flow.digest({k:v for k,v in record.items() if k!='view_sha256'})
    body = {'record_id':selected,'expected_basis_sha256':record['basis_sha256'],'expected_review_id':None,
            'reviewer':'Test researcher','notes':'Fixture only','answers':dict.fromkeys(flow.CRITERIA,'not_assessable')}
    saved = client.post(base+'/review',json=body)
    assert saved.status_code==200,saved.text
    review=saved.json()['researcher_review']
    assert review['status']=='researcher_form_complete' and review['expert_identity_verified'] is False
    assert review['semantic_accuracy'] is None and review['legal_accuracy'] is None
    assert client.post(base+'/review',json=body).status_code==409
    original = client.get(f'/api/operator/invoice-dossiers/runs/{identity}/record',params={'record_id':selected}).json()
    assert original['review']['status']=='pending' # Separate legacy human record.
    bundle=client.get(base+'/bundle'); assert bundle.status_code==200
    from zipfile import ZipFile
    from io import BytesIO
    with ZipFile(BytesIO(bundle.content)) as archive:
        data=json.loads(archive.read('diagnostic-view.json'))
        assert data['target_labels_revealed'] is False
        assert all('source_label' not in r for r in data['records'])
        assert b'project_researcher' in archive.read('researcher-rubric.csv')
    assert client.post(base+'/reveal').status_code==200
    opened=client.get(base+'/record',params={'record_id':selected}).json()
    assert opened['target_labels_hidden'] is False and 'outcome' in opened


def test_audit_missing_text_not_passed_staleness_and_real_receipt_checks(client):
    identity, base = evaluation_base(client)
    assert client.post(base+'/audit').status_code==200
    status=wait_for(lambda:client.get(base),lambda v:v['job']['state']!='running')
    assert status['job']['state']=='completed'
    assert status['audit']['actual_model_texts_checked']==0
    assert status['audit']['without_accepted_model_text']==3
    assert not status['audit_stale'] and not FakeClient.calls
    export=client.get(base+'/audit-export').json()['snapshot']
    assert all(any(c['id']=='model_text' and c['status']=='not_requested' for c in r['checks']) for r in export['records'])
    assert client.post(base+'/prepare').status_code==200
    wait_for(lambda:client.get(base),lambda v:v['job']['state']!='running')
    assert client.post(base+'/drafts').status_code==200
    wait_for(lambda:client.get(f'/api/operator/invoice-dossiers/runs/{identity}'),lambda v:v['jobs'][0]['status'] not in ('running','cancelling'))
    assert client.get(base).json()['audit_stale'] is True
    assert client.post(base+'/audit').status_code==200
    status=wait_for(lambda:client.get(base),lambda v:v['job']['state']!='running')
    assert status['job']['state']=='completed' and not status['audit_stale']
    assert status['audit']['actual_model_texts_checked']==3 and status['audit']['without_accepted_model_text']==0
    assert status['audit']['unavailable_dossiers']==0
    receipt=client.get(base+'/receipt',params={'record_id':status['sample']['entries'][0]['record_id']})
    assert receipt.status_code==200 and receipt.json()['responses']
    assert 'source_label' not in receipt.json()['request']['messages'][-1]['content']


def test_authenticated_artifact_tampering_fails_closed(client):
    identity,base=evaluation_base(client)
    client.post(base+'/prepare');wait_for(lambda:client.get(base),lambda v:v['job']['state']!='running')
    store=client.app.state.invoice_pipeline.store
    with store.connection() as db: db.execute("UPDATE evaluation_artifacts SET payload=replace(payload,'20261112','20261113') WHERE kind='sample'")
    assert client.get(base).status_code==503


def test_unlabeled_run_cannot_invent_outcome_groups(client):
    _,base=prepared(client)
    response=client.post(base+'/evaluation/prepare')
    assert response.status_code==422
    assert client.get(base+'/evaluation').json()['sample'] is None
    assert not FakeClient.calls


def test_researcher_review_stales_after_new_receipt_and_blocks_old_save(client):
    identity,base=evaluation_base(client)
    client.post(base+'/prepare');status=wait_for(lambda:client.get(base),lambda v:v['job']['state']!='running')
    selected=status['sample']['entries'][0]['record_id']
    record=client.get(base+'/record',params={'record_id':selected}).json()
    body={'record_id':selected,'expected_basis_sha256':record['basis_sha256'],'expected_review_id':None,
          'reviewer':'Research fixture','notes':'No expert','answers':dict.fromkeys(flow.CRITERIA,'not_assessable')}
    saved=client.post(base+'/review',json=body).json()['researcher_review']
    client.post(base+'/drafts')
    wait_for(lambda:client.get(f'/api/operator/invoice-dossiers/runs/{identity}'),lambda v:v['jobs'][0]['status'] not in ('running','cancelling'))
    current=client.get(base+'/record',params={'record_id':selected}).json()['researcher_review']
    assert current['status']=='stale' and current['previous_review']['id']==saved['id']
    assert all(v=='pending' for v in current['answers'].values())
    assert client.post(base+'/review',json=body).status_code==409
