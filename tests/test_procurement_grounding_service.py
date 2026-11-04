from fastapi import FastAPI
from fastapi.testclient import TestClient

from procurement_grounding.service import router
from procurement_grounding.study_data import case
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_legal.service import _llm_lock


def client(tmp_path):
    app = FastAPI(); app.include_router(router(tmp_path))
    return TestClient(app)


def request(variant='approval_missing'):
    body = case(variant, 6)[0]
    analysis = analyze(ReviewRequest.model_validate(body))
    return {'input': body, 'expected_analysis_sha256': analysis['analysis_sha256']}


def test_explicit_template_explanation_is_stateless_and_matches_current_review(tmp_path):
    c = client(tmp_path); body = request()
    response = c.post('/api/procurement-grounding/explain', json=body)
    assert response.status_code == 200
    value = response.json()
    assert value['analysis_sha256'] == body['expected_analysis_sha256']
    assert value['attempts'] == 0 and value['mode'] == 'evidence_template'
    assert value['bounded_predicate_validation'] is True
    assert value['semantic_validation'] is value['legal_validation'] is False
    assert 'piyasa araştırması referansı mevcut' in value['claims'][0]['statement']
    assert list(tmp_path.iterdir()) == []


def test_old_review_mismatch_rejected_before_model_and_bad_fields_rejected(tmp_path):
    c = client(tmp_path); body = request()
    body['expected_analysis_sha256'] = '0'*64
    body['input']['provider'] = 'ollama'
    assert c.post('/api/procurement-grounding/explain', json=body).status_code == 409
    body = request(); body['legal_validation'] = True
    assert c.post('/api/procurement-grounding/explain', json=body).status_code == 422


def test_shared_model_lock_returns_429_without_generation(tmp_path):
    c = client(tmp_path); body = request(); body['input']['provider'] = 'ollama'
    assert _llm_lock.acquire(blocking=False)
    try:
        assert c.post('/api/procurement-grounding/explain', json=body).status_code == 429
    finally:
        _llm_lock.release()


def test_no_published_experiment_does_not_expose_stale_or_unverified_scores(tmp_path):
    c = client(tmp_path)
    assert c.get('/api/procurement-grounding/study').status_code == 503
    assert c.get('/api/procurement-grounding/study/report').status_code == 503


def test_invalid_model_transfer_not_accepted_as_header_evidence(tmp_path):
    c = client(tmp_path); body = request()
    body['input']['model_case'] = {'cohort': 'synb2b_2026103731', 'identity': 'example'}
    assert c.post('/api/procurement-grounding/explain', json=body).status_code == 422


def test_research_and_explanation_blocked_in_review_only_mode(tmp_path):
    from ledger_api.review_mode import ReviewOnlyGuard
    app = FastAPI(); app.add_middleware(ReviewOnlyGuard, enabled=True); app.include_router(router(tmp_path))
    c = TestClient(app)
    assert c.get('/api/procurement-grounding/study').status_code == 403
    assert c.post('/api/procurement-grounding/explain', json=request()).status_code == 403


def test_published_research_is_verified_read_only_and_has_no_expert_claim():
    from procurement_llm_study.core import ROOT
    c = client(ROOT)
    response = c.get('/api/procurement-grounding/study')
    assert response.status_code == 200
    r = response.json()
    assert r['actual_attempts'] == 126 and r['unique_requests'] == 126
    assert r['cases'] == 60 and r['deduplicated_reuses'] == 24
    assert r['arms']['schema_base']['contract_pass_unique'] == 43
    assert r['arms']['schema_typed']['contract_pass_unique'] == 37
    assert r['expert_validated'] is False and r['legal_accuracy'] is r['semantic_accuracy'] is None
    assert c.post('/api/procurement-grounding/study', json={}).status_code == 405
