from copy import deepcopy
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from payables_system2.protocol import canonical
from procurement_desktop import batching
from procurement_desktop.app import create_app
from procurement_desktop.reasoning import reason
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_reasoning import core


def large_input(count=25):
    data = deepcopy(next(e['payload'] for e in examples()['items'] if e['id']=='approval_sequence'))
    original = data['orders'][0]
    for table in ('orders','invoices','payments','receipts'): data[table]=[]
    for i in range(count): data['orders'].append({**deepcopy(original),'id':f'O-{i+1}','need_id':f'N-{i+1}'})
    data['provider']='ollama'
    return data


@pytest.fixture(scope='module')
def result(): return analyze(ReviewRequest.model_validate(large_input()),corpus=Corpus())


def fake(fail_at=None):
    class Client:
        calls=[]; closed=0
        def __init__(self,settings): self.settings=settings
        def verify_free(self):return {'model_digest':'a'*64}
        def close(self): type(self).closed+=1
        def request(self,*args,**kwargs):
            packed=json.loads(kwargs['json']['messages'][1]['content']);self.calls.append(packed)
            if len(self.calls)==fail_at: return {'done':True,'message':{'content':'{}'}}
            if packed.get('law_selection_allowed') is False:
                answer={'priorities':[{'case':e['case'],'questions':[1]} for e in packed['cases']]}
            else:
                rows={str(e['case']):{'arguments':[a['n'] for a in e['arguments']],'questions':[1],'counterpoints':[1]} for e in packed['cases']}
                answer={'selections':rows}
            return {'done':True,'message':{'content':json.dumps(answer)},'prompt_eval_count':40,'eval_count':20}
    return Client


def test_large_review_covers_all_eligible_findings_in_size_bounded_calls(result):
    client=fake(); value=reason(result,'ollama',client)
    meta=value['generation']
    assert value['mode']=='llm_selection' and value['attempts']==len(client.calls)>1
    assert meta['model_findings']==meta['eligible_findings']==25 and meta['template_findings']==0
    assert client.closed==len(client.calls)
    assert all(len(canonical(p).encode())<=batching.MAX_BYTES and len(p['cases'])<=batching.MAX_ENTRIES for p in client.calls)
    assert [fid for b in meta['batches'] for fid in b['finding_ids']]==[e['finding_id'] for e in core.packet(core.floor(result))['entries']]
    assert all(e['selection_origin']=='llm' for e in value['entries'] if e['selection'] is not None)
    batching.validate_dossier(value,result)


def test_advertised_two_hundred_record_boundary_is_not_a_whole_file_fallback():
    data=large_input(200);result=analyze(ReviewRequest.model_validate(data),corpus=Corpus())
    client=fake();value=reason(result,'ollama',client)
    assert value['generation']['model_findings']==value['generation']['eligible_findings']==200
    assert value['generation']['template_findings']==0 and value['mode']=='llm_selection'
    assert 1<len(client.calls)<=batching.MAX_POSTS
    batching.validate_dossier(value,result)


def test_bad_middle_batch_preserves_other_selections_and_all_facts(result):
    client=fake(fail_at=2);value=reason(result,'ollama',client)
    assert value['mode']=='llm_partial' and len(client.calls)>=3
    assert value['generation']['model_findings']>0 and value['generation']['template_findings']>0
    assert value['generation']['batches'][1]['status']=='fallback'
    batching.validate_dossier(value,result)
    for old,new in zip(core.floor(result),value['entries'],strict=True):
        assert old['facts']==new['facts'] and old['arguments']==new['arguments'] and old['questions']==new['questions']


@pytest.mark.parametrize('mutation',['fact','selection','origin','count','batch_id','omitted_batch','foreign_id','posts','policy','failed_selection'])
def test_rehashed_batch_result_does_not_legitimize_tampering(result,mutation):
    value=reason(result,'ollama',fake(fail_at=2));meta=value['generation']
    if mutation=='fact':value['entries'][0]['facts'][0]['value']='forged'
    elif mutation=='selection':value['entries'][0]['selection']['fact_ids']=[]
    elif mutation=='origin':value['entries'][0]['selection_origin']='template'
    elif mutation=='count':meta['model_findings']+=1
    elif mutation=='batch_id':meta['batches'][0]['batch_id']=True
    elif mutation=='omitted_batch':meta['batches'].pop()
    elif mutation=='foreign_id':meta['batches'][0]['finding_ids'][0]='A9999'
    elif mutation=='posts':meta['batches'][0]['attempts']=2
    elif mutation=='policy':meta['policy_sha256']='0'*64
    else:
        failed=set(meta['batches'][1]['finding_ids'])
        row=next(e for e in value['entries'] if e['finding_id'] in failed)
        row['selection']['stance']='conditional_concern'
    with pytest.raises(ValueError):batching.validate_dossier(value,result)


def test_model_unavailable_stops_further_requests_with_explicit_fallback(result):
    class Offline:
        created=0
        def __init__(self,*args):type(self).created+=1
        def verify_free(self):raise ValueError('model_unavailable')
        def close(self):pass
    value=reason(result,'ollama',Offline)
    assert Offline.created==1 and value['attempts']==0 and value['mode']=='fallback'
    assert all(b['failure_code']=='provider_unavailable' for b in value['generation']['batches'][1:])
    batching.validate_dossier(value,result)


def test_model_digest_change_cannot_mix_accepted_generations(result):
    client=fake();n=[0]
    def identity(self):
        n[0]+=1;return {'model_digest':('a' if n[0]==1 else 'b')*64}
    client.verify_free=identity
    value=reason(result,'ollama',client)
    assert value['mode']=='llm_partial' and len(client.calls)==2
    assert value['generation']['batches'][1]['failure_code']=='model_changed'
    assert all(b['status']=='skipped' for b in value['generation']['batches'][2:])
    batching.validate_dossier(value,result)


def test_partial_batch_can_be_saved_printed_backed_up_and_restored(tmp_path,monkeypatch):
    client_type=fake(fail_at=2)
    monkeypatch.setattr('procurement_desktop.app.local_model_client',client_type)
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        # This known synthetic fixture must satisfy the explicit-state API contract.
        body=ReviewRequest.model_validate(large_input()).model_dump(mode='json',exclude_none=True)
        response=client.post('/api/procurement-legal/review',json=body);assert response.status_code==200,response.text
        result=response.json();assert result['legal_reasoning']['mode']=='llm_partial'
        saved=client.post('/api/operator/cases',json={'session_id':result['review_session_id'],'expected_analysis_sha256':result['analysis_sha256'],'title':'Batch partial'})
        assert saved.status_code==200,saved.text
        identity=saved.json()['case']['id']
        report=client.get('/api/operator/cases/'+identity+'/report');assert report.status_code==200,report.text
        backup=client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'restored')) as target:
        preview=target.post('/api/operator/backup/preview',files={'file':('batch.gz',backup,'application/gzip')})
        assert preview.status_code==200,preview.text
        assert target.post('/api/operator/backup/restore',json={'preview_id':preview.json()['preview_id']}).json()['added']==1
        restored=target.get('/api/operator/cases/'+identity).json()
        assert restored['snapshot']['result']['legal_reasoning']==result['legal_reasoning']


def test_request_bound_is_explicit_and_preserves_unprocessed_findings(result,monkeypatch):
    monkeypatch.setattr(batching,'MAX_POSTS',1)
    client=fake();value=reason(result,'ollama',client)
    assert len(client.calls)==value['attempts']==1 and value['mode']=='llm_partial'
    assert all(b['failure_code']=='request_limit' for b in value['generation']['batches'][1:])
    assert len(value['entries'])==len(core.floor(result))
    batching.validate_dossier(value,result)


def test_expired_review_budget_does_not_start_another_request(result):
    from procurement_desktop.reasoning import choose
    client=fake();times=iter([0.,0.,181.,182.,183.])
    value=batching.generate('main',result,None,None,lambda batch,timeout:choose(batch,client,timeout=timeout),clock=lambda:next(times))
    assert len(client.calls)==1 and value['mode']=='llm_partial'
    assert all(b['failure_code']=='time_limit' for b in value['generation']['batches'][1:])
    batching.validate_dossier(value,result)


def test_model_verification_time_cannot_start_a_post_after_the_deadline(result,monkeypatch):
    from procurement_desktop.reasoning import choose
    moments=iter([0.,121.]);monkeypatch.setattr('procurement_desktop.reasoning.monotonic',lambda:next(moments))
    client=fake();payload=core.packet(core.floor(result));payload['entries']=payload['entries'][:1]
    answer=choose(payload,client,timeout=120.)
    assert answer['attempts']==0 and answer['failure_code']=='review_time_limit'
    assert client.calls==[] and client.closed==1


def test_single_finding_larger_than_context_stays_grounded_without_a_call(result,monkeypatch):
    monkeypatch.setattr(batching,'MAX_BYTES',100)
    client=fake();value=reason(result,'ollama',client)
    assert client.calls==[] and value['attempts']==0 and value['mode']=='fallback'
    assert all(b['failure_code']=='entry_payload_limit' for b in value['generation']['batches'])
    batching.validate_dossier(value,result)


@pytest.mark.parametrize('kind',['tender','contract','payment'])
@pytest.mark.parametrize('fail_at',[None,2])
def test_all_procurement_modules_keep_their_domain_rules_with_many_findings(kind,fail_at):
    from procurement_desktop.reasoning import review_tender,review_contract,review_payment
    if kind=='tender':
        from procurement_tender.examples import example
        from procurement_tender.schemas import TenderRequest
        from procurement_tender.sources import verify
        data=example();row=data['tenders'][0]
        data['tenders']=[{**deepcopy(row),'id':f'T-{i+1}'} for i in range(25)]
        request=TenderRequest.model_validate({**data,'provider':'ollama'});source=verify();review=review_tender
    elif kind=='contract':
        from procurement_contract.examples import example
        from procurement_contract.schemas import ContractRequest
        from procurement_contract.sources import verify
        data=example();row=data['contracts'][0];data['contracts']=[]
        for i in range(25):
            item={**deepcopy(row),'id':f'C-{i+1}'}
            for table in ('increases','transfers'):
                for j,event in enumerate(item[table]):event['id']=f'{table}-{i}-{j}'
            data['contracts'].append(item)
        request=ContractRequest.model_validate({**data,'provider':'ollama'});source=verify();review=review_contract
    else:
        from procurement_payment.examples import example
        from procurement_payment.schemas import PaymentRequest
        data=example();original=deepcopy(data)
        for table in ('invoices','payments','bank_transactions','allocations'):data[table]=[]
        for i in range(25):
            for table in ('invoices','payments','bank_transactions','allocations'):
                for row in original[table]:
                    item=deepcopy(row)
                    for key in ('id','invoice_id','payment_id','bank_transaction_id','bank_reference','transaction_key'):
                        if key in item:item[key]=f'{i}-{item[key]}'
                    data[table].append(item)
        request=PaymentRequest.model_validate({**data,'provider':'ollama'});source=Corpus();review=review_payment
    client=fake(fail_at=fail_at);value=review(request,'a'*64,source,client)
    assert value['attempts']==len(client.calls)>1
    assert value['mode']==('llm_partial' if fail_at else 'llm_selection')
    batching.validate_review(kind,value,'a'*64)
    if kind=='payment':
        assert value['source_promotion_allowed'] is False and value['llm_role']=='follow_up_selection_only'
        assert all('arguments' not in e for e in client.calls[0]['cases'])
