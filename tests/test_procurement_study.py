from copy import deepcopy
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from procurement_legal import study, evaluation_release
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.explanation import explain, payload_for
from procurement_legal.schemas import ReviewRequest
from procurement_legal.service import router
from research_tools import procurement_study as runner
from research_tools.procurement_study_data import generate


def test_construction_groups_and_answer_key_do_not_leak_into_inputs():
    inputs, answers = generate()
    assert len(inputs['items']) == len(answers['items']) == 720
    assert len({r['group_id'] for r in inputs['items']}) == 200
    assert len({r['family'] for r in inputs['items']}) == 10
    assert inputs['expert_validated'] is inputs['independent_holdout'] is False
    corpus = Corpus()
    for item in inputs['items'][::20]:
        body = ReviewRequest.model_validate(item['input'])
        raw = json.dumps(payload_for(analyze(body, corpus=corpus)))
        assert item['id'] not in raw and item['group_id'] not in raw
        assert all(k not in raw for k in ('expected', 'permitted_sources', 'label_origin'))


def test_generation_is_deterministic_and_schema_valid_for_every_case():
    assert generate() == generate()
    inputs, _ = generate()
    for r in inputs['items']: ReviewRequest.model_validate(r['input'])
    for bad in (True, 0, -1, 101, '20'):
        with pytest.raises(ValueError): generate(bad)


def test_abstentions_count_as_missed_candidates_when_expected_positive():
    report = runner.measure([
        {'expected': 'review_candidate', 'actual': 'insufficient_evidence'},
        {'expected': 'no_signal', 'actual': 'review_candidate'},
        {'expected': 'insufficient_evidence', 'actual': 'insufficient_evidence'},
    ])
    assert report['false_negative'] == report['false_positive'] == 1
    assert report['abstained'] == 2 and report['passed'] == 1
    assert report['recall'] == report['precision'] == 0
    assert report['decisive_coverage'] == pytest.approx(1/3)
    assert runner.measure([])['precision'] is None


@pytest.fixture
def prepared(tmp_path):
    inputs, answers = generate(1)
    runner.write(tmp_path/'inputs.json', inputs); runner.write(tmp_path/'answers.json', answers)
    return tmp_path


def test_historical_labels_are_preserved_and_budget_policy_change_is_visible(prepared):
    report = runner.run_controls(prepared)
    assert report['operational']['passed'] == report['cases'] == 36
    assert report['invariance']['passed'] == 36
    # V1 labels exclude the then-unverified 5018 source. Do not silently rewrite
    # those labels to make the new source edition appear to reproduce old scores.
    assert report['source_policy']['passed'] == 30
    changed = [r for r in report['source_outcomes'] if not r['passed']]
    assert len(changed) == 6
    assert all(set(r['actual']) == set(r['expected']) | {'TR-5018-33', 'TR-5018-71'} for r in changed)
    assert report['expert_validated'] is False and report['legal_accuracy'] is None


def test_corrupted_answers_are_not_adopted_or_regenerated(prepared):
    p = prepared/'answers.json'; data = json.loads(p.read_text(encoding='utf-8'))
    data['items'][0]['expected'] = 'no_signal'; runner.write(p, data)
    with pytest.raises(ValueError, match='construction'): runner.read_data(prepared)


def test_verified_snapshot_reuse_preserves_exact_results_and_does_not_mutate_corpus():
    corpus = Corpus(); before = deepcopy(corpus.data)
    item = generate(1)[0]['items'][0]; body = ReviewRequest.model_validate(item['input'])
    assert analyze(body) == analyze(body, corpus=corpus)
    assert corpus.data == before


def test_llm_selection_is_declared_and_has_no_answer_key():
    inputs, _ = generate(); selected = runner.selected_llm_cases(inputs)
    assert len(selected) == 12
    assert len({r['family'] for r in selected}) == 10
    assert all(r['group_id'].endswith('-000') for r in selected)
    assert any(r['variant'] == 'different_supplier' for r in selected)
    assert 'expected' not in json.dumps(selected)


def test_unexecuted_llm_run_does_not_fabricate_success(prepared):
    report = runner.run_llm(prepared, False)
    assert report['executed'] is False
    assert report['attempts'] == report['accepted'] == report['fallback'] == 0
    assert report['latency']['median_seconds'] is None and report['items'] == []
    assert report['expert_scored'] is False and report['legal_accuracy'] is None


@pytest.fixture
def published(prepared, monkeypatch):
    runner.run_controls(prepared); runner.run_llm(prepared); runner.publish(prepared)
    monkeypatch.setattr(evaluation_release, 'STUDY_RELEASE_SHA256', study.sha((prepared/'release.json').read_bytes()), raising=False)
    monkeypatch.setattr(study, 'DIRECTORY', prepared)
    return prepared


def test_published_report_downloads_are_verified_and_read_only(published):
    app = FastAPI(); app.include_router(router); api = TestClient(app)
    response = api.get('/api/procurement-legal/study')
    assert response.status_code == 200 and response.json()['cases'] == 36
    for kind in ('inputs', 'answers', 'controls', 'llm'):
        response = api.get('/api/procurement-legal/study/files/'+kind)
        assert response.status_code == 200 and 'attachment' in response.headers['content-disposition']
    assert api.get('/api/procurement-legal/study/files/unknown').status_code == 422


@pytest.mark.parametrize('filename', ['inputs.json', 'answers.json', 'controls.json', 'llm.json', 'release.json'])
def test_modified_artifact_cannot_be_presented_as_verified(published, filename):
    p = published/filename; p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError, match='hash_mismatch'): study.verified_bundle()
    app = FastAPI(); app.include_router(router)
    assert TestClient(app).get('/api/procurement-legal/study').status_code == 503


def test_code_change_rejects_old_study(published, monkeypatch):
    monkeypatch.setattr(study, 'engine_fingerprint', lambda: '0'*64)
    with pytest.raises(ValueError, match='stale'): study.verified_bundle()


def test_partial_llm_run_cannot_be_published(published):
    p = published/'llm.json'; data = json.loads(p.read_text(encoding='utf-8'))
    data['executed'] = True; data['items'] = []; runner.write(p, data)
    with pytest.raises(ValueError, match='partial'): runner.publish(published)


def test_telemetry_keeps_real_model_identity_and_counts_for_success_and_failure():
    result = analyze(ReviewRequest.model_validate(generate(1)[0]['items'][0]['input']))
    payload = payload_for(result); closed = []
    class Client:
        bad = False
        def __init__(self, settings): pass
        def verify_free(self): return {'model_digest': 'a'*64}
        def request(self, *args, **kwargs):
            claims = [{'finding_id': f['id'], 'statement': 'Belgeler karşılaştırılmalı; alternatif açıklamalar incelenmeli.',
                       'fact_ids': f['fact_ids'], 'source_ids': f['source_ids']} for f in payload['findings']]
            if self.bad: claims[0]['statement'] = 'İşlem kesin bir ihlal oluşturur.'
            return {'done': True, 'done_reason': 'stop', 'prompt_eval_count': 1500, 'eval_count': 100,
                    'message': {'content': json.dumps({'claims': claims})}}
        def close(self): closed.append(True)
    good = explain(result, 'ollama', Client); Client.bad = True; bad = explain(result, 'ollama', Client)
    assert good['mode'] == 'llm_draft' and bad['mode'] == 'template_fallback'
    for answer in (good, bad):
        assert answer['attempts'] == 1 and answer['legal_validation'] is False
        assert answer['telemetry']['model_digest'] == 'a'*64
        assert answer['telemetry']['input_tokens'] == 1500 and answer['telemetry']['output_tokens'] == 100
        assert answer['telemetry']['elapsed_seconds'] >= 0
    assert closed == [True, True]
