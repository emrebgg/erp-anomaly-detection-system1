from copy import deepcopy
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from finrca_benchmark.core import read,write_once
from repeat_specialist import service,core
from repeat_specialist.presentation import budget_views

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def published_report(): return read(ROOT/'docs/benchmarks'/core.VERSION/'report.json')


@pytest.fixture
def api(tmp_path,monkeypatch,published_report):
    write_once(tmp_path/'docs/benchmarks'/core.VERSION/'report.json',published_report)
    # Route behavior uses checked-in frozen metadata; it does not need weights.
    write_once(tmp_path/'outputs'/core.VERSION/'freeze.json',read(ROOT/'docs/benchmarks'/core.VERSION/'freeze.json'))
    monkeypatch.setattr(service,'verify',lambda root:None)
    app=FastAPI(); app.include_router(service.router(tmp_path)); return TestClient(app)


def test_review_budget_precision_keeps_the_workload_visible(published_report):
    results=budget_views(published_report)
    for profile in core.PROFILES:
        for point in results[profile]:
            assert point['precision']==pytest.approx(point['recall']*.003/point['share'])
            assert point['reviewed_per_world']==(500 if point['share']==.01 else 2500)
    assert results['multiclass_catboost'][0]['precision']<.31


def test_budget_metrics_do_not_invent_fractional_case_counts(published_report):
    bad=deepcopy(published_report)
    bad['worlds'][0]['methods']['binary_catboost_11']['capacities'][0]['repeat_recall']=.12345
    with pytest.raises(ValueError,match='budget_count_mismatch'): budget_views(bad)


def test_api_presents_failed_acceptance_and_no_feasible_new_models(api):
    response=api.get('/api/repeat-specialist/summary')
    assert response.status_code==200
    data=response.json()
    assert data['new_models']==6 and data['reused_models']==9 and data['unique_test_rows']==250000
    assert data['new_feasible_models']==0 and data['acceptance']['met'] is False
    assert data['acceptance']['production_promoted'] is data['expert_validated'] is data['legal_validation'] is False


def test_download_and_routes_never_train_a_model(api):
    response=api.get('/api/repeat-specialist/report')
    assert response.status_code==200 and 'attachment' in response.headers['content-disposition']
    assert api.post('/api/repeat-specialist/summary').status_code==405
    assert api.post('/api/repeat-specialist/train').status_code==404


def test_integrity_failure_returns_503_without_path_leaks(api,monkeypatch):
    def reject(root): raise ValueError('private/path/changed.cbm')
    monkeypatch.setattr(service,'verify',reject)
    for route in ('summary','report'):
        response=api.get('/api/repeat-specialist/'+route)
        assert response.status_code==503 and 'private' not in response.text


@pytest.mark.parametrize('field',['expert_validated','legal_validation','real_hospital_validated'])
def test_false_validation_claim_is_not_served(api,monkeypatch,published_report,field):
    bad=deepcopy(published_report); bad[field]=True
    original_read=service.read
    monkeypatch.setattr(service,'read',lambda p:bad if Path(p).name=='report.json' else original_read(p))
    assert api.get('/api/repeat-specialist/summary').status_code==503


def test_real_publication_verifies_without_refitting():
    if not (ROOT/'outputs'/core.VERSION).exists():
        pytest.skip('Full local repeat experiment and fitted weights not installed')
    data=service.summary(ROOT)
    assert data['unique_repeat_cases']==750 and data['new_feasible_models']==0


def test_main_app_registers_read_only_endpoint_and_research_is_hidden_in_review_mode(tmp_path,monkeypatch):
    from ledger_api.main import create_app
    monkeypatch.setenv('EXPERT_REVIEW_ONLY','1')
    with TestClient(create_app(tmp_path)) as api:
        response=api.get('/api/repeat-specialist/summary')
        assert response.status_code in (403,404)
