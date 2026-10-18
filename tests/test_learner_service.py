from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from catboost import CatBoostClassifier
from fastapi.testclient import TestClient

from ledger_api.main import create_app
from learner_benchmark import core, service


def test_three_native_attributions_reconstruct_scores_without_target_inputs():
    rng = np.random.default_rng(42)
    x = pd.DataFrame(rng.normal(size=(200, len(core.COLUMNS))), columns=core.COLUMNS)
    for name in core.CATEGORICAL_COLUMNS:
        x[name] = np.where(np.arange(len(x)) % 2, 'a', 'b')
    y = (x.log_amount > 0).to_numpy(int)
    levels = core.categories(x)
    for method in core.METHODS:
        if method == 'catboost':
            model = CatBoostClassifier(iterations=5, depth=2, thread_count=1, verbose=False, allow_writing_files=False,
                cat_features=core.CATEGORICAL_COLUMNS).fit(x, y)
        else:
            model = core.estimator(method, 11).set_params(n_estimators=5, max_depth=2).fit(core.encoded(x, levels), y)
        row = x.iloc[[0]].copy()
        row['fraud_injected'], row['fraud_topology'] = 1, 'T2_invoice_cycling'
        result = service.attribution(model, method, row, levels)
        assert [f['feature'] for f in result['features']] == core.COLUMNS
        assert result['additivity_error'] < result['tolerance']
        np.testing.assert_allclose(result['score'], core.predict(model, method, row, levels)[0], atol=1e-7)


def test_attribution_rejects_multiple_or_duplicate_transaction_rows():
    with pytest.raises(ValueError, match='exactly one'):
        service.attribution(None, 'catboost', pd.DataFrame(index=['same', 'same']), {})


def test_learner_api_fail_closed_validation_read_only_and_expert_guard(tmp_path, monkeypatch):
    with TestClient(create_app(root=tmp_path)) as client:
        for suffix in ['', '/cases', '/explanation/2026101853/id']:
            assert client.get('/api/research/learner-benchmark' + suffix).status_code == 503
            assert client.post('/api/research/learner-benchmark' + suffix).status_code == 405
        assert client.get('/api/research/learner-benchmark/cases?cohort=1').status_code == 404
        for query in ['point=wrong', 'change=wrong', 'page=0', 'limit=101']:
            assert client.get('/api/research/learner-benchmark/cases?' + query).status_code == 422
        assert client.get('/api/research/learner-benchmark/explanation/0/id').status_code == 422
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/learner-benchmark').status_code == 403
        assert client.get('/api/research/learner-benchmark/cases').status_code == 403


def test_local_queues_change_profiles_and_all_three_model_explanations():
    root = Path(__file__).resolve().parents[1]
    if not (root / 'outputs' / core.VERSION / 'manifest.json').exists():
        pytest.skip('Full learner sources/weights not installed')
    for cohort in core.TEST_SEEDS:
        for point in core.POINTS:
            for change in ['flagged', 'fp', 'fn', 'new_tp', 'lost_tp', 'new_fp', 'removed_fp', 't2']:
                result = service.cases(root, cohort, point, change, limit=2)
                assert result['point'] == point and result['model_seed'] == 11
                for row in result['rows']:
                    if change == 'flagged':
                        assert row['score'] >= row['threshold']
                    elif change in ['fp', 'fn']:
                        assert row['outcome'] == change
                    elif change in ['new_tp', 'lost_tp', 'new_fp', 'removed_fp']:
                        assert row['change'] == change
                    else:
                        assert row['fraud_topology'] == 'T2_invoice_cycling'
            row = service.cases(root, cohort, point, 't2', limit=1)['rows'][0]
            reason = service.explanation(root, cohort, row['transaction_id'], point)
            assert reason['point'] == point and 'fraud_injected' not in reason['facts']
            for method in core.METHODS:
                result = reason['models'][method]
                assert result['additivity_error'] <= result['tolerance']
                np.testing.assert_allclose(result['score'], row[method + '_score'], atol=1e-7)
        with pytest.raises(LookupError):
            service.explanation(root, cohort, 'nonexistent')
    with TestClient(create_app(root=root)) as client:
        assert client.get('/api/research/learner-benchmark').status_code == 200
        assert client.get('/api/research/learner-benchmark/cases?point=pooled_recall95').status_code == 200
        assert client.get('/api/research/learner-benchmark/explanation/2026101853/nonexistent').status_code == 404
