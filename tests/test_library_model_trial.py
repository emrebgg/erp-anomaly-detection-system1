from copy import deepcopy

import numpy as np
import pytest
import json
from hashlib import sha256
from threading import Lock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from procurement_desktop.dataset_library import api, registry, trial

from research_tools.benchmark_library_models_v4 import assessment, development_targets, fit, rank, scores


def test_assessment_labels_are_removed_before_fitting():
    cases = [{'id': str(i)} for i in range(6)]
    splits = {'train': [0, 1], 'calibration': [2, 3], 'evaluation': [4, 5]}
    labels = {str(i): bool(i % 2) for i in range(6)}
    original = deepcopy(labels)
    projected = development_targets(cases, splits, labels)
    labels['4'] = not labels['4']; labels['5'] = not labels['5']
    assert projected == development_targets(cases, splits, labels)
    assert set(projected) == {'0', '1', '2', '3'}
    assert projected == {k: original[k] for k in projected}
    with pytest.raises(ValueError, match='only development'):
        fit(cases, {'id': 'test'}, splits, labels)


def test_threshold_equality_and_undefined_rates_match_live_conventions():
    y = np.array([True, False, True, False])
    values = np.array([.8, .8, .1, .1])
    result = assessment(y, values, .8)
    assert all(result[k] == 1 for k in ('tp', 'fp', 'tn', 'fn'))
    assert result['precision'] == result['recall'] == result['accuracy'] == .5
    empty = assessment(np.array([], dtype=bool), np.array([]), .5)
    assert empty['precision'] is empty['recall'] is empty['average_precision'] is None


def test_selection_keeps_frozen_joint_target_priority_and_ties():
    a = {'target_80_met': True, 'f1': .81, 'average_precision': .82, 'precision': .8}
    b = {**a, 'target_80_met': False, 'f1': .95}
    assert rank(a, 'a') > rank(b, 'b')
    assert rank(a, 'b') > rank(a, 'a')


def test_unweighted_ensemble_is_equal_member_mean():
    class Model:
        classes_ = [0, 1]
        def __init__(self, value): self.value = value
        def predict_proba(self, matrix): return np.array([[1 - self.value, self.value]] * len(matrix))
    result = scores('MeanUnweighted', {'ExtraTreesUnweighted': Model(.2), 'HistGradientBoostingUnweighted': Model(.8)}, np.zeros((3, 1)))
    assert np.allclose(result, .5)


def test_trial_endpoint_only_reads_pinned_complete_evidence(tmp_path, monkeypatch):
    measured = assessment(np.array([True, False]), np.array([.9, .1]), .5)
    datasets = []
    entries = {}
    for name in ('synb2b', 'sap_accounting', 'sap_changes', 'erpsim', 'eu_cartels'):
        entry = registry.spec(name)
        entries[name] = entry
        datasets.append({'dataset_id': name, 'input_sha256': entry['input_sha256'], 'labels_sha256': entry['labels_sha256'],
                         'selected': {'baseline': 'old', 'expanded': 'new'}, 'candidates': {'old': {}, 'new': {}},
                         'evaluation': {'baseline': measured, 'expanded': measured}})
    value = {'version': 'development_model_trial_v4', 'independent_blind_test': False, 'live_models_changed': False,
             'selection_uses_evaluation_labels': False, 'datasets': datasets}
    path = tmp_path / 'model-trial-v4.json'; raw = json.dumps(value).encode(); path.write_bytes(raw)
    monkeypatch.setattr(registry, 'INDEX', tmp_path / 'catalog.json')
    monkeypatch.setattr(registry, 'spec', entries.get)
    monkeypatch.setattr(trial, 'ARTIFACT_SHA256', sha256(raw).hexdigest())
    def never(*args): raise AssertionError('Evidence read must not train or generate')
    monkeypatch.setattr(api.analysis, 'run', never)
    app = FastAPI(); api.register(app, Lock(), never)
    with TestClient(app) as client:
        assert client.get('/api/operator/dataset-library/performance/trial').json() == value
        path.write_bytes(raw + b' ')
        assert client.get('/api/operator/dataset-library/performance/trial').status_code == 503
        value['live_models_changed'] = True
        raw = json.dumps(value).encode(); path.write_bytes(raw)
        monkeypatch.setattr(trial, 'ARTIFACT_SHA256', sha256(raw).hexdigest())
        assert client.get('/api/operator/dataset-library/performance/trial').status_code == 503


def test_trial_v5_endpoint_reads_pinned_7_dataset_evidence(tmp_path, monkeypatch):
    measured = assessment(np.array([True, False]), np.array([.9, .1]), .5)
    datasets = []
    entries = {}
    for name in ('synb2b', 'sap_accounting', 'sap_changes', 'erpsim', 'eu_cartels', 'card_payments_real', 'ieee_cis_real'):
        entry = registry.spec(name)
        entries[name] = entry
        datasets.append({
            'dataset_id': name,
            'source_name': entry['name'],
            'source_kind': entry['kind'],
            'input_sha256': entry['input_sha256'],
            'labels_sha256': entry['labels_sha256'],
            'selected_model': 'HistGradientBoosting',
            'selected_candidate': 'in_sample_v2/HistGradientBoosting',
            'reference_training': 'in_sample_v2',
            'baseline': measured,
            'evaluation': measured,
            'elapsed_seconds': 1.0,
        })
    value = {
        'version': 'development_model_trial_v5',
        'independent_blind_test': False,
        'live_models_changed': False,
        'selection_uses_evaluation_labels': False,
        'legal_validation': False,
        'semantic_validation': False,
        'datasets': datasets,
    }
    path = tmp_path / 'model-trial-v5.json'; raw = json.dumps(value).encode(); path.write_bytes(raw)
    monkeypatch.setattr(registry, 'INDEX', tmp_path / 'catalog.json')
    monkeypatch.setattr(registry, 'spec', entries.get)
    monkeypatch.setattr(trial, 'ARTIFACT_V5_SHA256', sha256(raw).hexdigest())
    def never(*args): raise AssertionError('Evidence read must not train or generate')
    app = FastAPI(); api.register(app, Lock(), never)
    with TestClient(app) as client:
        assert client.get('/api/operator/dataset-library/performance/trial-v5').json() == value
        path.write_bytes(raw + b' ')
        assert client.get('/api/operator/dataset-library/performance/trial-v5').status_code == 503
