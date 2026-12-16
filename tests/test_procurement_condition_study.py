"""Lock label separation, missing runs, and immutable study inputs."""
from copy import deepcopy

import pytest

from research_tools import procurement_condition_study as study
from research_tools.procurement_condition_cases import cases
from research_tools import procurement_condition_graph as graph
from tests.test_procurement_condition_graph import assignment
from tests.official_report_receipt import pin_receipt_without_report


class FakeClient:
    def __init__(self,settings):self.settings=settings
    def verify_free(self):return {'provider':'ollama','model':self.settings.model,'model_digest':graph.MODELS[self.settings.model]}
    def close(self):pass


def test_missing_and_tampered_study_cannot_pass(tmp_path,monkeypatch):
    monkeypatch.setattr(graph,'client_for',FakeClient)
    pin_receipt_without_report(monkeypatch)
    plan=study.prepare(tmp_path)
    assert len(plan['cases'])==18 and plan['generation_attempts_planned']==36 and plan['automatic_promotion'] is False
    report=study.report(tmp_path)
    assert all(a['recorded']==0 and a['research_gate_met'] is False for a in report['arms'])
    plan['cases'][0]['reference']['values']['M0']='false'
    study.write(tmp_path/'plan.json',plan)
    with pytest.raises(ValueError,match='condition_plan_changed'):study.load(tmp_path)


def test_state_match_cannot_hide_nondominant_predicate_error():
    row=next(c for c in cases() if c['name']=='medical_emergency');answer=assignment(row)
    answer['atoms']['M2']['value']='true'
    resolved=graph.evaluate(answer,row['payload']);result=study.screen(answer,resolved,row)
    assert result['state_exact'] is True and result['all_atom_values_exact'] is False
    assert result['active_rule_atom_errors']==['M2']


def test_request_contains_no_reference_or_case_label():
    for row in cases():
        for model in graph.MODELS:
            request=graph.request(row['payload'],model)
            assert all(label not in request['messages'][1]['content'] for label in ('reference_states','expected_screen','"reference":'))
            assert request['model']==model and request['think'] is False


@pytest.mark.parametrize('code',['condition_claim_promoted','condition_evidence_id'])
def test_rejected_raw_output_is_retained_without_becoming_a_graph(code):
    row=next(c for c in cases() if c['name']=='medical_claim_only')
    answer=assignment(row);claim=row['payload']['case']['party_claims'][0]
    answer['atoms']['M3']={'value':'true','evidence_ids':[claim['id']]}
    if code=='condition_evidence_id':answer['atoms']['M3']['evidence_ids']=['foreign']
    class Provider(FakeClient):
        def request(self,*args,**kwargs):
            return {'model':self.settings.model,'done':True,'done_reason':'stop','message':{'content':study.canonical(answer)}}
    result=graph.generate(row['payload'],'gemma4:12b-it-q4_K_M',Provider)
    assert result['mode']=='unavailable' and result['answer'] is None and result['failure_code']==code
    assert result['raw_reply']==study.canonical(answer) and result['attempts']==1
