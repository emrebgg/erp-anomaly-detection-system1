from copy import deepcopy
import json

import pytest
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_reasoning.core import assemble, default_selection, floor, packet, validate_dossier, validate_selection
from procurement_reasoning.runtime import reason


@pytest.fixture(scope='module')
def cases():
    corpus=Corpus()
    return {e['id']:analyze(ReviewRequest.model_validate(e['payload']),corpus=corpus) for e in examples()['items']}


@pytest.mark.parametrize('name',[e['id'] for e in examples()['items']])
def test_all_existing_control_families_have_traceable_non_final_dossiers(cases,name):
    result=cases[name]; dossier=assemble(result)
    assert validate_dossier(dossier,result)==dossier
    assert len(dossier['entries'])==len(result['findings'])
    assert sum(dossier['coverage'].values())==len(result['findings'])
    assert dossier['legal_validation'] is dossier['semantic_validation'] is False
    assert dossier['confirmed_violation_count'] is None
    for entry,finding in zip(dossier['entries'],result['findings'],strict=True):
        assert [f['id'] for f in entry['facts']]==finding['fact_ids']
        assert {e for f in entry['facts'] for e in f['evidence_ids']}==set(entry['evidence_ids'])
        assert [q['text'] for q in entry['questions']]==finding['missing_information']
        assert [c['text'] for c in entry['counterpoints']]==finding['alternative_explanations']
        for argument in entry['arguments']:
            assert argument['legal_verdict']=='not_determined'
            if argument['state'] in ('context_only','conditional_concern'):
                assert argument['applicability']['temporal_status']=='verified'
                assert argument['source_excerpts']


def test_invoice_identity_stays_context_and_current_budget_basis_is_conditional(cases):
    dossier=assemble(cases['public_signals'])
    assert dossier['entries'][0]['state']=='context_only'
    payload=json.dumps(packet(floor(cases['public_signals'])),ensure_ascii=False)
    assert 'TR-5018-33' in payload
    for entry in dossier['entries']:
        for argument in entry['arguments']:
            if argument['source_id']=='TR-5018-33':
                assert argument['state']=='conditional_concern'
                assert argument['source_excerpts'][0]['id']=='5018-33p1-current'
                assert argument['legal_verdict']=='not_determined'


def test_private_foreign_unknown_and_future_do_not_acquire_public_legal_basis():
    original=next(e['payload'] for e in examples()['items'] if e['id']=='public_signals')
    for changes in [{'country':'foreign'}, {'institution_type':'private_hospital','budget_scope':'exempt','procurement_scope':'exempt'},
                    {'country':'unknown','procurement_scope':'unknown','budget_scope':'unknown'}, {'audit_date':'2027-01-01'}]:
        value=deepcopy(original); value['context'].update(changes)
        if 'audit_date' in changes:
            for table in ('orders','invoices','payments','receipts'):
                for record in value.get(table,[]): record['date']=changes['audit_date']
        result=analyze(ReviewRequest.model_validate(value)); dossier=assemble(result)
        for entry in dossier['entries']:
            for argument in entry['arguments']:
                if argument['source_id']!='TR-213-230' or changes.get('country') in ('foreign','unknown') or 'audit_date' in changes:
                    assert argument['state']=='insufficient_basis'


def test_later_review_date_does_not_rewrite_past_transaction_law():
    value=deepcopy(examples()['items'][0]['payload'])
    value['context']['audit_date']='2027-01-01'
    dossier=assemble(analyze(ReviewRequest.model_validate(value)))
    assert dossier['entries'][0]['state']=='context_only'


def test_computed_price_or_quantity_does_not_force_a_statute(cases):
    entries=assemble(cases['line_signals'])['entries']
    for entry in entries:
        if entry['control'] in ('line_price','line_quantity'):
            assert entry['state']=='no_legal_basis'
            assert 'kendiliğinden kanun ihlali değildir' in entry['unmapped_reason']


def test_model_cannot_invent_source_remove_facts_or_promote_context(cases):
    payload=packet(floor(cases['public_signals'])); selected=default_selection(payload)
    first=selected['selections'][0]
    for field,value in [('argument_ids',['A1:TR-5018-33']),('fact_ids',[]),('stance','confirmed_violation'),
                        ('stance','conditional_concern'),('question_ids',['A9:Q1'])]:
        bad=deepcopy(selected); bad['selections'][0][field]=value
        with pytest.raises(ValueError): validate_selection(bad,payload)
    with pytest.raises(ValueError): validate_selection('{"selections":[],"selections":[]}',payload)
    duplicate=deepcopy(selected); duplicate['selections'].append(deepcopy(first))
    with pytest.raises(ValueError): validate_selection(duplicate,payload)


def test_saved_dossier_binding_rejects_rehashed_altered_reason(cases):
    from payables_system2.protocol import digest
    result=cases['approval_sequence']; dossier=assemble(result)
    dossier['entries'][0]['arguments'][0]['conditional_application']='Kesin ihlal kararı verildi.'
    dossier['rationale_sha256']=digest({k:v for k,v in dossier.items() if k!='rationale_sha256'})
    with pytest.raises(ValueError): validate_dossier(dossier,result)


def test_no_eligible_source_makes_no_model_request(cases):
    data=deepcopy(next(e['payload'] for e in examples()['items'] if e['id']=='public_signals'))
    data['context']['budget_scope']='unknown'
    result=analyze(ReviewRequest.model_validate(data))
    result['findings']=[f for f in result['findings'] if f['control']=='payment_repeat']
    def forbidden(_): raise AssertionError('Model must not be called')
    dossier=reason(result,'ollama',forbidden)
    assert dossier['mode']=='no_eligible_basis' and dossier['attempts']==0


def test_valid_model_selection_and_invalid_output_fallback(cases):
    result=cases['approval_sequence']; payload=packet(floor(result)); closed=[]
    class Fake:
        bad=False
        def __init__(self,settings): pass
        def verify_free(self): return {'model_digest':'a'*64}
        def close(self): closed.append(True)
        def request(self,method,path,**kwargs):
            assert path=='/api/chat'
            assert 'official_texts' in kwargs['json']['messages'][1]['content']
            choice=default_selection(payload)
            if self.bad: choice['selections'][0]['stance']='confirmed_violation'
            return {'done':True,'message':{'content':json.dumps(choice)}}
    dossier=reason(result,'ollama',Fake)
    assert dossier['mode']=='llm_selection' and dossier['attempts']==1
    Fake.bad=True
    fallback=reason(result,'ollama',Fake)
    assert fallback['mode']=='fallback' and fallback['failure_code']=='legal_promotion'
    assert fallback['entries']==assemble(result)['entries'] and len(closed)==2
