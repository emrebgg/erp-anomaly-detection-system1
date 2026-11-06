from copy import deepcopy
from datetime import date

import pytest

from payables_system2.protocol import digest
from procurement_legal.schemas import ReviewRequest
from procurement_process.core import analyze, traces, rule_findings, validate_review
from procurement_process.schemas import ProcessOptions
from procurement_process.examples import demo


def inputs():
    data=demo()
    return ReviewRequest.model_validate(data['target']),ProcessOptions.model_validate(data['options'])


def test_learning_mining_and_trace_provenance_share_actual_order_records():
    target, options=inputs(); out=analyze(target,options,'a'*64)
    assert len(out['processes'])==2
    assert out['learning']['models'][0]['state']=='fitted'
    assert len(out['learning']['models'][0]['train_process_ids'])==30
    assert len(out['learning']['models'][0]['calibration_process_ids'])==20
    slow='process:CURRENT-SLOW-REPEAT'
    assert any(f['process_id']==slow and f['origin']=='machine_learning' for f in out['findings'])
    assert any(f['process_id']==slow and f['origin']=='process_mining' for f in out['findings'])
    assert not any(f['process_id']=='process:CURRENT-ORDINARY' for f in out['findings'])
    for row in out['processes']:
        ids={e['id'] for e in row['events']}
        assert all(set(f['event_ids'])<=ids for f in out['findings'] if f['process_id']==row['id'])
    assert out['real_precision'] is out['real_recall'] is None
    assert out['statistical_threshold_is_legal_deadline'] is False
    assert validate_review(out,target.model_dump(mode='json'),'a'*64)==out


def test_scoring_other_target_does_not_refit_reference_or_threshold():
    target, options=inputs(); first=analyze(target,options,'a'*64)
    data=target.model_dump(mode='json')
    for row in data['payments']:
        if 'SLOW' in row['id']: row['date']='2026-10-31'
    second=analyze(ReviewRequest.model_validate(data),options,'b'*64)
    assert first['learning']['models']==second['learning']['models']


def test_workflow_rule_flags_are_not_learning_features_or_targets():
    target,options=inputs(); first=analyze(target,options,'a'*64)
    options.order_before_invoice=False;options.acceptance_before_settlement=False;options.invoice_before_settlement=False
    second=analyze(target,options,'a'*64)
    assert first['learning']['models']==second['learning']['models']
    assert first['learning']['scores']==second['learning']['scores']


def test_record_order_has_no_effect_and_same_day_never_implies_sequence():
    target, options=inputs()
    data=target.model_dump(mode='json')
    for name in ('orders','invoices','payments','receipts'): data[name].reverse()
    assert traces(target)==traces(ReviewRequest.model_validate(data))
    data=demo()['target']; data['invoices'][0]['date']=data['orders'][0]['date']
    rows,_=traces(ReviewRequest.model_validate(data))
    findings=rule_findings(rows,ProcessOptions(order_before_invoice=True))
    assert any(f['reason']=='same_day_order_unknown' and f['status']=='insufficient_evidence' for f in findings)


def test_multiple_acceptances_and_payments_are_not_declared_fully_ordered():
    target,_=inputs(); rows,_=traces(target)
    findings=rule_findings(rows,ProcessOptions(acceptance_before_settlement=True))
    assert any(f['process_id']=='process:CURRENT-SLOW-REPEAT' and f['reason']=='multiple_events_need_document_matching'
               and f['status']=='insufficient_evidence' for f in findings)


def test_duplicate_local_ids_rejected_even_if_buyers_differ():
    from pydantic import ValidationError
    target,_=inputs(); data=target.model_dump(mode='json')
    copy=deepcopy(data['orders'][0]);copy['buyer_id']='OTHER';data['orders'].append(copy)
    with pytest.raises(ValidationError): ReviewRequest.model_validate(data)


def test_no_reference_does_not_claim_model_normality():
    target,_=inputs(); out=analyze(target,ProcessOptions(),'a'*64)
    assert out['learning']['status']=='not_requested' and not out['learning']['scores']
    assert out['processes'][1]['activity_counts']['invoice']==5
    assert not out['findings']


def test_wait_mining_is_independent_of_insufficient_if_training_sample():
    target,options=inputs()
    data=options.model_dump(mode='json')
    for table in ('orders','invoices','payments','receipts'):
        data['reference'][table]=[r for r in data['reference'][table] if r['id'].startswith('CAL')]
    out=analyze(target,ProcessOptions.model_validate(data),'a'*64)
    assert out['learning']['models'][0]['state']=='insufficient_reference'
    assert any(f['origin']=='process_mining' for f in out['findings'])
    assert not any(f['origin']=='machine_learning' for f in out['findings'])


def test_unavailable_model_record_keeps_its_non_success_state_after_library_is_available():
    target,options=inputs(); out=analyze(target,options,'a'*64,model_runtime='unavailable')
    assert out['learning']['status']=='model_library_unavailable' and not out['learning']['scores']
    assert any(f['origin']=='process_mining' for f in out['findings'])
    assert validate_review(out,target.model_dump(mode='json'),'a'*64)==out


@pytest.mark.parametrize('field',['receipts_complete','payments_complete'])
def test_incomplete_target_is_not_scored_like_a_closed_trace(field):
    target,options=inputs(); data=target.model_dump(mode='json'); data[field]=False
    out=analyze(ReviewRequest.model_validate(data),options,'a'*64)
    assert out['learning']['scores']==[]
    assert all('incomplete_history' in r['model_exclusions'] for r in out['processes'])


def test_advance_and_reversal_not_treated_as_settlement_history():
    target,options=inputs(); data=target.model_dump(mode='json'); data['payments'][0]['kind']='advance'
    out=analyze(ReviewRequest.model_validate(data),options,'a'*64)
    normal=next(r for r in out['processes'] if r['order_id']=='CURRENT-ORDINARY')
    assert 'complex_or_reversed_trace' in normal['model_exclusions']
    assert not any(s['process_id']==normal['id'] for s in out['learning']['scores'])


@pytest.mark.parametrize(('field','value'),[('data_origin','user_supplied'),('country','foreign'),('institution_type','private_hospital')])
def test_reference_context_cannot_silently_cross_origins_or_institutions(field,value):
    target,options=inputs(); options.reference.context.__dict__[field]=value
    with pytest.raises(ValueError,match='reference_context_mismatch'): analyze(target,options,'a'*64)


def test_future_reference_and_same_order_identity_rejected():
    target,options=inputs(); options.reference.orders[0].__dict__['date']=date(2026,10,30)
    with pytest.raises(ValueError,match='reference_overlaps_review_period'): analyze(target,options,'a'*64)
    target,options=inputs(); options.reference.orders[0].__dict__['id']=target.orders[0].id
    with pytest.raises(ValueError,match='reference_order_identity_overlap'): analyze(target,options,'a'*64)


def test_same_invoice_family_purged_across_calibration_and_training():
    target,options=inputs()
    training=options.reference.invoices[0]
    calibration=next(i for i in options.reference.invoices if i.id.startswith('CAL'))
    calibration.__dict__['invoice_no']=training.invoice_no
    out=analyze(target,options,'a'*64)
    assert len([r for r in out['learning']['purged_processes'] if r['reason']=='invoice_identity_crosses_partitions'])==2


def test_repeated_document_family_cannot_inflate_training_process_count():
    target,options=inputs()
    training=[i for i in options.reference.invoices if i.id.startswith('TRAIN') and i.id.endswith('INV-0')][:20]
    for invoice in training: invoice.__dict__['invoice_no']='SAME-PHYSICAL-BILL'
    out=analyze(target,options,'a'*64)
    assert len([p for p in out['learning']['purged_processes'] if p['reason']=='invoice_identity_shared_by_processes'])==20
    assert out['learning']['models'][0]['state']=='insufficient_reference'


def test_rehashing_modified_score_or_event_still_fails_recomputation():
    target,options=inputs(); out=analyze(target,options,'a'*64)
    for field in ('score','event'):
        changed=deepcopy(out)
        if field=='score': changed['learning']['scores'][0]['score']=1
        else: changed['processes'][0]['events'][0]['date']='1900-01-01'
        changed['review_sha256']=digest({k:v for k,v in changed.items() if k!='review_sha256'})
        with pytest.raises(ValueError,match='process_review_changed'): validate_review(changed,target.model_dump(mode='json'),'a'*64)


def test_unknown_links_not_guessed_and_missing_stage_needs_complete_history():
    target,_=inputs(); data=target.model_dump(mode='json')
    data['invoices'][0]['order_id']='MISSING'
    rows,unlinked=traces(ReviewRequest.model_validate(data))
    assert 'current:invoices:CURRENT-ORDINARY-INV-0' in unlinked
    assert 'current:payments:CURRENT-ORDINARY-P-0-0' in unlinked
    data=demo()['target']; data['receipts']=[]; data['receipts_complete']=False
    rows,_=traces(ReviewRequest.model_validate(data)); options=ProcessOptions(acceptance_before_settlement=True)
    assert all(f['status']=='insufficient_evidence' for f in rule_findings(rows,options))
    data['receipts_complete']=True; rows,_=traces(ReviewRequest.model_validate(data))
    assert any(f['reason']=='missing_stage_in_declared_complete_history' for f in rule_findings(rows,options))
