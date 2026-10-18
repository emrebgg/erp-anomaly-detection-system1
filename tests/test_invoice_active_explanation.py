from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from catboost import CatBoostClassifier
from fastapi.testclient import TestClient
from scipy.special import expit

from invoice_benchmark import active_explanation_v3 as explain
from ledger_api.main import create_app


def test_native_active_branch_math_ties_and_score_mismatch():
    x = pd.DataFrame({'amount': np.arange(20, dtype=float), 'category': ['a', 'b'] * 10})
    y = np.r_[np.zeros(10), np.ones(10)]
    models = [CatBoostClassifier(iterations=5, depth=2, verbose=False, thread_count=1, allow_writing_files=False).fit(x, target, cat_features=['category']) for target in [y, 1-y]]
    for i in [0, 19]:
        row = x.iloc[[i]]
        scores = [m.predict_proba(row)[0, 1] for m in models]
        result = explain.active_contributions(models, row, max(scores))
        assert result['active_component'] == explain.COMPONENTS[int(np.argmax(scores))]
        assert expit(result['expected_margin'] + sum(f['contribution'] for f in result['features'])) == pytest.approx(max(scores))
    tied = explain.active_contributions([models[0], models[0]], x.iloc[[0]], models[0].predict_proba(x.iloc[[0]])[0, 1])
    assert tied['active_component'] == explain.COMPONENTS[0]
    with pytest.raises(ValueError, match='saved ensemble score'):
        explain.active_contributions(models, x.iloc[[0]], .1234)
    with pytest.raises(ValueError, match='exactly one'):
        explain.active_contributions(models, x, .5)


def test_new_routes_missing_package_read_only_and_version_guard(tmp_path, monkeypatch):
    with TestClient(create_app(root=tmp_path)) as client:
        for path in ['/api/research/domain-benchmark', '/api/invoice-benchmark/model-explanation/missing?version=v3']:
            assert client.get(path).status_code == 503
            assert client.post(path).status_code == 405
        assert client.get('/api/invoice-benchmark/model-explanation/missing?version=v2').status_code == 422
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/domain-benchmark').status_code == 403
        assert client.get('/api/invoice-benchmark/model-explanation/x').status_code == 403


def test_active_reader_missing_identity_and_wrong_ensemble_fail_closed():
    service = SimpleNamespace(assert_unchanged=lambda: None, report={'selected_model': 'other'}, events=pd.DataFrame(index=['x']))
    with pytest.raises(ValueError, match='fallback'):
        explain.read_explanation(service, 'x')
    service.report['selected_model'] = 'aug_t2_max'
    with pytest.raises(LookupError):
        explain.read_explanation(service, 'absent')


def test_invoice_explanation_api_unknown_row_404(monkeypatch, tmp_path):
    from invoice_benchmark import augmentation_service_v3
    service = SimpleNamespace(assert_unchanged=lambda: None, report={'selected_model': 'aug_catboost_d6'}, events=pd.DataFrame(index=[]))
    monkeypatch.setattr(augmentation_service_v3, 'AugmentedInvoiceService', lambda root: service)
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/invoice-benchmark/model-explanation/absent?version=v3').status_code == 404


def test_local_frozen_invoice_two_branches_reconstruct_saved_predictions():
    import json
    import joblib
    root = Path(__file__).resolve().parents[1]
    folder = root / 'outputs/synb2b_augmented_v3'
    if not (folder / 'manifest.json').exists():
        pytest.skip('Full invoice models not installed')
    from invoice_benchmark.augmentation_integrity_v3 import verify
    from invoice_benchmark.augmentation_protocol_v3 import TEST_SEEDS
    verify(root, folder)
    models = [joblib.load(folder / (name + '.joblib')).model for name in explain.COMPONENTS]
    branches = set()
    for seed in TEST_SEEDS:
        predictions = pd.read_parquet(folder / f'networks/{seed}/predictions.parquet')
        features = pd.read_parquet(folder / f'networks/{seed}/features.parquet')
        a, combined = predictions.aug_catboost_d6_score, predictions.aug_t2_max_score
        for mask in [a >= combined, combined > a]:
            if not mask.any():
                continue
            identity = predictions.index[np.flatnonzero(mask)[0]]
            result = explain.active_contributions(models, features.loc[[identity]], predictions.loc[identity, 'aug_t2_max_score'])
            assert result['additivity_error'] < 1e-7 and len(result['features']) == 74
            branches.add(result['active_component'])
    assert branches == set(explain.COMPONENTS)
    # Actual registered V3 selects a SINGLE general model, not the max candidate.
    report = json.loads((folder / 'report.json').read_text(encoding='utf8'))
    assert report['selected_model'] == 'aug_catboost_d6'
    identity = predictions.index[0]
    service = SimpleNamespace(assert_unchanged=lambda: None, root=root, augmented_output=folder,
        report={**report, 'analysis_id': 'test-study'}, features=features.loc[[identity]],
        events=pd.DataFrame({'score': [predictions.loc[identity, 'aug_catboost_d6_score']], 'label': [0]}, index=[identity]))
    single = explain.read_explanation(service, identity)
    service.events['label'] = 1
    assert explain.read_explanation(service, identity) == single
    assert list(single['component_scores']) == ['aug_catboost_d6']
