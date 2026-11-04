from copy import deepcopy
import gzip
import json
import pytest
from fastapi.testclient import TestClient
from procurement_tender.schemas import TenderRequest
from procurement_tender.sources import verify
from procurement_tender.examples import example
from procurement_tender.core import assemble, validate_review
from procurement_tender.runtime import review
from procurement_reasoning.core import default_selection
from procurement_desktop.app import create_app
from payables_system2.protocol import digest


@pytest.fixture(scope='module')
def source(): return verify()


@pytest.mark.parametrize('procedure,day,status',[
    ('open',12,'no_signal'),('open',11,'insufficient_evidence'),('open',10,'review_candidate'),
    ('negotiated_21b',7,'no_signal'),('negotiated_21b',6,'insufficient_evidence'),('negotiated_21b',5,'review_candidate'),
    ('negotiated_21c',5,'review_candidate'),('restricted',10,'review_candidate'),('negotiated_other',10,'review_candidate')])
def test_manual_calendar_boundary_cases(source,procedure,day,status):
    data=example(); t=data['tenders'][0]; t['procedure']=procedure
    for n in t['notices']: n['notice_date']='2026-10-01'
    t['contract_date']=f'2026-10-{day:02}'
    result=assemble(data,'a'*64,source)
    assert next(c for c in result['checks'] if c['control']=='standstill')['status']==status
    assert result['legal_validation'] is False and result['confirmed_violation_count'] is None


@pytest.mark.parametrize('change',[
    {'notifications_complete':False},{'participant_count':3},{'special_regime':'unknown'},
    {'contract_reference':''},{'procedure':'unknown'}])
def test_missing_basis_never_promoted_to_legal_concern(source,change):
    data=example(); data['tenders'][0].update(change)
    result=assemble(data,'a'*64,source)
    assert not any(e['state']=='conditional_concern' for e in result['entries'])


def test_scope_exclusions_and_source_date_boundaries(source):
    for change in [{'country':'foreign'},{'institution_type':'private_hospital','budget_scope':'exempt'},{'procurement_scope':'exempt'}]:
        data=example(); data['context'].update(change)
        assert all(c['status']=='excluded' for c in assemble(data,'a'*64,source)['checks'])
    for procedure in ('direct_22d','direct_22f'):
        data=example(); data['tenders'][0]['procedure']=procedure
        assert all(c['status']=='excluded' for c in assemble(data,'a'*64,source)['checks'])
    data=example(); data['context']['audit_date']='2027-01-01'
    for t in data['tenders']:
        t['approval_date']='2026-11-02';t['contract_date']='2026-11-03'
        for n in t['notices']:n['notice_date']='2026-11-02'
    result=assemble(data,'a'*64,source)
    assert all(e['state']=='insufficient_basis' for e in result['entries'])


def test_ordering_permutation_and_latest_recipient_matters(source):
    data=example(); one=assemble(data,'a'*64,source)
    data['tenders'][0]['notices'].reverse()
    two=assemble(data,'a'*64,source)
    assert one['entries']==two['entries'] and one['checks']==two['checks']
    data['tenders'][0]['approval_date']='2026-10-04'
    value=assemble(data,'a'*64,source)
    assert next(c for c in value['checks'] if c['control']=='notification_order')['status']=='review_candidate'
    assert next(c for c in value['checks'] if c['control']=='standstill')['status']=='insufficient_evidence'


def test_later_audit_does_not_rewrite_historical_transaction(source):
    data=example(); data['context']['audit_date']='2027-01-01'
    assert any(e['state']=='conditional_concern' for e in assemble(data,'a'*64,source)['entries'])


def test_schema_duplicates_dates_bools_and_record_caps():
    for alter in ['duplicate','bool','timestamp','future']:
        data=example();t=data['tenders'][0]
        if alter=='duplicate': t['notices'][1]=deepcopy(t['notices'][0])
        elif alter=='bool': t['participant_count']=True
        elif alter=='timestamp':t['contract_date']='2026-10-04T00:00:00'
        else:t['contract_date']='2027-01-01'
        with pytest.raises(ValueError):TenderRequest.model_validate(data)


def test_model_selection_guard_and_no_call_if_no_eligible_basis(source):
    calls=[]
    class Fake:
        def __init__(self,settings):pass
        def verify_free(self):return {'model_digest':'a'*64}
        def close(self):pass
        def request(self,*args,**kwargs):
            calls.append(True);p=json.loads(kwargs['json']['messages'][1]['content']);return {'done':True,'message':{'content':json.dumps(default_selection(p))}}
    data=example();data['provider']='ollama';request=TenderRequest.model_validate(data)
    value=review(request,'a'*64,source,Fake)
    assert value['mode']=='llm_selection' and len(calls)==1
    validate_review(value,'a'*64)
    data['context']['country']='foreign'
    blocked=review(TenderRequest.model_validate(data),'a'*64,source,Fake)
    assert blocked['mode']=='no_eligible_basis' and len(calls)==1


def test_rehashed_forged_reason_or_different_base_rejected(source):
    value=assemble(example(),'a'*64,source)
    value['entries'][0]['arguments'][0]['conditional_application']='Kesin ihlal.'
    value['review_sha256']=digest({k:v for k,v in value.items() if k!='review_sha256'})
    with pytest.raises(ValueError):validate_review(value,'a'*64)
    with pytest.raises(ValueError):validate_review(assemble(example(),'a'*64,source),'b'*64)
    correct=assemble(example(),'a'*64,source)
    context=deepcopy(correct['input']['context']);context['country']='foreign'
    with pytest.raises(ValueError):validate_review(correct,'a'*64,context)


def test_api_explicit_save_distinct_identity_backup_and_rerun(tmp_path):
    c=TestClient(create_app(folder=tmp_path/'records'))
    value=c.post('/api/operator/tenders/review',json=example()).json()
    assert c.get('/api/operator/cases').json()['total']==0
    save={'session_id':value['review_session_id'],'expected_analysis_sha256':value['analysis_sha256'],'title':'İhale testi'}
    assert c.post('/api/operator/cases',json=save).status_code==409
    save['expected_tender_sha256']=value['tender_review']['review_sha256']
    r=c.post('/api/operator/cases',json=save);assert r.status_code==200,r.text
    identity=r.json()['case']['id']
    html=c.get(f'/api/operator/cases/{identity}/report');assert html.status_code==200 and '41/3' in html.text
    assert 'takvim günü' in html.text and 'İnceleme bulgusu oluşmadı' not in html.text
    assert c.get(f'/api/operator/cases/{identity}/input').json()['tender_input']['format']=='procurement_tender_v1'
    backup=c.get('/api/operator/backup').content
    other=TestClient(create_app(folder=tmp_path/'restored'))
    p=other.post('/api/operator/backup/preview',files={'file':('backup.gz',backup,'application/gzip')});assert p.status_code==200,p.text
    assert other.post('/api/operator/backup/restore',json={'preview_id':p.json()['preview_id']}).json()['added']==1
    assert other.get(f'/api/operator/cases/{identity}').json()['snapshot']['result']['tender_review']['review_sha256']==save['expected_tender_sha256']
    bad=json.loads(gzip.decompress(backup));snap=json.loads(bad['cases'][0]['case']['snapshot']);snap['result']['tender_review']['legal_validation']=True
    bad['cases'][0]['case']['snapshot']=json.dumps(snap);bad['cases'][0]['case']['snapshot_sha256']=digest(snap)
    assert other.post('/api/operator/backup/preview',files={'file':('bad.gz',gzip.compress(json.dumps(bad).encode()),'application/gzip')}).status_code==422


def test_import_rejects_duplicate_keys_and_unknown_fields(tmp_path):
    c=TestClient(create_app(folder=tmp_path))
    assert c.post('/api/operator/tenders/import-preview',files={'file':('x.json',b'{"format":1,"format":2}','application/json')}).status_code==422
    data=example();data['patient_records']=[]
    assert c.post('/api/operator/tenders/review',json=data).status_code==422
