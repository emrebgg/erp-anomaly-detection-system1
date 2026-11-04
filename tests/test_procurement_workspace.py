from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from procurement_legal import model_inventory as inventory, model_browser
from procurement_legal.service import router


def report(version):
    metric = {'target_precision': .8, 'target_recall': .6, 'average_precision': .7}
    nested = {'synb2b': metric, 'finrca': metric}
    return {'version': version, 'synthetic': True, 'promoted': False, 'legal_validation': False,
        'real_company_validated': False, 'selected_profile': 'rhythm_catboost',
        'profiles': {'rhythm_catboost': metric if version.endswith('v3') else nested, 'retained_v2': metric},
        'worlds': [{'kind': 'synb2b', 'seed': 1, 'records': 100}, {'kind': 'finrca', 'seed': 2, 'records': 10}],
        'unique_test_records': 110, 'acceptance_met': False, 'display_seed': 11, 'prediction_lock_sha256': 'a'*64}


@pytest.fixture
def published(tmp_path, monkeypatch):
    reports = {}
    versions = [v for v, _ in inventory.VERSIONS]
    for version in versions:
        p = tmp_path/'docs/benchmarks'/version/'report.json'; p.parent.mkdir(parents=True)
        reports[version] = report(version); p.write_text(json.dumps(reports[version]), encoding='utf-8')
    monkeypatch.setattr(inventory, 'VERSIONS', [(v, lambda root, v=v: deepcopy(reports[v])) for v in versions])
    return tmp_path, reports


def test_home_metrics_and_counts_keep_sources_and_versions_separate(published):
    root, _ = published; results = inventory.experiments(root)
    assert len(results) == 3 and all(r['availability'] == 'verified' for r in results)
    for r in results:
        assert [m['records'] for m in r['results']] == [100, 10]
        assert r['results'][0]['precision'] == .8 and r['results'][0]['recall'] == .6
        assert len(r['report_sha256']) == 64 and r['promoted'] is r['legal_validation'] is False
    sources = inventory.model_sources(root, results)
    assert [s['records'] for s in sources] == [100, 10]
    assert all(s['browsable'] is False for s in sources)
    assert all(s['synthetic'] is True and s['legal_labels_available'] is False for s in sources)


@pytest.mark.parametrize('attack', ['metric', 'count', 'duplicate', 'legal', 'real', 'promoted'])
def test_changed_or_unsupported_metadata_hides_only_affected_report(published, attack):
    root, reports = published; bad = reports['payables_model_v3']
    if attack == 'metric': bad['profiles']['rhythm_catboost']['target_precision'] = float('nan')
    if attack == 'count': bad['unique_test_records'] = 111
    if attack == 'duplicate': bad['worlds'].append(deepcopy(bad['worlds'][0]))
    if attack in ('legal', 'real', 'promoted'):
        bad[{'legal': 'legal_validation', 'real': 'real_company_validated', 'promoted': 'promoted'}[attack]] = True
    result = inventory.experiments(root)
    assert result[-1]['availability'] == 'unavailable' and result[-1]['results'] == [] and result[-1]['report_sha256'] is None
    assert all(r['availability'] == 'verified' for r in result[:2])
    assert all(s['records'] is None and s['browsable'] is False for s in inventory.model_sources(root, result))


@pytest.fixture
def api(tmp_path):
    app = FastAPI(); app.state.workspace = SimpleNamespace(root=tmp_path); app.include_router(router)
    return TestClient(app)


def test_browser_route_passes_filters_and_allows_pages_past_old_limit(api, monkeypatch):
    seen = []
    def browse(*args):
        seen.append(args)
        return {'rows': [], 'total': 500000, 'source': args[1], 'view': args[3], 'page': args[6]}
    monkeypatch.setattr(model_browser, 'browse', browse)
    r = api.get('/api/procurement-legal/model-cases?source=finrca&view=all&family=normal&query=RCA_&cohort=finrca_1&page=10001&limit=50')
    assert r.status_code == 200 and seen[0][1:] == ('finrca', 'normal', 'all', 'RCA_', 'finrca_1', 10001, 50)
    from procurement_legal import VERSION
    assert r.json()['version'] == VERSION


@pytest.mark.parametrize('query', ['view=tp', 'family=made_up', 'limit=51', 'page=0', 'source=unknown', 'query='+'a'*121])
def test_operational_browser_cannot_request_answer_based_filters(api, query):
    assert api.get('/api/procurement-legal/model-cases?'+query).status_code == 422


def test_changed_predictions_fail_closed_and_out_of_range_is_actionable(api, monkeypatch):
    def unavailable(*args): raise ValueError('prediction_integrity_failed')
    monkeypatch.setattr(model_browser, 'browse', unavailable)
    assert api.get('/api/procurement-legal/model-cases').status_code == 503
    def out_of_range(*args): raise model_browser.PageOutOfRange('Bu filtre için sayfa yok; ilk sayfadan başlayın.')
    monkeypatch.setattr(model_browser, 'browse', out_of_range)
    assert api.get('/api/procurement-legal/model-cases?page=999999').status_code == 422


def test_home_can_load_when_model_artifacts_are_absent(api):
    r = api.get('/api/procurement-legal/workspace')
    assert r.status_code == 200
    data = r.json()
    assert all(m['availability'] == 'unavailable' and m['results'] == [] for m in data['model_results'])
    assert data['datasets']['turkish_legal_gold_standard_available'] is data['automatic_violation_decision'] is False
    assert data['legal']['expert_legal_validation'] is False
