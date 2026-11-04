from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from finrca_benchmark.core import write_once, sha
from research_upgrades import router, snapshot


def bundle(root, version='joint_finance_v3'):
    code = root / 'dummy.py'
    code.write_text('VERSION=1\n', encoding='utf8')
    folder = root / 'docs/benchmarks' / version
    write_once(folder / 'plan.json', {'code_sha256': {'dummy.py': sha(code)}})
    write_once(folder / 'report.json', {'version': version, 'promoted': False})
    write_once(folder / 'publication.json', {'version': version, 'metadata_sha256': {
        n: sha(folder / n) for n in ['plan.json', 'report.json']}})
    return folder


def test_snapshot_checks_report_and_current_source_code(tmp_path):
    folder = bundle(tmp_path)
    assert snapshot(tmp_path, 'joint_finance_v3')['promoted'] is False
    (tmp_path / 'dummy.py').write_text('VERSION=2\n', encoding='utf8')
    with pytest.raises(ValueError, match='code differs'):
        snapshot(tmp_path, 'joint_finance_v3')


def test_modified_metadata_is_not_served(tmp_path):
    folder = bundle(tmp_path)
    (folder / 'report.json').write_text('{}', encoding='utf8')
    with pytest.raises(ValueError, match='metadata differs'):
        snapshot(tmp_path, 'joint_finance_v3')


def test_missing_unfinished_run_has_no_success_response(tmp_path):
    app = FastAPI()
    app.include_router(router(tmp_path), prefix='/api/research')
    client = TestClient(app)
    for route in ['joint-finance-v3', 'joint-finance-v3/report', 'cartel-grouped-v1']:
        assert client.get('/api/research/' + route).status_code == 503


def test_complete_local_research_snapshots_and_metrics():
    from pathlib import Path
    from research_upgrades import joint_summary
    root = Path(__file__).resolve().parents[1]
    if not all((root / 'docs/benchmarks' / v / 'publication.json').exists()
               for v in ['joint_finance_v3', 'cartel_grouped_v1', 'finrca_discovery_v1']):
        pytest.skip('Local new research bundles not all complete')
    joint = joint_summary(root)
    assert joint['unique_test_records'] == 306750
    assert joint['fits'] == 24
    assert len(joint['summary']) == 16
    for row in joint['summary']:
        assert 0 <= row['budget_1pct_recall'] <= row['budget_5pct_recall'] <= 1
        assert row['training_seed_ap_sd'] >= 0
    cartel = snapshot(root, 'cartel_grouped_v1')
    assert cartel['test']['unique_rows'] == 3525
    assert cartel['split']['groups_spanning_folds'] == 0
    for run in cartel['runs']:
        metrics = run['test']
        assert sum(metrics[n] for n in ['tp', 'fp', 'fn', 'tn']) == 3525
    discovery = snapshot(root, 'finrca_discovery_v1')
    assert discovery['whole_ledger_precision'] is None and discovery['whole_ledger_recall'] is None
    assert sum(group['roots'] for group in discovery['by_entity'].values()) == discovery['operational_roots']
    assert discovery['known_positive_cases_detected'] <= discovery['known_positive_cases']
    assert discovery['annotated_primary_roots_covered'] == discovery['annotated_cases']


def test_unsafe_metadata_path_rejected_before_reading(tmp_path):
    folder = tmp_path / 'docs/benchmarks/joint_finance_v3'
    write_once(folder / 'publication.json', {'version': 'joint_finance_v3', 'metadata_sha256': {
        'report.json': 'missing', 'plan.json': 'missing', '../../../outside': 'missing'}})
    with pytest.raises((ValueError, OSError)):
        snapshot(tmp_path, 'joint_finance_v3')
