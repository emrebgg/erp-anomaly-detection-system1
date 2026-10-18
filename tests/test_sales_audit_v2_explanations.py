import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from scipy.special import expit

from general_benchmark import service
from general_benchmark.source import digest
from ledger_api.main import create_app
from sales_audit_v2 import explain


def test_explanation_api_read_only_missing_package_and_noncohort_guard(tmp_path, monkeypatch):
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/sales-audit-v2/explanation/1').status_code == 503
        assert client.post('/api/research/sales-audit-v2/explanation/1').status_code == 405
        assert client.get('/api/research/sales-audit-v2/explanation/0').status_code == 422
        monkeypatch.setattr(service, 'sales_v2_explanation', lambda root, source_row: {'source_row': source_row})
        assert client.get('/api/research/sales-audit-v2/explanation/7').json() == {'source_row': 7}
        def absent(*args):
            raise LookupError('Outside fixed cohort')
        monkeypatch.setattr(service, 'sales_v2_explanation', absent)
        assert client.get('/api/research/sales-audit-v2/explanation/8').status_code == 404


def test_explanation_api_expert_only_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/sales-audit-v2/explanation/1').status_code == 403


def row_fixture(tmp_path, monkeypatch):
    folder = tmp_path / 'outputs' / explain.VERSION
    folder.mkdir(parents=True)
    np.savez_compressed(folder / 'contributions.npz', source_row=np.array([9]), contributions=np.array([[.5, -.1]]),
        expected_margin=np.array([-.2]), raw_margin=np.array([.2]), scores=expit([.2]))
    pd.DataFrame({'source_row': [9], 'first': [np.nan], 'second': ['p1']}).to_parquet(folder / 'features.parquet')
    report = {'feature_columns': ['first', 'second'], 'chosen': 'recall_catboost', 'interpretation': 'Model output only'}
    monkeypatch.setattr(explain, 'verify_explanations', lambda root: report)
    return folder


def test_explanation_row_inputs_and_signed_contributions_reconstruct_score(tmp_path, monkeypatch):
    folder = row_fixture(tmp_path, monkeypatch)
    result = explain.read_explanation(tmp_path, 9)
    assert result['features'][0]['input_value'] is None
    assert result['features'][1]['input_value'] == 'p1'
    assert result['features'][0]['contribution'] == .5 and result['features'][1]['contribution'] == -.1
    assert result['reconstructed_score'] == pytest.approx(expit(.2))
    assert result['additivity_error'] < 1e-12
    with pytest.raises(LookupError):
        explain.read_explanation(tmp_path, 10)
    np.savez_compressed(folder / 'contributions.npz', source_row=np.array([9]), contributions=np.array([[2., -.1]]),
        expected_margin=np.array([-.2]), raw_margin=np.array([.2]), scores=expit([.2]))
    with pytest.raises(ValueError, match='row differs'):
        explain.read_explanation(tmp_path, 9)


@pytest.mark.parametrize('target', ['parent', 'code', 'report'])
def test_explanation_integrity_rejects_changed_parent_code_or_report(tmp_path, monkeypatch, target):
    monkeypatch.setattr(explain, 'verify', lambda *args: {})
    parent = tmp_path / 'outputs/sales_audit_v2'
    folder = tmp_path / 'outputs' / explain.VERSION
    parent.mkdir(parents=True)
    folder.mkdir(parents=True)
    (parent / 'manifest.json').write_text('{}')
    (tmp_path / 'code.py').write_text('code')
    (folder / 'report.json').write_text(json.dumps({'version': explain.VERSION, 'model_seed': 11}))
    manifest = {'parent_manifest_sha256': digest(parent / 'manifest.json'),
        'code_sha256': {'code.py': digest(tmp_path / 'code.py')}, 'files_sha256': {'report.json': digest(folder / 'report.json')}}
    (folder / 'manifest.json').write_text(json.dumps(manifest))
    assert explain.verify_explanations(tmp_path)['model_seed'] == 11
    path = {'parent': parent / 'manifest.json', 'code': tmp_path / 'code.py', 'report': folder / 'report.json'}[target]
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(ValueError):
        explain.verify_explanations(tmp_path)


def test_local_tree_contributions_match_every_frozen_score():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'outputs' / explain.VERSION
    if not (folder / 'manifest.json').exists():
        pytest.skip('Full local sales contribution bundle not installed')
    report = explain.verify_explanations(root)
    with np.load(folder / 'contributions.npz', allow_pickle=False) as values, np.load(root / 'outputs/sales_audit_v2/11.npz', allow_pickle=False) as predictions:
        np.testing.assert_array_equal(values['source_row'], predictions['source_row'])
        np.testing.assert_allclose(values['expected_margin'] + values['contributions'].sum(axis=1), values['raw_margin'], atol=1e-7, rtol=0)
        np.testing.assert_allclose(expit(values['raw_margin']), predictions['selected_single'], atol=1e-12, rtol=1e-12)
        assert values['contributions'].shape == (2442, len(report['feature_columns']))
        first = explain.read_explanation(root, int(values['source_row'][0]))
        assert len(first['features']) == len(report['feature_columns'])
        assert first['reconstructed_score'] == pytest.approx(predictions['selected_single'][0])


def test_committed_explanations_metadata_bind_parent_and_real_explanation_code():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/benchmarks' / explain.VERSION
    report = json.loads((folder / 'report.json').read_text(encoding='utf8'))
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    assert report['rows'] == 2442 and report['model_seed'] == 11
    assert report['version'] == explain.VERSION and report['maximum_additivity_error'] <= 1e-7
    assert digest(root / 'docs/benchmarks/sales_audit_v2/manifest.json') == report['parent_manifest_sha256'] == manifest['parent_manifest_sha256']
    assert digest(folder / 'report.json') == manifest['files_sha256']['report.json']
    assert set(manifest['code_sha256']) == set(explain.CODE)
    for name, checksum in manifest['code_sha256'].items():
        assert digest(root / name) == checksum
