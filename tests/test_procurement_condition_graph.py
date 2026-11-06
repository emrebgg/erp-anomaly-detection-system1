"""Test logic/provenance boundaries; these are not independent legal labels."""
from copy import deepcopy
from itertools import product
import json

import pytest

from payables_system2.protocol import canonical
from research_tools import procurement_condition_graph as graph
from research_tools.procurement_condition_cases import cases


@pytest.fixture(scope='module')
def corpus():return {row['name']:row for row in cases()}


def assignment(row):
    # A convenient local record for boundary tests; no entailment claim.
    context=row['payload'];first=context['case']['facts'][0]
    return {'selected_rules':row['reference']['selected_rules'][:],
        'atoms':{key:{'value':value,'evidence_ids':[] if value=='unknown' else [first['id']]}
                 for key,value in row['reference']['values'].items()}}


@pytest.mark.parametrize('left,right',list(product(('true','false','unknown'),repeat=2)))
def test_kleene_logic_does_not_turn_missing_evidence_into_false(left,right):
    values={'x':left,'y':right}
    assert graph.truth(['and','x','y'],values)==('false' if 'false' in (left,right) else 'true' if left==right=='true' else 'unknown')
    assert graph.truth(['or','x','y'],values)==('true' if 'true' in (left,right) else 'false' if left==right=='false' else 'unknown')
    assert graph.truth(['not','x'],values)=={'true':'false','false':'true','unknown':'unknown'}[left]


def test_emergency_or_stocking_conditions_have_distinct_decisive_paths(corpus):
    for name in ('medical_emergency','medical_nonstockable','medical_neither','medical_report'):
        row=corpus[name];result=graph.evaluate(assignment(row),row['payload'])
        assert result['rules'][0]['state']==row['reference']['states']['medical_medicines']
    # Unknown emergency plus economic stocking is still unknown, never false.
    row=corpus['medical_claim_only'];assert graph.evaluate(assignment(row),row['payload'])['rules'][0]['state']=='insufficient_basis'


def test_nonmedicine_22f_branch_is_not_declared_a_violation(corpus):
    row=corpus['medical_other_branch'];out=graph.evaluate(assignment(row),row['payload'])
    assert out['rules'][0]['state']=='out_of_registered_scope'


def test_conflicting_facts_remain_visible_not_silently_resolved(corpus):
    row=corpus['medical_conflict'];answer=assignment(row)
    answer['atoms']['M3']['evidence_ids']=[f['id'] for f in row['payload']['case']['facts'][1:]]
    result=graph.evaluate(answer,row['payload'])['rules'][0]
    assert result['state']=='insufficient_basis' and result['conflicting_atoms']==['M3']


@pytest.mark.parametrize('name', ['annual_with_opinion','annual_below','annual_report','annual_future_intention','annual_opinion_claim_only','split_report','split_purpose','split_separate_needs','split_different_suppliers','split_purpose_claim_only'])
def test_predeclared_reference_is_consistent_with_the_declared_graph(corpus,name):
    row=corpus[name];result=graph.evaluate(assignment(row),row['payload'])
    assert {r['rule_id']:r['state'] for r in result['rules']}==row['reference']['states']


def test_claim_cannot_be_used_for_definite_condition(corpus):
    row=corpus['medical_claim_only'];answer=assignment(row);claim=row['payload']['case']['party_claims'][0]
    answer['atoms']['M3']={'value':'true','evidence_ids':[claim['id']]}
    with pytest.raises(ValueError,match='condition_claim_promoted'):graph.validate(canonical(answer),row['payload'])
    answer['atoms']['M3']['value']='unknown'
    assert graph.validate(canonical(answer),row['payload'])==answer


@pytest.mark.parametrize('mutation',['id','duplicate_evidence','source','registry','foreign_rule','missing_atom','duplicate_key'])
def test_unknown_or_altered_bindings_fail_closed(corpus,mutation):
    row=corpus['medical_neither'];context=deepcopy(row['payload']);answer=assignment(row)
    if mutation=='id':answer['atoms']['M0']['evidence_ids'][0]='foreign'
    if mutation=='duplicate_evidence':answer['atoms']['M0']['evidence_ids']*=2
    if mutation=='source':context['provisions'][0]['excerpts'][0]['text']+=' changed'
    if mutation=='registry':context['condition_registry']['rules'][0]['concern']='M2'
    if mutation=='foreign_rule':answer['atoms']['A0']={'value':'true','evidence_ids':answer['atoms']['M0']['evidence_ids']}
    if mutation=='missing_atom':answer['atoms'].pop('M3')
    raw=canonical(answer)
    if mutation=='duplicate_key':raw=raw[:-1]+',"selected_rules":[]}'
    with pytest.raises(ValueError):graph.validate(raw,context)


def test_exact_premise_id_does_not_establish_the_assigned_polarity(corpus):
    row=corpus['medical_emergency'];answer=assignment(row)
    fact=row['payload']['case']['facts'][1]
    answer['atoms']['M2']={'value':'true','evidence_ids':[fact['id']]}
    # Explicitly document the remaining semantic gap. The external reference
    # screen must catch this inversion; premise ID matching alone cannot do so.
    assert graph.validate(canonical(answer),row['payload'])['atoms']['M2']['value']=='true'
    assert row['reference']['values']['M2']=='false'
    assert graph.evaluate(answer,row['payload'])['semantic_validation'] is False


def test_no_rule_selected_does_not_mean_legal_approval(corpus):
    row=corpus['unrelated_cash_difficulty'];out=graph.evaluate(assignment(row),row['payload'])
    assert out['rules']==[] and out['no_rule_selected'] is True and out['legal_validation'] is False


def test_references_are_not_in_any_request(corpus):
    assert len(corpus)==18
    assert sum(r['origin']=='external_report_projection' for r in corpus.values())==3
    for row in corpus.values():
        request=graph.request(row['payload'],'gemma4:12b-it-q4_K_M')
        assert json.loads(request['messages'][1]['content'])==row['payload']
        assert all(k not in row['payload'] for k in ('reference','expected_screen','states','name'))


def test_source_binding_covers_both_prior_approval_and_same_year(corpus):
    registry=corpus['annual_with_opinion']['payload']['condition_registry']
    a4=next(a for a in registry['atoms'] if a['id']=='A4')
    assert {e['id'] for e in a4['excerpts']}=={'62i-4-2','62i-6-4'}


def test_original_full_premise_text_is_resolved_by_application(corpus):
    row=corpus['medical_emergency'];answer=assignment(row)
    resolved=graph.evaluate(answer,row['payload'])
    predicate=resolved['rules'][0]['predicates'][0]
    assert predicate['resolved_evidence'][0]=={**row['payload']['case']['facts'][0],'kind':'facts'}
    assert resolved['model_quote_generation'] is False
