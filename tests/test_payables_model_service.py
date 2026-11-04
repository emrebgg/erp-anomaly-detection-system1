from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from catboost import CatBoostClassifier
from fastapi import FastAPI
from fastapi.testclient import TestClient

from finrca_benchmark.core import write_once
from payables_model import core, evidence, service


def operational():
    return pd.DataFrame({'transaction_id': ['old', 'current', 'future'], 'buyer_id': ['B'] * 3,
        'supplier_id': ['S'] * 3, 'timestamp': [1704067200, 1704153600, 1704240000],
        'amount': [100., 102., 102.], 'payment_terms_days': [30] * 3, 'supplier_bank_account': ['BANK'] * 3,
        'fraud_topology': ['secret'] * 3, 'actual_class': ['answer'] * 3})


def test_source_retrieval_never_copies_answers_or_future_reference(tmp_path):
    operational().to_parquet(tmp_path / 'operational.parquet', index=False)
    records, truncated = evidence.syn_records(tmp_path, 'current')
    assert [r['record_id'] for r in records] == ['current', 'old']
    assert not truncated
    evidence.assert_no_answers(records)
    with pytest.raises(ValueError, match='Evaluator answer'):
        evidence.assert_no_answers({'records': [{'fields': {'actual_class': 'normal'}}]})


def test_system2_packet_reconstructs_native_model_without_opening_truth(tmp_path, monkeypatch):
    rng = np.random.default_rng(5)
    columns = ['context_observed', 'context__supplier_bank_changed', 'history__recent7_count']
    x = pd.DataFrame(rng.normal(size=(120, 3)), columns=columns)
    y = np.tile(np.arange(6), 20)
    model = CatBoostClassifier(iterations=3, depth=2, loss_function='MultiClass', thread_count=2, verbose=False, allow_writing_files=False)
    model.fit(x, y)
    cohort = f'synb2b_{core.SOURCE_TEST[0]}'
    out = tmp_path / 'outputs' / core.VERSION
    folder = out / 'worlds' / cohort
    folder.mkdir(parents=True)
    operational().to_parquet(folder / 'operational.parquet', index=False)
    chosen = x.iloc[[1]].copy()
    chosen.index = ['current']
    matrix = out / 'matrices' / cohort
    matrix.mkdir(parents=True)
    chosen.to_parquet(matrix / 'features.parquet')
    p = model.predict_proba(chosen)
    pd.DataFrame(p, index=['current'], columns=[f'{core.CANDIDATE}_11__' + c for c in core.CLASSES]).to_parquet(folder / 'predictions.parquet')
    write_once(out / 'freeze.json', {'fits': {f'{core.CANDIDATE}_11': {'features': columns, 'threshold': .4, 'model_sha256': 'test-model'}}})
    monkeypatch.setattr(service, 'context', lambda *_: (tmp_path, out, folder, 'synb2b', {'prediction_lock_sha256': 'locked'}))
    monkeypatch.setattr(service.pipeline, 'load_model', lambda *_: model)
    def forbidden(*_): raise AssertionError('Evaluator labels must not be opened')
    monkeypatch.setattr(service.pipeline, 'target_labels', forbidden)
    packet = service.packet(tmp_path, cohort, 'current')
    evidence.assert_no_answers(packet)
    assert packet['system2_used'] is False
    assert packet['numeric_explanation']['additivity_error'] < 1e-7
    assert packet['retrieval']['complete_required_evidence_verified'] is False
    assert not any(key in packet for key in ['case_id', 'actual_y', 'actual_type'])


def test_model_api_is_read_only_and_integrity_errors_are_not_missing_cases(tmp_path):
    app = FastAPI()
    app.include_router(service.router(tmp_path))
    client = TestClient(app)
    assert client.get('/api/payables-model/report').status_code == 503
    assert client.get('/api/payables-model/cases?family=unregistered').status_code == 422
    assert client.get('/api/payables-model/system2-packet/unknown/record').status_code == 404
    assert client.post('/api/payables-model/report').status_code == 405


def test_expert_only_mode_blocks_new_model_and_packets(tmp_path):
    from ledger_api.review_mode import ReviewOnlyGuard
    app = FastAPI()
    app.include_router(service.router(tmp_path))
    client = TestClient(ReviewOnlyGuard(app, enabled=True))
    assert client.get('/api/payables-model/report').status_code == 403
    assert client.get('/api/payables-model/system2-packet/cohort/id').status_code == 403
