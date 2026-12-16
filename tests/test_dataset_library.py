from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import threading
import time

from fastapi.testclient import TestClient
import pytest

from procurement_desktop.dataset_library import registry, analysis, explanations, native
from procurement_desktop.app import create_app


@pytest.fixture
def corpus(tmp_path,monkeypatch):
    cases=[]
    for i in range(150):
        identity=f'CASE-{i}'
        cases.append({'id':identity,'group_id':f'GROUP-{i//2}','values':{'amount':10+i%7,'currency':'TRY'},
                      'records':[{'id':'source:'+identity,'table':'invoices','values':{'amount':10+i%7}}],
                      'events':[{'id':identity+':a','activity':'Sipariş','timestamp':'2025-01-01','record_id':'source:'+identity},
                                {'id':identity+':b','activity':'Fatura','timestamp':f'2025-01-{2+i%5:02d}','record_id':'source:'+identity}]})
    # Deliberately extreme held-out observation, chosen from group ids only.
    splits=analysis.group_split(cases)
    cases[splits['evaluation'][0]]['values']['amount']=100000
    entry={'id':'test','name':'Test','family_id':'test','kind':'synthetic_publisher', 'source_url':'local:test','license':'test',
           'input_file':'test.json.gz','labels_file':'test.labels.json.gz','labels_available':True,
           'cases':len(cases),'source_records':len(cases),'events':300,'numeric_fields':['amount'],
           'categorical_fields':['currency'],'checks':[],'module':None,'legal_scope':'unknown'}
    inputs=tmp_path/entry['input_file']; labels=tmp_path/entry['labels_file']
    inputs.write_bytes(gzip.compress(json.dumps({'cases':cases}).encode()))
    labels.write_bytes(gzip.compress(json.dumps({c['id']:i%17==0 for i,c in enumerate(cases)}).encode()))
    entry['input_sha256']=sha256(inputs.read_bytes()).hexdigest();entry['labels_sha256']=sha256(labels.read_bytes()).hexdigest()
    monkeypatch.setattr(registry,'spec',lambda identity:entry if identity=='test' else None)
    monkeypatch.setattr(registry,'path_for',lambda e,field='input_file':tmp_path/e[field] if (tmp_path/e[field]).exists() else None)
    monkeypatch.setattr(registry,'catalog',lambda:{'schema_version':1,'family_count':1,'datasets':[{**entry,'available':True}]})
    registry._load.cache_clear()
    yield entry,cases,tmp_path
    registry._load.cache_clear()


def test_live_model_label_changes_do_not_change_scores_or_source_group_split(corpus,monkeypatch):
    entry,cases,path=corpus
    first=analysis.run(entry,lambda *a:None,threading.Event())
    labels=path/entry['labels_file']
    labels.write_bytes(gzip.compress(json.dumps({c['id']:True for c in cases}).encode()))
    entry['labels_sha256']=sha256(labels.read_bytes()).hexdigest()
    second=analysis.run(entry,lambda *a:None,threading.Event())
    assert first['model']==second['model']
    assert first['rows']==second['rows']
    assert first['evaluation']!=second['evaluation']
    assert first['model']['labels_used_for_training'] is False
    assert first['model']['source_group_overlap']==0
    assert first['model']['scored_cases']==len(analysis.group_split(cases)['evaluation'])
    assert registry.digest({k:v for k,v in first.items() if k!='analysis_sha256'})==first['analysis_sha256']
    assert any(f['origin']=='machine_learning' for r in first['rows'] for f in r['findings'])


def test_label_feature_is_rejected_and_source_tampering_fails_closed(corpus):
    entry,cases,path=corpus
    bad={**entry,'numeric_fields':['fraud_injected']}
    with pytest.raises(ValueError,match='Etiket'): analysis.model(cases,bad)
    (path/entry['input_file']).write_bytes(gzip.compress(b'{"cases":[]}'))
    with pytest.raises(ValueError,match='kimli'): registry.load(entry)


def test_writer_revision_does_not_invalidate_scores_but_scoring_revision_does(tmp_path,monkeypatch):
    import shutil
    for path in Path(analysis.__file__).parent.glob('*.py'):shutil.copy2(path,tmp_path/path.name)
    monkeypatch.setattr(analysis,'__file__',str(tmp_path/'analysis.py'))
    before=analysis.identity()
    (tmp_path/'explanations.py').write_text('# changed writer only\n',encoding='utf-8')
    assert analysis.identity()==before
    (tmp_path/'features.py').write_text('# changed scoring features\n',encoding='utf-8')
    assert analysis.identity()!=before


def test_supervised_run_keeps_the_original_baseline_and_its_metrics(corpus):
    entry,cases,path=corpus
    labels=path/entry['labels_file']
    labels.write_bytes(gzip.compress(json.dumps({c['id']:c['values']['amount']>13 for c in cases}).encode()))
    entry.update(id='synb2b',learning={'enabled':True},labels_sha256=sha256(labels.read_bytes()).hexdigest())
    report=analysis.run(entry,lambda *a:None,threading.Event())
    assert report['model']['labels_used_for_training'] is True
    assert report['model']['baseline']['method']=='IsolationForest'
    assert report['model']['baseline']['evaluation']['labeled_scored_cases']==report['evaluation']['labeled_scored_cases']
    assert report['model']['baseline']['threshold']
    assert '_local_inspection' not in report['model']
    flagged=[f for row in report['rows'] for f in row['findings'] if f['origin']=='machine_learning']
    assert flagged and all('local_sensitivity' in f for f in flagged)


def test_group_members_never_cross_splits_and_cancellation_stops_learning(corpus):
    _,cases,_=corpus; splits=analysis.group_split(cases)
    groups={s:{cases[i]['group_id'] for i in indices} for s,indices in splits.items()}
    assert not groups['train']&groups['evaluation'] and not groups['calibration']&groups['evaluation']
    event=threading.Event();event.set()
    with pytest.raises(InterruptedError): analysis.model(cases,corpus[0],event)


def test_calendar_day_ties_do_not_invent_process_edges():
    events=[{'id':str(i),'activity':activity,'timestamp':day} for i,(activity,day) in enumerate([
        ('Order','2025-01-01'),('Approve','2025-01-01'),('Pay','2025-02-01'),('Close','2025-03-01')])]
    edges=list(analysis.calendar_edges({'events':events}))
    assert [(a[1]['activity'],b[1]['activity']) for a,b in edges]==[('Pay','Close')]


def test_foreign_packet_does_not_produce_turkish_law_and_actual_requests_are_receipted(corpus):
    entry,cases,_=corpus; case=cases[0]
    row={'findings':[analysis.finding('F1','rule','Tutar','Beklenen','Gözlenen',case['records'])]}
    assert explanations.legal_packet(case)['matches']==[]
    class Fake:
        def __init__(self,*a): pass
        def verify_free(self): return {'provider':'ollama','model':explanations.MODEL,'model_digest':'a'*64,'local':True}
        def request(self,method,path,json):
            self.body=json
            return {'done':True,'done_reason':'stop','model':explanations.MODEL,
                    'message':{'content':__import__('json').dumps({'drafts':[{
                        'finding_id':'F1','evidence_ids':case['records'][0:1] and [case['records'][0]['id']],
                        'source_ids':[],'reasoning':'Gözlenen fark, fatura belgeleriyle incelenmelidir.',
                        'legal_context':'Kurum ve tarih doğrulanmadığından hukuki dayanak kurulamadı.',
                        'missing_information':'Özgün faturalar ve muhasebe kayıtları incelenmelidir.'}]})}}
        def close(self): pass
    receipt=explanations.generate(case,row,'a'*64,Fake)
    assert receipt['state']=='accepted' and receipt['legal_scope']=='scope_abstention'
    assert receipt['request'] and receipt['response']
    options=receipt['request']['options']
    assert options['num_ctx']-options['num_predict']-512>=len(json.dumps(receipt['request'],ensure_ascii=False).encode())
    assert receipt['draft'][0]['text']!=row['findings'][0]['explanation']
    assert receipt['generation_method']=='grounded_written_draft_v2' and receipt['binding_validation']
    assert receipt['legal_sources']==[] and receipt['legal_validation'] is False
    class Bad(Fake):
        def request(self,*a,**kw): return {'done':True,'model':explanations.MODEL,'message':{'content':'{"finding_ids":["invented"],"source_ids":[]}'}}
    assert explanations.generate(case,row,'a'*64,Bad)['state']=='failed'


def test_oversized_evidence_is_rejected_without_silent_truncation_or_model_call(corpus):
    _,cases,_=corpus
    case={**cases[0],'values':{'long_source_field':'x'*30000}}
    row={'findings':[analysis.finding('F1','rule','Tutar','Beklenen','Gözlenen',case['records'])]}
    def no_call(*a):raise AssertionError('Oversized evidence must not reach the provider')
    with pytest.raises(ValueError,match='kanıtlar kesilmeden'):
        explanations.generate(case,row,'a'*64,no_call)


@pytest.mark.parametrize('numeric',[False,True])
def test_budget_model_cannot_restate_or_mix_numeric_thresholds(corpus,numeric):
    _,cases,_=corpus;case=cases[0]
    row={'findings':[analysis.finding('F1','rule','Ödenek','Beklenen','Gözlenen',case['records'])]}
    row['findings'][0]['control']='annual_budget_cap'
    class Fake:
        def __init__(self,*a):pass
        def verify_free(self):return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*a,**kw):
            draft={'finding_id':'F1','evidence_ids':[case['records'][0]['id']],'source_ids':[],
                'reasoning':'Ödenek karşılığı ile standart parasal limit ayrı değerlendirilmelidir.',
                'legal_context':'Uygun görüş koşulu özgün belgeler üzerinden incelenmelidir.',
                'missing_information':'Kurul görüşü ve bütçe belgeleri incelenmelidir.'}
            if numeric:draft['reasoning']='Ödeneğin yüzde 10 karşılığı 4428335 olarak belirlenmiştir.'
            return {'done':True,'model':explanations.MODEL,'message':{'content':json.dumps({'drafts':[draft]})}}
    receipt=explanations.generate(case,row,'a'*64,Fake)
    assert receipt['quantitative_restatement_allowed'] is False
    assert receipt['state']==('failed' if numeric else 'accepted')
    if numeric:assert receipt['failure_code']=='model_budget_numeric_restatement' and 'draft' not in receipt


@pytest.mark.parametrize('defect',['chronology','documents','cash'])
def test_bpi_invoice_control_rejects_observed_goods_receipt_confusion(corpus,defect):
    _,cases,_=corpus;case={**cases[0],'_dataset_id':'bpi2019'}
    f=analysis.finding('F1','process_mining','Fatura girişinden önce kapatma','Beklenen','Gözlenen',case['records']);f['control']='clear_before_invoice'
    class Fake:
        def __init__(self,*a):pass
        def verify_free(self):return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*a,**kw):
            assert 'Fatura giriş sırasını mal kabul sırasıyla karıştırma' in kw['json']['messages'][0]['content']
            d={'finding_id':'F1','evidence_ids':[case['records'][0]['id']],'source_ids':[],
                'reasoning':'Faturanın mal kabulünden önce kapatılması standart sürece aykırıdır.',
                'legal_context':'Hukuki dayanak kaynakta doğrulanamadı.',
                'missing_information':'Özgün fatura ve mal kabul belgeleri gereklidir.'}
            if defect=='documents':d['reasoning']='Muhasebe kapatma ve fatura kayıt sırası incelenmelidir.'
            if defect=='cash':d['reasoning']='Fatura sisteme kaydedilmeden ödeme tamamlanmış gibi görünmektedir.'
            return {'done':True,'model':explanations.MODEL,'message':{'content':json.dumps({'drafts':[d]})}}
    receipt=explanations.generate(case,{'findings':[f]},'a'*64,Fake)
    assert receipt['state']=='failed' and receipt['failure_code']==('model_bpi_missing_invoice_documents' if defect=='documents' else 'model_bpi_unrelated_receipt_claim')
    assert receipt['attempt_count']==1 and len(receipt['responses'])==1 and 'draft' not in receipt


def test_one_incomplete_generation_retry_preserves_both_actual_responses(corpus):
    _,cases,_=corpus;case=cases[0];bodies=[]
    row={'findings':[analysis.finding('F1','rule','Tutar','Beklenen','Gözlenen',case['records'])]}
    class Fake:
        def __init__(self,*a):pass
        def verify_free(self):return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*a,**kw):
            bodies.append(kw['json'])
            if len(bodies)==1:return {'done':True,'done_reason':'length','model':explanations.MODEL,'message':{'content':'{"drafts":['}}
            d={'finding_id':'F1','evidence_ids':[case['records'][0]['id']],'source_ids':[],
                'reasoning':'Kayıt farkı kaynak belgelerle incelenmelidir.',
                'legal_context':'Bu kaynak için hukuki kapsam doğrulanamadı.',
                'missing_information':'Özgün faturalar ve muhasebe kayıtları gereklidir.'}
            return {'done':True,'model':explanations.MODEL,'message':{'content':json.dumps({'drafts':[d]})}}
    receipt=explanations.generate(case,row,'a'*64,Fake)
    assert receipt['state']=='accepted' and receipt['attempt_count']==2
    assert bodies[0]==bodies[1] and len(receipt['responses'])==2
    assert receipt['responses'][0]['done_reason']=='length'
    assert receipt['response']==receipt['responses'][1]
    assert len(receipt['explanation_engine_sha256'])==64


def test_one_transient_http_500_retry_preserves_both_attempts(corpus, monkeypatch):
    from payables_system2.client import ProviderError
    monkeypatch.setattr(explanations.time, 'sleep', lambda *_: None)
    _,cases,_=corpus;case=cases[0];bodies=[]
    row={'findings':[analysis.finding('F1','rule','Tutar','Beklenen','Gözlenen',case['records'])]}
    class Fake:
        def __init__(self,*a):pass
        def verify_free(self):return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*a,**kw):
            bodies.append(kw['json'])
            if len(bodies)==1: raise ProviderError('HTTP_500')
            d={'finding_id':'F1','evidence_ids':[case['records'][0]['id']],'source_ids':[],
                'reasoning':'Kayıt farkı kaynak belgelerle incelenmelidir.',
                'legal_context':'Bu kaynak için hukuki kapsam doğrulanamadı.',
                'missing_information':'Özgün faturalar ve muhasebe kayıtları gereklidir.'}
            return {'done':True,'model':explanations.MODEL,'message':{'content':json.dumps({'drafts':[d]})}}
    receipt=explanations.generate(case,row,'a'*64,Fake)
    assert receipt['state']=='accepted' and receipt['attempt_count']==2
    assert bodies[0]==bodies[1] and len(receipt['responses'])==2
    assert receipt['responses'][0]=={'transport_error':'HTTP_500'}

    class AlwaysFail:
        def __init__(self,*a):pass
        def verify_free(self):return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*a,**kw): raise ProviderError('HTTP_500')
    failed=explanations.generate(case,row,'a'*64,AlwaysFail)
    assert failed['state']=='failed' and failed['failure_code']=='HTTP_500' and failed['attempt_count']==2


def test_native_scoped_sources_and_process_model_use_existing_engines():
    from procurement_tender.examples import example
    from procurement_process.examples import demo
    case={'id':'native','module':'tender','input':example()}
    result=native.review(case)
    rows=native.finding_rows(result)
    assert len({r.get('id',r.get('finding_id')) for r in rows})==len(rows)
    packet=explanations.legal_packet(case,result)
    assert packet['state']=='retrieved' and packet['matches'][0]['excerpt']['verified']
    data=demo(); result=native.review({'module':'procurement','input':data['target'],'process_options':data['options']})
    assert any(f['origin']=='machine_learning' for f in native.finding_rows(result))
    assert any(f['origin']=='process_mining' for f in native.finding_rows(result))
    assert any(m['state']=='fitted' for m in result['process_review']['learning']['models'])


def test_native_library_keeps_computed_fact_links_to_original_order(monkeypatch):
    entry=registry.spec('tr_procurement')
    if entry is None or registry.path_for(entry) is None:pytest.skip('Native source corpus not installed')
    case=registry.load(entry)['cases'][0]
    # Exercise the adapter with one unmodified admitted source case.
    monkeypatch.setattr(registry,'load',lambda _entry:{'cases':[case]})
    report=analysis.run({**entry,'cases':1},lambda *a:None,threading.Event())
    finding=next(f for f in report['rows'][0]['findings'] if f['id']=='A1')
    assert finding['evidence_ids']==['O1']
    # O1 is the existing engine evidence key, not the publisher/source ID.
    evidence=next(e for e in native.review(case)['evidence'] if e['id']=='O1')
    assert evidence['table']=='orders'
    assert any(order['id']==evidence['record']['id'] for order in case['input']['orders'])
    assert all(set(f['evidence_ids'])<=set(finding['evidence_ids']) for f in finding['facts'])


@pytest.mark.parametrize('defect',['foreign_evidence','unknown_source','duplicate_finding','truncated','wrong_model'])
def test_written_drafts_reject_unbound_evidence_and_incomplete_generation(corpus,defect):
    _,cases,_=corpus;case=cases[0]
    f=analysis.finding('F1','rule','Tutar','Beklenen','Gözlenen',case['records'])
    class Fake:
        def __init__(self,*a):pass
        def verify_free(self):return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*a,**kw):
            draft={'finding_id':'F1','evidence_ids':[case['records'][0]['id']],'source_ids':[],
                'reasoning':'Gözlenen fark belge incelemesi gerektirir.',
                'legal_context':'Bu kaynakta hukuki kapsam doğrulanamadı.',
                'missing_information':'Özgün fatura ve kayıtlar incelenmelidir.'}
            if defect=='foreign_evidence':draft['evidence_ids']=[cases[1]['records'][0]['id']]
            if defect=='unknown_source':draft['source_ids']=['999']
            return {'done':True,'done_reason':'length' if defect=='truncated' else 'stop',
                'model':'wrong' if defect=='wrong_model' else explanations.MODEL,
                'message':{'content':json.dumps({'drafts':[draft,draft] if defect=='duplicate_finding' else [draft]})}}
    receipt=explanations.generate(case,{'findings':[f]},'a'*64,Fake)
    assert receipt['state']=='failed' and not receipt['binding_validation']
    assert receipt['request'] and receipt['response'] and 'draft' not in receipt


def test_library_api_live_job_download_export_case_and_no_user_records(corpus,tmp_path,monkeypatch):
    import procurement_desktop.app as app_module
    class Fake:
        def __init__(self,*a): pass
        def verify_free(self): return {'model_digest':'test-only'}
        def request(self,method,path,json):
            packet=__import__('json').loads(json['messages'][1]['content'])
            f=packet['findings'][0]
            content=__import__('json').dumps({'drafts':[{'finding_id':f['id'],'evidence_ids':f['evidence_ids'][:1],
                'source_ids':[],'reasoning':'Model skoru inceleme için bir işarettir; hile kanıtı değildir.',
                'legal_context':'Hukuki dayanak için kapsam bilgisi doğrulanamadı.',
                'missing_information':'Özgün belgeler incelenmelidir; kayıt tek başına yeterli değildir.'}]})
            return {'done':True,'model':explanations.MODEL,'message':{'content':content}}
        def close(self): pass
    monkeypatch.setattr(app_module,'local_model_client',Fake)
    client=TestClient(create_app(folder=tmp_path/'records'))
    assert client.get('/api/operator/dataset-library').status_code==200
    start=client.post('/api/operator/dataset-library/runs',json={'dataset_ids':['test']})
    assert start.status_code==202
    identity=start.json()['run_id'];base='/api/operator/dataset-library/runs/'+identity
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        job=client.get(base).json()
        if job['status']!='running':break
        time.sleep(.03)
    assert job['status']=='completed',job
    report=client.get(base+'/datasets/test',params={'status':'review_candidate'}).json()
    assert report['rows'] and report['total_filtered']>0
    case=client.get(base+'/datasets/test/case',params={'case_id':report['rows'][0]['case_id']}).json()
    assert case['case']['records'] and case['rag']['state']=='scope_abstention'
    full=client.get(base+'/datasets/test/export').json()
    assert len(full['analysis']['rows'])==150
    case_id=report['rows'][0]['case_id']
    attempt=client.post(base+'/datasets/test/explain',json={'case_id':case_id,'analysis_sha256':full['analysis']['analysis_sha256']})
    assert attempt.status_code==200 and attempt.json()['state']=='accepted'
    restored=client.get(base+'/datasets/test/case',params={'case_id':case_id}).json()
    assert restored['explanation']['explanation_sha256']==attempt.json()['explanation_sha256']
    status=client.get(base).json()
    assert status['datasets'][0]['coverage']['llm']['accepted']==1
    assert client.get(base+'/datasets/test/export').json()['analysis']==full['analysis']
    assert client.get('/api/operator/cases').json()['total']==0
    assert client.post('/api/operator/dataset-library/runs',json={'dataset_ids':['test','test']}).status_code==422


@pytest.mark.parametrize('archived', [False, True], ids=['latest', 'archive'])
def test_completed_analysis_and_actual_response_survive_a_new_app_without_generation(corpus,tmp_path,monkeypatch,archived):
    import procurement_desktop.app as app_module
    from payables_system2.client import ProviderError
    calls=[]
    class Fake:
        unavailable = False
        def __init__(self,*a):pass
        def verify_free(self):
            if self.unavailable:
                raise ProviderError('ConnectError')
            return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*a,**kw):
            calls.append(kw['json']);packet=json.loads(kw['json']['messages'][1]['content']);f=packet['findings'][0]
            d={'finding_id':f['id'],'evidence_ids':f['evidence_ids'][:1],'source_ids':[],
                'reasoning':'Kaynak kayıt ve belgeler incelenmelidir.',
                'legal_context':'Hukuki kapsam bu kaynak için doğrulanamadı.',
                'missing_information':'Özgün belgeler ve işlem bağlamı gereklidir.'}
            return {'done':True,'model':explanations.MODEL,'message':{'content':json.dumps({'drafts':[d]})}}
    monkeypatch.setattr(app_module,'local_model_client',Fake)
    folder=tmp_path/'reviews'
    library = '/api/operator/dataset-library'

    def run(client):
        response = client.post(library + '/runs', json={'dataset_ids': ['test']})
        assert response.status_code == 202
        run_id = response.json()['run_id']
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            job = client.get(library + '/runs/' + run_id).json()
            if job['status'] != 'running':
                break
            time.sleep(.03)
        assert job['status'] == 'completed' and job['persistence']['state'] == 'saved'
        return run_id

    with TestClient(create_app(folder=folder)) as first:
        identity = run(first)
        prefix = library + '/runs/' + identity
        report=first.get(prefix+'/datasets/test',params={'status':'review_candidate'}).json();case=report['rows'][0]['case_id']
        receipt=first.post(prefix+'/datasets/test/explain',json={'case_id':case,'analysis_sha256':report['analysis_sha256']}).json()
        assert receipt['state']=='accepted' and len(calls)==1
        Fake.unavailable = True
        failed = first.post(prefix+'/datasets/test/explain', json={
            'case_id':case, 'analysis_sha256':report['analysis_sha256'],
        }).json()
        assert failed['state'] == 'failed' and failed['failure_code'] == 'ConnectError'
        if archived:
            damaged_id = run(first)
            (folder / 'dataset-library' / f'{damaged_id}.json.gz').write_bytes(b'invalid snapshot')
        current_id = run(first) if archived else identity
    with TestClient(create_app(folder=folder)) as reopened:
        catalog = reopened.get(library).json()
        assert catalog['current_run_id'] == current_id and catalog['persistence']['state'] == 'restored'
        if archived:
            history = reopened.get(library + '/history', params={'offset': 1, 'limit': 2}).json()
            assert history['total'] == 3 and [item['run_id'] for item in history['runs']] == [damaged_id, identity]
            assert reopened.get(prefix).status_code == 404
            assert reopened.post(library + f'/history/{current_id}/open').status_code == 409
            assert reopened.post(library + f'/history/{identity}/open').json() == {'run_id': identity}
            assert reopened.get(prefix).json()['archived'] is True
            assert reopened.get(prefix).json()['datasets'][0]['coverage']['llm']['accepted'] == 1
            assert reopened.post(library + f'/history/{damaged_id}/open').status_code == 422
            assert reopened.post(prefix + '/cancel').status_code == 404
            assert reopened.post(prefix + '/datasets/test/explain', json={
                'case_id': case, 'analysis_sha256': report['analysis_sha256'],
            }).status_code == 409
            assert reopened.get(library).json()['current_run_id'] == current_id
            assert reopened.get(library + '/performance').json()['run_id'] == current_id
        restored=reopened.get(prefix+'/datasets/test/case',params={'case_id':case}).json()
        assert restored['analysis_sha256']==report['analysis_sha256'] and restored['explanation']==receipt
        assert restored['explanation_current'] is True
        assert restored['latest_explanation_failure_code'] == 'ConnectError'
        assert reopened.get(prefix+'/datasets/test/export').json()['explanations'] == [receipt, failed]
        monkeypatch.setattr(explanations,'engine_identity',lambda:'0'*64)
        historical=reopened.get(prefix+'/datasets/test/case',params={'case_id':case}).json()
        assert historical['explanation_current'] is False and historical['explanation']==receipt
        assert reopened.get('/api/operator/cases').json()['total']==0 and len(calls)==1


@pytest.mark.parametrize('status', ['cancelled', 'failed'])
def test_interrupted_library_run_can_reopen_previous_analysis(corpus, tmp_path, monkeypatch, status):
    root = '/api/operator/dataset-library'
    entered = threading.Event()
    finish = threading.Event()

    def completed_job(client, run_id):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            job = client.get(f'{root}/runs/{run_id}').json()
            if job['status'] != 'running':
                return job
            time.sleep(.02)
        pytest.fail('The isolated library job did not finish')

    with TestClient(create_app(folder=tmp_path/'restore')) as client:
        previous = client.post(f'{root}/runs', json={'dataset_ids':['test']}).json()['run_id']
        assert completed_job(client, previous)['status'] == 'completed'
        report_path = f'{root}/runs/{previous}/datasets/test/export'
        saved = client.get(report_path).json()

        def work(*_):
            entered.set()
            if not finish.wait(10):
                raise TimeoutError('test did not release the analysis')
            if status == 'failed':
                raise ValueError('source read failed')
            return saved['analysis']

        monkeypatch.setattr(analysis, 'run', work)
        current = client.post(f'{root}/runs', json={'dataset_ids':['test']}).json()['run_id']
        restore_path = f'{root}/runs/{current}/restore-previous'
        try:
            assert entered.wait(5)
            assert client.post(restore_path).status_code == 409
            if status == 'cancelled':
                assert client.post(f'{root}/runs/{current}/cancel').json()['stage'] == 'cancelling'
        finally:
            finish.set()
        job = completed_job(client, current)
        assert job['status'] == status and job['datasets'] == []
        assert job['previous_completed_run_id'] == previous
        assert client.post(restore_path).json() == {'run_id':previous}
        assert client.get(root).json()['current_run_id'] == previous
        assert client.get(report_path).json() == saved
        assert client.post(restore_path).status_code == 404


def test_saved_run_with_changed_source_is_unavailable_and_never_silently_reused(corpus,tmp_path):
    from procurement_desktop.dataset_library.api import Runs
    entry,_,path=corpus;folder=tmp_path/'reviews';runs=Runs(folder);job=runs.start(['test'])
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        state=runs.get(job['run_id'])
        if state['status']!='running':break
        time.sleep(.03)
    assert state['status']=='completed' and state['persistence']['state']=='saved'
    original=path/entry['input_file'];original.write_bytes(original.read_bytes()+b'changed')
    restored=Runs(folder)
    assert restored.job is None and restored.persistence['state']=='unavailable'
    assert list((folder/'dataset-library').glob('*.json.gz'))


def test_unavailable_cache_never_blocks_analysis_or_claims_it_was_saved(corpus,tmp_path,monkeypatch):
    from procurement_desktop.dataset_library import storage
    from procurement_desktop.dataset_library.api import Runs
    def unavailable(_folder):raise ValueError('unavailable')
    monkeypatch.setattr(storage,'Cache',unavailable)
    runs=Runs(tmp_path/'reviews')
    assert runs.persistence['state']=='unavailable'
    job=runs.start(['test']);deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        state=runs.get(job['run_id'])
        if state['status']!='running':break
        time.sleep(.03)
    assert state['status']=='completed' and state['persistence']['state']=='failed'


def test_prepared_sap_labels_match_publisher_admission_counts():
    from labeled_erp.ingest import EXPECTED_COUNTS
    for table in ('accounting','changes'):
        entry=registry.spec('sap_'+table)
        if entry is None or registry.path_for(entry,'labels_file') is None: pytest.skip('Large research corpus not installed')
        labels=registry.load(entry,labels=True)
        assert sum(v is True for v in labels.values())==EXPECTED_COUNTS[table]['local_positives']
        assert all(type(v) is bool for v in labels.values())


def test_newly_acquired_sources_keep_events_and_original_payment_rows():
    entry=registry.spec('ocel_p2p')
    if entry is None or registry.path_for(entry) is None: pytest.skip('New source corpus not installed')
    cases=registry.load(entry)['cases']
    groups={}
    for case in cases:
        for event in case['events']:
            if event['id'] in groups: assert groups[event['id']]==case['group_id']
            groups[event['id']]=case['group_id']
    assert len(cases)==16245 and len(groups)>10000
    assert all(not event['timestamp'].startswith('1970') for c in cases for event in c['events'])
    payments=registry.load(registry.spec('nao_payments'))['cases']
    assert len(payments)==531
    assert all(c['records'][0]['values']['Payment date'] for c in payments)


def test_release_only_copies_verified_redistributable_inputs(corpus,monkeypatch,tmp_path):
    from research_tools.build_local_release import copy_library
    entry,_,_=corpus
    entry.update(redistributable=True,family_id='fixture',license='Project fixture',source_url='local')
    blocked={**entry,'id':'unlicensed','redistributable':False}
    monkeypatch.setattr(registry,'index',lambda:{'datasets':[entry,blocked]})
    destination=tmp_path/'release'
    receipt=copy_library(destination)
    assert [e['id'] for e in receipt['datasets']]==['test']
    assert [e['id'] for e in receipt['omitted']]==['unlicensed']
    installed=destination/'procurement_desktop/datasets/library'/entry['input_file']
    assert sha256(installed.read_bytes()).hexdigest()==entry['input_sha256']
    # build() copies public assets before normalized inputs; an existing law
    # directory must remain packageable and preserve the official bytes.
    assert copy_library(destination)==receipt
    from procurement_desktop.dataset_library.eu_law import BUNDLE_SHA256
    assert sha256((installed.parent/'law/tfeu-101.json').read_bytes()).hexdigest()==BUNDLE_SHA256
