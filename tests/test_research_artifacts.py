"""Optional full local artifact replay; aggregate evidence is checked separately in clean CI."""
import json
from pathlib import Path

import joblib
import numpy as np
import pytest

from general_benchmark.core import evaluate, partitions
from general_benchmark.pipeline import verify
from general_benchmark.source import obtain

ROOT = Path(__file__).resolve().parents[1]


def test_local_general_scores_replay_on_all_30_frozen_splits():
    output = ROOT / 'outputs/general_unsupervised_v1'
    if not (output / 'manifest.json').exists():
        pytest.skip('Full local general benchmark artifacts not installed')
    report = verify(ROOT, output)
    assert len(report['runs']) == 30
    for run in report['runs']:
        stem = f"{run['dataset']}__{run['mode']}__{run['seed']}"
        _, x, y = obtain(ROOT, run['dataset'])
        split = partitions(x, y, run['seed'], run['mode'])
        model = joblib.load(output / (stem + '.joblib'))
        scores = model['suite'].scores(split['test_x'])
        with np.load(output / (stem + '.npz'), allow_pickle=False) as saved:
            np.testing.assert_array_equal(saved['source_id'], split['test_ids'])
            np.testing.assert_array_equal(saved['y'], split['test_y'])
            for name, score in scores.items():
                np.testing.assert_allclose(saved[name], score, rtol=1e-12)
                assert evaluate(saved['y'], saved[name], saved['source_id']) == run['metrics'][name]
        if run['mode'] == 'group_holdout':
            assert run['audit']['train_test_shared_input_groups'] == 0


def test_local_bidcorpus_models_replay_from_published_source():
    from general_benchmark.bidcorpus import LABELS, MODELS, evaluate as text_metrics, obtain as text_source, verify as text_verify
    output = ROOT / 'outputs/bidcorpus_text_v1'
    if not (output / 'manifest.json').exists():
        pytest.skip('Full local text benchmark artifacts not installed')
    report = text_verify(ROOT, output)
    freeze = json.loads((output / 'freeze.json').read_text(encoding='utf8'))
    _, frame = text_source(ROOT, 'test')
    truth = frame[LABELS].to_numpy()
    with np.load(output / 'test_predictions.npz', allow_pickle=False) as saved:
        np.testing.assert_array_equal(saved['y'], truth)
        for name in MODELS:
            model = joblib.load(output / (name + '.joblib'))
            score = model.predict_proba(frame.text)
            np.testing.assert_allclose(saved[name], score, rtol=1e-12)
            assert text_metrics(truth, score, freeze['thresholds'][name]) == report['test'][name]
    assert report['published_result_beaten'] is None


def test_local_nhs_evidence_reconstructs_from_public_notices():
    from general_benchmark.service import hospital_report
    if not (ROOT / 'outputs/hospital_procurement_v1/report.json').exists():
        pytest.skip('NHS public notice snapshot not installed')
    data = hospital_report(ROOT)
    assert data['report']['source']['pagination_complete']
    assert data['report']['precision'] is None and data['report']['recall'] is None
    assert all(row['label'] is None for row in data['candidates'])
