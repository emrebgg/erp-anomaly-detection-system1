"""Experimental source-link/replay contract; fake replies are not model evidence."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import pytest

from payables_system2.protocol import canonical, digest
from research_tools import procurement_field_review as reviewer
from research_tools import procurement_field_review_study as study


@pytest.fixture
def payload():
    return study.build_items()[0]['payload']


def answer(payload):
    return {f:{'verdict':'supported','evidence_ids':[payload['evidence'][0]['id']],
        'reason':'Bu kaynak bağlantısı yalnız test yanıtıdır; anlam doğruluğunu göstermemektedir.'}
        for f in reviewer.FIELDS}


def test_controls_are_development_language_pairs_without_role_leakage():
    items=study.build_items()
    assert len(items)==24
    assert sum(i['variant']=='authored_error' for i in items)==12
    assert sum(i['partition']=='new_language_development_controls' for i in items)==12
    for item in items:
        text=canonical(item['payload'])
        assert all(key not in text for key in ('authored_error','authored_supported','target_field','why_negative','parent_edit'))
        assert item['payload_sha256']==digest(item['payload'])
    for partition in {i['partition'] for i in items}:
        for scenario in {i['scenario'] for i in items}:
            positive=next(i for i in items if i['partition']==partition and i['scenario']==scenario and i['variant']=='authored_supported')
            negative=next(i for i in items if i['partition']==partition and i['scenario']==scenario and i['variant']=='authored_error')
            assert positive['payload']['evidence']==negative['payload']['evidence']
            assert [f for f in reviewer.FIELDS if positive['payload']['draft'][f]!=negative['payload']['draft'][f]]==[negative['target_field']]


def test_sources_are_resolved_from_chosen_ids_without_copying_or_adding_others(payload):
    checked=reviewer.validate(json.dumps(answer(payload)),payload)
    resolved=reviewer.resolve(checked,payload)
    for f in reviewer.FIELDS:
        assert resolved[f]['evidence']==[payload['evidence'][0]]
        assert len(resolved[f]['evidence'])==1
    resolved[reviewer.FIELDS[0]]['evidence'][0]['text']='changed display'
    assert payload['evidence'][0]['text']!='changed display'


@pytest.mark.parametrize('change', ['foreign_source','duplicates','no_source','spaces','missing_field','extra_quote'])
def test_invalid_review_links_or_field_coverage_fail(payload,change):
    value=answer(payload);field=reviewer.FIELDS[0]
    if change=='foreign_source': value[field]['evidence_ids']=['other_case:source']
    elif change=='duplicates': value[field]['evidence_ids']*=2
    elif change=='no_source': value[field]['evidence_ids']=[]
    elif change=='spaces': value[field]['reason']=' '*25
    elif change=='missing_field': value.pop(field)
    else: value[field]['quote']='new invented text'
    with pytest.raises(ValueError): reviewer.validate(json.dumps(value),payload)


def test_duplicate_json_key_fails(payload):
    raw=json.dumps(answer(payload))
    with pytest.raises(ValueError,match='field_review_duplicate_key'):
        reviewer.validate(raw[:-1]+',"case_summary":{}}',payload)


def fake_client(payload, *, model=None, digest_value=reviewer.MODEL_DIGEST, done_reason='stop', paid=False):
    class Fake:
        def __init__(self, settings): self.settings=settings
        def verify_free(self):
            if paid: raise ValueError('not_verified_free')
            return {'model_digest':digest_value,'local':True,'price':0,'provider':'ollama','model':reviewer.MODEL}
        def request(self,method,path,**kwargs):
            if path=='/api/show': return {'capabilities':['completion','thinking'],'thinking':{'values':[True,False],'default':True}}
            if path=='/api/version': return {'version':'unit-test-only'}
            return {'model':model or reviewer.MODEL,'done':True,'done_reason':done_reason,
                    'message':{'content':json.dumps(answer(payload)),'thinking':'private reasoning marker omitted from stored output'}}
        def close(self): pass
    return Fake


def test_thinking_arms_keep_same_budget_and_store_only_final_text(payload):
    direct=reviewer.request(payload,False); thinking=reviewer.request(payload,True)
    assert direct['options']==thinking['options'] and direct['messages']==thinking['messages']
    assert {k:v for k,v in direct.items() if k!='think'}=={k:v for k,v in thinking.items() if k!='think'}
    row=reviewer.review(payload,True,client_factory=fake_client(payload))
    assert row['mode']=='no_objection_reported' and row['attempts']==1
    assert row['legal_validation'] is row['semantic_validation'] is False
    assert row['thinking_characters']>0 and len(row['thinking_sha256'])==64
    assert 'private reasoning marker' not in canonical(row)


@pytest.mark.parametrize('kwargs,attempts', [({'paid':True},0),({'digest_value':'a'*64},0),
                                         ({'model':'unexpected'},1),({'done_reason':'length'},1)])
def test_wrong_model_free_failure_or_truncation_cannot_be_a_review(payload,kwargs,attempts):
    row=reviewer.review(payload,True,client_factory=fake_client(payload,**kwargs))
    assert row['mode']=='unavailable' and row['attempts']==attempts
    assert row['checks'] is row['resolved'] is None


@pytest.fixture
def experiment(tmp_path,monkeypatch,payload):
    monkeypatch.setattr(reviewer,'client_for',fake_client(payload))
    study.prepare(tmp_path)
    return tmp_path


def test_plan_has_exactly_one_call_per_arm_item_and_missing_results_never_pass(experiment):
    plan=study.load(experiment)
    assert len(plan['schedule'])==48
    assert len({(s['item_id'],s['thinking']) for s in plan['schedule']})==48
    assert plan['retries']==0 and plan['automatic_promotion'] is False
    assert all(a['recorded_items']==0 and not a['preliminary_gate_met'] for a in study.report(experiment)['arms'])


def save_test_record(folder,plan,*,unavailable=False):
    scheduled=plan['schedule'][0];item=next(i for i in plan['items'] if i['id']==scheduled['item_id'])
    row=reviewer.review(item['payload'],scheduled['thinking'],client_factory=fake_client(item['payload'],paid=unavailable))
    row.update(item_id=item['id'],plan_sha256=plan['plan_sha256'],schedule_index=1)
    path=folder/'records'/(item['id']+('-thinking' if scheduled['thinking'] else '-direct')+'.json')
    path.parent.mkdir(exist_ok=True)
    study.write(path,row)
    return path,row


def test_all_unavailable_records_have_no_median_and_cannot_pass(experiment):
    plan=study.load(experiment)
    save_test_record(experiment,plan,unavailable=True)
    result=study.report(experiment)
    assert sum(a['technical_failures'] for a in result['arms'])==1
    assert all(a['median_seconds'] is None and a['error_targets_flagged']==0 and not a['preliminary_gate_met'] for a in result['arms'])


@pytest.mark.parametrize('change', ['request','checks','resolved','raw_reply'])
def test_replay_binds_request_and_model_chosen_sources(experiment,change):
    plan=study.load(experiment)
    path,row=save_test_record(experiment,plan)
    if change=='request':
        row['request']['options']['seed']+=1
        row['request_sha256']=digest(row['request'])
    elif change=='checks': row['checks'][reviewer.FIELDS[0]]['verdict']='contradicted'
    elif change=='resolved': row['resolved'][reviewer.FIELDS[0]]['evidence'][0]['text']='different source text'
    else: row['raw_reply']+=' '
    study.write(path,row)
    with pytest.raises(ValueError): study.report(experiment)


def test_published_48_real_records_replay_without_model_calls(monkeypatch):
    folder=Path(__file__).resolve().parents[1]/'docs/benchmarks/field_review_thinking_v2'
    def no_network(*args,**kwargs): pytest.fail('Offline replay must not call a model')
    monkeypatch.setattr(reviewer,'client_for',no_network)
    result=study.report(folder)
    assert result==study.read(folder/'results.json')
    assert sum(a['generation_attempts'] for a in result['arms'])==48
    assert sum(a['recorded_items'] for a in result['arms'])==48
    assert all(not a['preliminary_gate_met'] for a in result['arms'])
    manifest=study.read(folder/'manifest.json')
    assert {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and p.name!='manifest.json'}==set(manifest['files'])
    for name,info in manifest['files'].items():
        assert sha256((folder/name).read_bytes()).hexdigest()==info['sha256']
