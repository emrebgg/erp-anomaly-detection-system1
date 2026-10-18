import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from general_benchmark.source import digest
from ledger_api.main import create_app
from repeat_benchmark import production
from repeat_benchmark.metrics import evaluate
from invoice_benchmark.pair_models_v2 import COLUMNS


def test_registered_reference_binds_exact_parents_code_model_and_scope():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/benchmarks' / production.VERSION
    plan = json.loads((folder / 'plan.json').read_text(encoding='utf8'))
    assert plan['selected_model'] == 'aug_catboost_d6' and plan['model_repeats'] == 1
    assert plan['training_rows'] == 360000 and 'POST-HOC' in plan['scope']
    assert digest(root / 'docs/benchmarks/repeat_benchmark_v1/manifest.json') == plan['repeat_parent_sha256']
    assert digest(root / 'docs/benchmarks/synb2b_augmented_v3/manifest.json') == plan['production_parent_sha256']
    assert digest(root / production.CODE[0]) == plan['code_sha256'][production.CODE[0]]
    if (folder / 'manifest.json').exists():
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
        for path in folder.glob('*.json'):
            assert digest(path) == manifest['files_sha256'][path.name] if path.name != 'manifest.json' else True


def test_reference_api_read_only_missing_package_and_expert_guard(tmp_path, monkeypatch):
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/repeat-production-reference').status_code == 503
        assert client.post('/api/research/repeat-production-reference').status_code == 405
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/repeat-production-reference').status_code == 403


def test_local_reference_uses_exact_frozen_weights_cutoff_and_all_three_networks():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'outputs' / production.VERSION
    if not (folder / 'manifest.json').exists():
        pytest.skip('Full V3 reference weights/sources not installed')
    report = production.verify(root)
    model = joblib.load(root / 'outputs/synb2b_augmented_v3' / (report['selected_model'] + '.joblib'))
    assert len(model.model.feature_names_) == 74
    for row in report['networks']:
        source = root / 'outputs/repeat_benchmark_v1/networks' / str(row['seed'])
        raw = pd.read_parquet(source / 'source.parquet')
        x = pd.read_parquet(source / 'features.parquet')[COLUMNS]
        scores = model.scores(x)
        with np.load(folder / f"{row['seed']}.npz", allow_pickle=False) as saved:
            np.testing.assert_array_equal(saved['source_id'], raw.transaction_id.to_numpy())
            np.testing.assert_allclose(scores, saved['score'], atol=1e-12, rtol=1e-12)
            assert evaluate(saved['y'], saved['score'], report['threshold'], saved['topology']) == row['metrics']
    assert report['counts']['tp'] + report['counts']['fn'] == 4500
