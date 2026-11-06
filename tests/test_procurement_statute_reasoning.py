"""Protocol/provenance tests; fake replies are not legal or model evidence."""
from copy import deepcopy
from hashlib import sha256
import json

import pytest

from payables_system2.protocol import canonical,digest
from research_tools import procurement_statute_cases as cases
from research_tools import procurement_statute_reasoning as reasoner
from research_tools import procurement_official_reasoning_study as study


@pytest.fixture(scope='session')
def items():return cases.cases()


@pytest.fixture
def payload(items):return deepcopy(items[0]['payload'])


def answer(payload):
    return {'state':'conditional_concern','case_summary':'Bu metin yalnız yazılım sözleşmesini sınamak için hazırlanmış örnektir.',
        'applications':[{'source_id':payload['provisions'][0]['id'],'fact_ids':[payload['case']['facts'][0]['id']],
            'reason':'Bu kaynak bağlantısı yalnız test içindir; olgunun anlamını veya hukuki yeterliliğini doğrulamaz.'}],
        'missing_information':[]}


def fake_client(payload,*,paid=False,wrong_model=False,truncated=False,held='0.0000',wrong_route=False,close_error=False):
    class Fake:
        def __init__(self,settings):self.settings=settings
        def verify_free(self):
            if paid:raise ValueError('not_verified_free')
            return {'provider':self.settings.provider,'model':self.settings.model,'local':self.settings.provider=='ollama',
                'model_digest':reasoner.LOCAL_DIGEST,'price':0,
                'pricing':{'prompt_token_price':0,'completion_token_price':0,'currency':'CR'}}
        def request(self,method,path,**kwargs):
            text=json.dumps(answer(payload))
            if self.settings.provider=='ollama':
                return {'model':'wrong' if wrong_model else self.settings.model,'done':True,
                    'done_reason':'length' if truncated else 'stop','message':{'content':text}}
            return {'model':'wrong' if wrong_model else reasoner.CLOUD_MODEL,
                'choices':[{'finish_reason':'length' if truncated else 'stop','message':{'content':text}}],
                'usage':{'evren':{'routed_model':'unexpected' if wrong_route else reasoner.CLOUD_MODEL,'credits_held_cr':held}}}
        def close(self):
            if close_error:raise ValueError('test_close_error')
    return Fake


def test_case_origins_are_separate_and_no_precomposed_application_or_label_is_sent(items):
    assert len(items)==10
    assert sum(i['origin']=='external_report_projection' for i in items)==3
    assert sum(i['origin']=='synthetic_counterfactual' for i in items)==7
    for item in items:
        encoded=canonical(item['payload'])
        assert all(s not in encoded for s in ('conditional_application','rule_connection','norm_paraphrase',
            'expected_screen','allowed_states','primary_source_any_of','manual_dimensions','external_report_projection'))
        assert 'Denetçi' not in encoded and 'BULGU' not in encoded
        assert item['payload_sha256']==digest(item['payload'])
        assert len(item['payload']['provisions'])==6
    split=next(i for i in items if i['name']=='split_report')['payload']['case']
    assert all('aynı tedarikçi' not in f['text'].casefold() for f in split['facts'])
    assert any('tedarikçi kimliği' in t for t in split['unknowns'])


@pytest.mark.parametrize('change',['source','foreign_fact','duplicate_source','duplicate_fact','extra_field','state','spaces'])
def test_answer_must_keep_sources_and_facts_within_case(payload,change):
    value=answer(payload)
    if change=='source':value['applications'][0]['source_id']='invented-law'
    elif change=='foreign_fact':value['applications'][0]['fact_ids']=['other-case:F1']
    elif change=='duplicate_source':value['applications']*=2
    elif change=='duplicate_fact':value['applications'][0]['fact_ids']*=2
    elif change=='extra_field':value['confirmed_violation']=True
    elif change=='state':value['state']='confirmed_violation'
    else:value['applications'][0]['reason']=' '*60
    with pytest.raises(ValueError):reasoner.validate(json.dumps(value),payload)


def test_duplicate_json_keys_rejected(payload):
    raw=json.dumps(answer(payload))
    with pytest.raises(ValueError,match='statute_duplicate_key'):
        reasoner.validate(raw[:-1]+',"state":"insufficient_basis"}',payload)


@pytest.mark.parametrize('provider,model',reasoner.ARMS)
def test_fake_source_bound_draft_is_not_semantic_validation(payload,provider,model):
    row=reasoner.generate(payload,provider,model,key_file='private-key-path',client_factory=fake_client(payload))
    assert row['mode']=='bound_draft' and row['attempts']==1
    assert row['legal_validation'] is row['semantic_validation'] is False
    assert row['resolved'][0]['source']==payload['provisions'][0]
    assert row['resolved'][0]['facts']==[payload['case']['facts'][0]]
    assert 'private-key-path' not in canonical(row)


@pytest.mark.parametrize('kwargs,attempts',[({'paid':True},0),({'wrong_model':True},1),({'truncated':True},1)])
def test_failed_free_check_wrong_model_or_truncation_cannot_pass(payload,kwargs,attempts):
    for provider,model in reasoner.ARMS:
        row=reasoner.generate(payload,provider,model,client_factory=fake_client(payload,**kwargs))
        assert row['mode']=='unavailable' and row['attempts']==attempts
        assert row['answer'] is row['resolved'] is None


def test_duplicate_fact_and_claim_ids_fail_before_client_creation(payload):
    payload['case']['party_claims'].append(deepcopy(payload['case']['facts'][0]))
    def no_client(*args,**kwargs):pytest.fail('Duplicate premise IDs must be rejected before client creation')
    row=reasoner.generate(payload,*reasoner.ARMS[0],client_factory=no_client)
    assert row['mode']=='unavailable' and row['attempts']==0 and row['request'] is None
    assert row['failure_code']=='statute_duplicate_premise_id'
    with pytest.raises(ValueError,match='statute_duplicate_premise_id'):reasoner.resolve(answer(payload),payload)


@pytest.mark.parametrize('kwargs',[{'wrong_route':True},{'held':'1.0000'},{'held':None}])
def test_canonical_cloud_route_and_zero_hold_are_required(payload,kwargs):
    row=reasoner.generate(payload,*reasoner.ARMS[1],client_factory=fake_client(payload,**kwargs))
    assert row['mode']=='unavailable' and row['attempts']==1
    assert row['answer'] is None and row['raw_reply'] and row['response']['choices'][0]['message']['content']==row['raw_reply']


def test_same_model_id_with_nonzero_price_is_not_called(payload):
    base=fake_client(payload)
    class Paid(base):
        def verify_free(self):
            value=super().verify_free();value['pricing']['prompt_token_price']=1
            return value
        def request(self,*args,**kwargs):pytest.fail('No generation after nonzero pricing')
    row=reasoner.generate(payload,*reasoner.ARMS[1],client_factory=Paid)
    assert row['attempts']==0 and row['failure_code']=='statute_not_free'


def test_cleanup_failure_keeps_received_draft_record(payload):
    row=reasoner.generate(payload,*reasoner.ARMS[0],client_factory=fake_client(payload,close_error=True))
    assert row['mode']=='bound_draft' and row['raw_reply']
    assert row['close_failure_code']=='test_close_error'


@pytest.fixture
def experiment(tmp_path,monkeypatch,items,payload):
    monkeypatch.setattr(cases,'cases',lambda:deepcopy(items))
    monkeypatch.setattr(cases,'source_receipt',lambda:{'admission_sha256':sha256(cases.ADMISSION.read_bytes()).hexdigest()})
    monkeypatch.setattr(reasoner,'client_for',fake_client(payload))
    study.prepare(tmp_path,None)
    return tmp_path


def save_row(folder,plan,*,unavailable=False):
    case=plan['cases'][0];provider,model=reasoner.ARMS[0]
    row=reasoner.generate(case['payload'],provider,model,client_factory=fake_client(case['payload'],paid=unavailable))
    row.update(case_id=case['id'],plan_sha256=plan['plan_sha256'])
    arm=study.arm_path(folder,provider,model);arm.mkdir(exist_ok=True)
    path=arm/(case['id']+'.json');study.write(path,row)
    return path,row


def test_absent_or_unavailable_calls_never_count_as_drafts_and_strata_remain_separate(experiment):
    plan=study.load(experiment)
    empty=study.report(experiment)
    assert all(a['recorded_cases']==0 for a in empty['arms'])
    save_row(experiment,plan,unavailable=True)
    report=study.report(experiment)
    assert sum(a['generation_attempts'] for a in report['arms'])==0
    assert sum(a['technical_failures'] for a in report['arms'])==1
    assert all(len(a['strata'])==2 and a['median_seconds'] is None for a in report['arms'])


@pytest.mark.parametrize('change',['request','raw','answer','resolved','plan'])
def test_replay_rejects_modified_request_or_evidence(experiment,change):
    plan=study.load(experiment);path,row=save_row(experiment,plan)
    if change=='request':
        row['request']['options']['seed']+=1;row['request_sha256']=digest(row['request'])
    elif change=='raw':row['raw_reply']+=' '
    elif change=='answer':row['answer']['state']='insufficient_basis'
    elif change=='resolved':row['resolved'][0]['source']['excerpts'][0]['text']='changed source'
    else:
        p=read_plan=study.read(experiment/'plan.json');p['cases'][0]['payload']['case']['facts'][0]['text']='changed'
        study.write(experiment/'plan.json',p)
    if change!='plan':study.write(path,row)
    with pytest.raises(ValueError):study.report(experiment)


def test_blind_packet_has_no_model_or_reference_labels(experiment):
    plan=study.load(experiment);save_row(experiment,plan)
    output=experiment/'blind.json'
    assert study.blind_packet(experiment,output)==1
    raw=output.read_text(encoding='utf-8')
    assert all(s not in raw for s in ('gemma','deepseek','ollama','expected_screen','external_report_projection'))
    assert study.read(output.with_suffix('.map.json'))[0]['provider']=='ollama'
