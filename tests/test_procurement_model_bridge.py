from copy import deepcopy
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from procurement_legal.engine import analyze
from procurement_legal.explanation import payload_for
from procurement_legal.model_bridge import attach, transfer
from procurement_legal.schemas import ModelCase, ReviewRequest
from procurement_legal.service import router


def packet():
    return {'version': 'payables_model_v3', 'packet_id': 'a' * 64,
            'provenance': {'synthetic': True, 'model_sha256': 'b' * 64, 'prediction_lock_sha256': 'c' * 64},
            'system1': {'predicted_class': 'payment_balance', 'target_score': .8, 'threshold': .4, 'target_alarm': True},
            'records': [{'table': 'payment_allocations', 'record_id': 'allocation', 'role': 'primary',
                         'fields': {'invoice_id': 'SECRET-INVOICE', 'payment_id': 'p', 'allocated_amount': 50,
                                    'allocation_date': '2026-01-02'}}]}


def case():
    return ModelCase(cohort='finrca_2026103741', identity='primary')


def test_transfer_does_not_invent_erp_fields_or_country():
    body = transfer(packet(), case())
    assert body['context']['country'] == body['context']['institution_type'] == 'unknown'
    assert all(body[t] == [] for t in ('invoices', 'payments', 'orders', 'receipts'))
    assert body['context']['audit_date'] == '2026-01-02'
    assert body['payments_complete'] is False


def test_model_alarm_preserved_and_raw_ids_not_sent_to_llm():
    p = packet(); before = deepcopy(p)
    body = ReviewRequest.model_validate(transfer(p, case()))
    result = analyze(body); old_hash = result['analysis_sha256']
    attach(result, p, body.context.audit_date)
    assert p == before
    assert result['model_review']['system1'] == p['system1']
    assert result['model_review']['classification_promoted'] is False
    assert result['analysis_sha256'] != old_hash
    assert result['findings'][-1]['legal_references'] == []
    assert result['evidence'][-1]['record']['allocated_amount'] == 50
    assert 'SECRET-INVOICE' not in str(payload_for(result))
    assert result['real_precision'] is None and result['legal_validation'] is False


def test_future_model_record_rejected():
    result = analyze(ReviewRequest.model_validate(transfer(packet(), case())))
    with pytest.raises(ValueError):
        attach(result, packet(), date(2026, 1, 1))


def test_synb2b_timestamp_contract_is_epoch_seconds_not_milliseconds():
    p = packet()
    p['records'] = [{'table': 'transactions', 'record_id': 't', 'role': 'primary', 'fields': {'timestamp': 1735689600}}]
    assert transfer(p, ModelCase(cohort='synb2b_2026103731', identity='t'))['context']['audit_date'] == '2025-01-01'
    p['records'][0]['fields']['timestamp'] *= 1000
    with pytest.raises(ValueError): transfer(p, case())


def test_unknown_numeric_date_unit_is_rejected_and_due_date_is_not_a_future_event():
    p = packet(); p['records'][0]['fields']['allocation_date'] = 1735689600
    with pytest.raises(ValueError): transfer(p, case())
    p = packet(); p['records'][0]['fields']['due_date'] = '2027-01-01'
    assert transfer(p, case())['context']['audit_date'] == '2026-01-02'


def test_review_refetches_server_packet_and_rejects_client_score(monkeypatch, tmp_path):
    import procurement_legal.service as api
    app = FastAPI(); app.state.workspace = SimpleNamespace(root=tmp_path); app.include_router(router)
    calls = []
    monkeypatch.setattr(api, 'load_packet', lambda root, ref: (calls.append((root, ref.identity)) or packet()))
    client = TestClient(app)
    body = client.get('/api/procurement-legal/model-transfer/finrca_2026103741/primary').json()['input']
    body['context']['data_origin'] = 'user_supplied'
    value = client.post('/api/procurement-legal/review', json=body)
    assert value.status_code == 200
    assert len(calls) == 2 and value.json()['context']['data_origin'] == 'synthetic_model_evidence'
    body['model_case']['target_score'] = 1
    assert client.post('/api/procurement-legal/review', json=body).status_code == 422


def test_model_abstention_is_insufficient_not_no_signal_or_legal_candidate():
    p = packet(); p['system1'].update(predicted_class='insufficient_evidence', target_alarm=False)
    body = ReviewRequest.model_validate(transfer(p, case())); result = analyze(body)
    attach(result, p, body.context.audit_date)
    c = next(c for c in result['controls'] if c['id'] == 'model_alarm')
    assert (c['status'], c['evaluated'], c['excluded']) == ('insufficient_evidence', 0, 1)
    finding = result['findings'][-1]
    assert finding['status'] == 'insufficient_evidence' and finding['legal_references'] == []
    assert result['model_review']['decision_status'] == 'insufficient_evidence'
    assert result['model_review']['system1']['target_alarm'] is False


@pytest.mark.parametrize('label', ['normal', 'outside'])
def test_non_alarm_records_preserve_accessible_raw_evidence_and_status(label):
    p = packet(); p['system1'].update(predicted_class=label, target_score=.2, target_alarm=False)
    body = ReviewRequest.model_validate(transfer(p, case())); result = analyze(body)
    attach(result, p, body.context.audit_date)
    assert result['model_review']['decision_status'] == 'no_signal'
    assert not any(f['control'] == 'model_alarm' for f in result['findings'])
    assert result['evidence'][-1]['source_record']['id'] == 'allocation'
    assert result['evidence'][-1]['source_record']['fields']['allocated_amount'] == 50
    assert result['evidence'][-1]['record']['allocated_amount'] == 50


@pytest.mark.parametrize('patch', [
    {'predicted_class':'new_class'}, {'target_score': True}, {'threshold': float('nan')},
    {'predicted_class':'normal'}, {'target_alarm':False}, {'target_score':.1},
    {'predicted_class':'normal', 'target_alarm':False},
])
def test_inconsistent_model_decisions_are_rejected(patch):
    p=packet(); p['system1'].update(patch)
    with pytest.raises(ValueError): transfer(p, case())


@pytest.mark.parametrize('text', ['2026-01-02garbage', '2026-01-02T12:00:00invalid', '2026-01-02T99:99:99'])
def test_invalid_suffix_or_time_is_not_silently_truncated(text):
    p=packet(); p['records'][0]['fields']['allocation_date']=text
    with pytest.raises(ValueError): transfer(p, case())


@pytest.mark.parametrize('text', ['2026-01-02', '2026-01-02T23:30:00Z', '2026-01-02 12:30:00', '2026-01-02T23:30:00-02:00'])
def test_supported_source_dates_preserve_reported_calendar_day(text):
    p=packet(); p['records'][0]['fields']['allocation_date']=text
    assert transfer(p, case())['context']['audit_date']=='2026-01-02'


def test_candidates_are_not_cited_as_direct_support_and_truncation_is_preserved():
    p=packet(); p['records'].append({**p['records'][0], 'record_id':'context', 'role':'operational_link_or_candidate'})
    p['retrieval']={'truncated':[{'table':'invoices','available':80,'returned':30}]}
    body=ReviewRequest.model_validate(transfer(p,case())); result=analyze(body); attach(result,p,body.context.audit_date)
    assert all(f['evidence_ids']==['M1'] for f in result['facts'])
    assert result['model_review']['primary_record_count']==1 and result['model_review']['record_count']==2
    assert result['model_review']['retrieval_truncated']==p['retrieval']['truncated']
    result['model_review']['retrieval_truncated'].clear()
    assert p['retrieval']['truncated']


def test_source_identity_does_not_get_overwritten_by_original_field_names():
    p=packet(); p['records'][0]['fields'].update(id='raw-id',source_table='raw-field',role='raw-role')
    body=ReviewRequest.model_validate(transfer(p,case())); result=analyze(body); attach(result,p,body.context.audit_date)
    source=result['evidence'][-1]['source_record']
    assert (source['id'],source['table'],source['role'])==('allocation','payment_allocations','primary')
    assert source['fields']['id']=='raw-id' and source['fields']['role']=='raw-role'


def test_analysis_identity_changes_with_implementation_but_case_identity_does_not(monkeypatch):
    import procurement_legal.engine as engine
    body=ReviewRequest.model_validate(transfer(packet(),case()))
    first=analyze(body)
    monkeypatch.setattr(engine,'engine_fingerprint',lambda:'0'*64)
    second=analyze(body)
    assert first['case_sha256']==second['case_sha256']
    assert first['analysis_sha256']!=second['analysis_sha256']
    assert second['engine_sha256']=='0'*64
