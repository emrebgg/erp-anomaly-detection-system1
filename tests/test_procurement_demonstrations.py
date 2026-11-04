from copy import deepcopy

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from procurement_legal.demonstrations import catalog
from procurement_legal.engine import analyze
from procurement_legal.explanation import payload_for, explain
from procurement_legal.schemas import ReviewRequest
from procurement_legal.service import router


def changed(a, b, path=''):
    if a == b:
        return []
    if isinstance(a, dict) and isinstance(b, dict):
        return [p for k in a.keys() | b.keys() for p in changed(a.get(k), b.get(k), f'{path}.{k}' if path else k)]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [p for i, (x, y) in enumerate(zip(a, b)) for p in changed(x, y, f'{path}[{i}]')]
    return [path]


@pytest.mark.parametrize('index', range(4))
def test_only_declared_single_condition_changes_and_pair_is_repeatable(index):
    data = catalog(); demo = data['items'][index]
    a, b = (v['input'] for v in demo['variants'])
    assert changed(a, b) == [demo['changed_field']]
    assert a['provider'] == b['provider'] == 'template'
    assert a['context']['data_origin'] == b['context']['data_origin'] == 'synthetic_demo'
    assert data['expert_validated'] is data['independent_holdout'] is data['legal_validation'] is data['calls_llm'] is False
    results = [analyze(ReviewRequest.model_validate(v)) for v in (a, b)]
    assert results[0]['engine_sha256'] == results[1]['engine_sha256']
    assert results[0]['case_sha256'] != results[1]['case_sha256']
    assert results[0]['analysis_sha256'] == analyze(ReviewRequest.model_validate(deepcopy(a)))['analysis_sha256']
    for r in results:
        def forbidden(*args, **kwargs): raise AssertionError('demo must not call LLM')
        assert explain(r, 'template', forbidden)['attempts'] == 0
        assert r['included_in_benchmark'] is r['legal_validation'] is False


def results(identity):
    demo = next(d for d in catalog()['items'] if d['id'] == identity)
    return [analyze(ReviewRequest.model_validate(v['input'])) for v in demo['variants']]


def test_missing_receipt_is_not_proof_when_extraction_is_incomplete():
    a, b = results('completeness')
    control = lambda r: next(c for c in r['controls'] if c['id'] == 'acceptance_before_payment')
    assert control(a)['status'] == 'review_candidate'
    assert control(b)['status'] == 'insufficient_evidence'
    assert any('TR-5018-33' in f['source_ids'] for f in payload_for(a)['findings'])
    # A verified norm does not turn incomplete receipt evidence into a verdict.
    from procurement_reasoning.core import floor
    assert all(e['state'] == 'insufficient_basis' for e in floor(b) if e['control'] == 'acceptance_before_payment')


def test_transaction_day_selects_correct_limit_not_audit_day():
    a, b = results('transaction-date')
    assert a['context']['audit_date'] == b['context']['audit_date']
    assert a['threshold_checks'][0]['limit']['amount'] == '800366.00'
    assert b['threshold_checks'][0]['limit']['amount'] == '1021827.00'
    assert a['threshold_checks'][0]['above_limit'] is True
    assert b['threshold_checks'][0]['above_limit'] is False


def test_exempt_scope_suppresses_comparison_without_an_implicit_legal_verdict():
    a, b = results('scope')
    assert a['threshold_checks'][0]['above_limit'] is True
    assert b['threshold_checks'][0]['status'] == 'not_applicable'
    assert b['threshold_checks'][0]['above_limit'] is None
    assert all(f['control'] != 'direct_22d_limit' for f in b['findings'])


def test_medical_metadata_consistency_is_not_legal_approval():
    a, b = results('medical-basis')
    control = lambda r: next(c for c in r['controls'] if c['id'] == 'medical_22f_basis')
    assert control(a)['status'] == 'review_candidate' and control(b)['status'] == 'no_signal'
    assert b['legal_validation'] is False and b['confirmed_violation_count'] is None


def test_demo_api_contains_no_answer_key_and_does_not_run_a_model():
    app = FastAPI(); app.include_router(router)
    response = TestClient(app).get('/api/procurement-legal/demonstrations')
    assert response.status_code == 200 and len(response.json()['items']) == 4
    assert 'expected' not in response.text and 'precision' not in response.text
