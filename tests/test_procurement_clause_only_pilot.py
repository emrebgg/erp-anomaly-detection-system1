"""Input/protocol locks, not semantic or legal acceptance tests."""
import json

import pytest

from research_tools import procurement_clause_only_pilot as pilot


@pytest.fixture(scope='module')
def cases():return pilot.contexts()


def test_clause_input_withholds_ready_applications_but_keeps_actual_app_scope(cases):
    for case in cases:
        context=case['context'];value=pilot.projection(context)
        assert value['facts']==context['facts'] and value['questions']==context['questions']
        assert value['counterpoints']==context['counterpoints']
        assert value['source']['official_texts']==context['arguments'][0]['official_texts']
        assert value['source']['state']==context['state']
        assert value['legal_verdict_allowed'] is False
        encoded=json.dumps(value)
        assert all(k not in encoded for k in ('conditional_application','norm_paraphrase','rule_connection'))


def test_only_context_and_prompt_change_between_configurations(cases):
    for case in cases:
        current=pilot.request(case['context'],'current');clause=pilot.request(case['context'],'clause_only')
        assert {k:v for k,v in current.items() if k!='messages'}=={k:v for k,v in clause.items() if k!='messages'}
        assert current['messages']!=clause['messages']
        assert 'conditional_application' in current['messages'][1]['content']
        assert 'conditional_application' not in clause['messages'][1]['content']


def test_plan_has_12_unique_trials_and_missing_outputs_do_not_pass(tmp_path,monkeypatch,cases):
    monkeypatch.setattr(pilot,'contexts',lambda:cases)
    plan=pilot.prepare(tmp_path)
    assert len(plan['schedule'])==12 and len({(s['case_id'],s['arm']) for s in plan['schedule']})==12
    assert plan['retries']==0 and plan['automatic_promotion'] is False
    assert all(a['recorded']==a['attempts']==a['bound_drafts']==0 for a in pilot.report(tmp_path)['arms'])
    plan['schedule'][0]['request']['messages'][1]['content']='tampered'
    pilot.write(tmp_path/'plan.json',plan)
    with pytest.raises(ValueError,match='clause_pilot_integrity'):pilot.load(tmp_path)
