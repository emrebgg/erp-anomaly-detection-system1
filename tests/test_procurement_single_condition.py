"""Single-predicate task boundaries, label separation, and missing-run gate."""
from copy import deepcopy

import pytest

from payables_system2.protocol import canonical
from research_tools import procurement_single_condition_probe as probe


def test_probe_labels_and_routing_assistance_do_not_enter_request_as_answers():
    items=probe.make_items();assert len(items)==25
    assert len({i['name'] for i in items})==6
    for item in items:
        body=probe.request(item['payload'])
        assert body['messages'][1]['content']==canonical(item['payload'])
        assert 'reference' not in item['payload']
        assert item['payload']['family_given_by_developer']==item['payload']['predicate']['rule_id']
        assert all(k not in item['payload'] for k in ('required_evidence_ids','value','name'))


def test_correct_value_with_wrong_literal_fact_does_not_pass():
    item=next(i for i in probe.make_items() if i['name']=='medical_emergency' and i['payload']['predicate']['id']=='M3')
    answer={'value':'true','evidence_ids':['F1']}
    assert probe.validate(canonical(answer),item['payload'])==answer
    screen=probe.screen(answer,item)
    assert screen['value_exact'] is True and screen['literal_premise_link_passed'] is False


def test_claims_and_missing_conditions_do_not_become_definite():
    item=next(i for i in probe.make_items() if i['name']=='annual_opinion_claim_only' and i['payload']['predicate']['id']=='A4')
    with pytest.raises(ValueError,match='single_condition_claim_promoted'):
        probe.validate(canonical({'value':'true','evidence_ids':['C1']}),item['payload'])
    assert probe.validate(canonical({'value':'unknown','evidence_ids':['C1']}),item['payload'])
    assert probe.screen({'value':'unknown','evidence_ids':['C1']},item)['literal_premise_link_passed']


def test_duplicate_or_unknown_ids_and_keys_rejected():
    item=probe.make_items()[0]
    for ids in (['missing'],['F1','F1']):
        with pytest.raises(ValueError):probe.validate(canonical({'value':'true','evidence_ids':ids}),item['payload'])
    with pytest.raises(ValueError):probe.validate('{"value":"true","value":"false","evidence_ids":["F1"]}',item['payload'])


def test_no_calls_or_modified_inputs_cannot_pass(tmp_path):
    p=probe.prepare(tmp_path);result=probe.report(tmp_path)
    assert result['recorded']==0 and result['research_screen_met'] is False
    p['items'][0]['reference']['value']='changed';probe.write(tmp_path/'plan.json',p)
    with pytest.raises(ValueError,match='single_condition_plan_changed'):probe.load(tmp_path)


def test_extra_premise_ids_require_review_even_when_every_value_matches(tmp_path):
    from payables_system2.protocol import digest
    plan=probe.prepare(tmp_path);target=tmp_path/'records';target.mkdir()
    for item in plan['items']:
        answer={'value':item['reference']['value'],'evidence_ids':item['reference']['required_evidence_ids']}
        body=probe.request(item['payload'])
        row={'item_id':item['id'],'plan_sha256':plan['plan_sha256'],'request':body,'request_sha256':digest(body),
             'attempts':1,'mode':'bound_predicate','failure_code':None,'answer':answer,'raw_reply':canonical(answer),
             'model_identity':{'provider':'ollama','model':probe.MODEL,'model_digest':plan['model_digest']},
             'response':{'model':probe.MODEL,'done':True,'done_reason':'stop'},'elapsed_seconds':0.1}
        probe.write(target/(item['id']+'.json'),row)
    assert probe.report(tmp_path)['research_screen_met'] is True
    item=next(i for i in plan['items'] if i['name']=='medical_emergency' and i['payload']['predicate']['id']=='M3')
    path=target/(item['id']+'.json');row=__import__('json').loads(path.read_text(encoding='utf8'))
    row['answer']['evidence_ids']=['F1','F2'];row['raw_reply']=canonical(row['answer']);probe.write(path,row)
    result=probe.report(tmp_path)
    assert result['automated_value_id_screen_met'] is True
    assert result['manual_extra_evidence_review_required']==[{'item_id':item['id'],'ids':['F1']}]
    assert result['research_screen_met'] is False
