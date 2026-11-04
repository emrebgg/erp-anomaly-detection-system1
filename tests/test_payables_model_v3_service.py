import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from threadpoolctl import threadpool_limits

from finrca_benchmark.core import write_once
from payables_model import evidence
from payables_model_v3 import core, pipeline, service, features


@pytest.mark.parametrize('learner', ['catboost', 'hgb'])
def test_packet_reproduces_native_model_without_opening_answers(tmp_path, monkeypatch, learner):
    from catboost import CatBoostClassifier
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.pipeline import Pipeline
    from payables_model_v2.preprocessing import EmptyColumnFiller
    rng = np.random.default_rng(11)
    x = pd.DataFrame(rng.normal(size=(80, 19)), columns=['a', 'b', 'c', *features.COLUMNS])
    y = np.tile([0, 1, 4, 5], 20)
    with threadpool_limits(limits=2):
        if learner == 'catboost':
            model = CatBoostClassifier(iterations=3, depth=2, thread_count=2, verbose=False, allow_writing_files=False).fit(x, y)
        else:
            model = Pipeline([('empty_columns', EmptyColumnFiller()), ('classifier', HistGradientBoostingClassifier(max_iter=3, min_samples_leaf=2, early_stopping=False))]).fit(x, y)
        chosen = x.iloc[[2]].copy()
        chosen.index = ['current']
        p = pipeline.v2.probabilities(model, chosen)
    profile = 'rhythm_' + learner
    cohort = f'synb2b_{core.SOURCE_TEST[0]}'
    out = tmp_path / 'outputs' / core.VERSION
    folder = out / 'worlds' / cohort
    folder.mkdir(parents=True)
    pd.DataFrame({'transaction_id': ['prior', 'current'], 'buyer_id': ['B'] * 2, 'supplier_id': ['S'] * 2,
        'timestamp': [1704067200., 1704153600.], 'amount': [100., 101.], 'payment_terms_days': [30.] * 2,
        'supplier_bank_account': ['BANK'] * 2, 'actual_class': ['forbidden'] * 2}).to_parquet(folder / 'operational.parquet', index=False)
    matrix = out / 'matrices' / cohort
    matrix.mkdir(parents=True)
    chosen.to_parquet(matrix / 'features.parquet')
    pd.DataFrame(p, index=chosen.index, columns=[profile + '_11__' + c for c in service.CLASSES]).to_parquet(folder / 'predictions.parquet')
    info = {'features': list(chosen), 'learner': learner, 'reference_medians': x.median().tolist(), 'model_sha256': 'test', 'threshold': .4}
    write_once(out / 'freeze.json', {'fits': {profile + '_11': info}})
    monkeypatch.setattr(service, 'context', lambda *_: (tmp_path, out, folder, 'synb2b', {'selected_profile': profile, 'prediction_lock_sha256': 'locked'}))
    monkeypatch.setattr(service.pipeline, 'load', lambda *_: model)
    def forbidden(*_):
        raise AssertionError('Packet must not open evaluator answers')
    monkeypatch.setattr(service.pipeline.v1, 'target_labels', forbidden)
    packet = service.packet(tmp_path, cohort, 'current')
    evidence.assert_no_answers(packet)
    assert packet['system2_used'] is False
    assert packet['numeric_explanation']['additivity_error'] < 1e-7
    assert packet['numeric_explanation']['method'] == ('native_tree_shap' if learner == 'catboost' else 'ordered_feature_path')
    assert packet['time_policy'] == 'strictly_prior_event_time_with_same_timestamp_batching'
    assert set(packet['sequence_signals']) == set(features.COLUMNS)
    assert packet['retrieval']['complete_required_evidence_verified'] is False
    assert [r['record_id'] for r in packet['records']] == ['current', 'prior']


def test_read_only_router_validates_inputs_and_honors_review_mode(tmp_path):
    from ledger_api.review_mode import ReviewOnlyGuard
    app = FastAPI()
    app.include_router(service.router(tmp_path))
    client = TestClient(app)
    assert client.get('/api/payables-model-v3/report').status_code == 503
    assert client.get('/api/payables-model-v3/cases?outcome=unknown').status_code == 422
    assert client.get('/api/payables-model-v3/cases?limit=1000').status_code == 422
    assert client.get('/api/payables-model-v3/system2-packet/unknown/id').status_code == 404
    assert client.post('/api/payables-model-v3/report').status_code == 405
    guarded = TestClient(ReviewOnlyGuard(app, enabled=True))
    assert guarded.get('/api/payables-model-v3/report').status_code == 403


def test_malformed_report_returns_unavailable_not_missing(tmp_path, monkeypatch):
    def malformed(_):
        raise KeyError('missing')
    monkeypatch.setattr(service.pipeline, 'verify', malformed)
    app = FastAPI()
    app.include_router(service.router(tmp_path))
    assert TestClient(app).get('/api/payables-model-v3/report').status_code == 503
