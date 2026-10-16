"""Optional integrity and reproducibility audits for frozen invoice bundles."""
from __future__ import annotations

import gc
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from invoice_benchmark.integrity import verify
from invoice_benchmark.metrics import evaluate, operating_point
from invoice_benchmark.pipeline import choose
from invoice_benchmark.source import RAW_COLUMNS, SOURCE_PATH, SOURCE_SHA256, TOPOLOGIES, digest, load


ROOT = Path(__file__).resolve().parents[1]
SYN_OUTPUT = ROOT / 'outputs/synb2b_v1'
CONTROL_OUTPUT = ROOT / 'outputs/invoice_controls_v1'


def _json(path):
    return json.loads(path.read_text(encoding='utf8'))


def _assert_metric_values(actual, expected):
    for key in ('records', 'positives', 'tp', 'fp', 'fn', 'tn', 'alarms', 'both_90_targets_met'):
        assert actual[key] == expected[key], key
    for key in ('precision', 'recall', 'f1', 'average_precision'):
        if expected[key] is None:
            assert actual[key] is None, key
        else:
            assert actual[key] == pytest.approx(expected[key], rel=1e-12, abs=1e-12), key


@pytest.fixture(scope='module')
def frozen_bundles():
    syn_manifest = SYN_OUTPUT / 'manifest.json'
    control_manifest = CONTROL_OUTPUT / 'manifest.json'
    if not syn_manifest.is_file() or not control_manifest.is_file():
        pytest.skip('Both frozen invoice benchmark bundles are not present')

    syn_identity = verify(ROOT, SYN_OUTPUT)
    control_identity = verify(ROOT, CONTROL_OUTPUT, 'invoice_controls_v1')
    syn_manifest_payload = _json(syn_manifest)
    control_manifest_payload = _json(control_manifest)
    assert syn_identity == syn_manifest_payload
    assert control_identity == control_manifest_payload
    assert (SYN_OUTPUT / 'manifest.sha256').read_text(encoding='ascii').strip() == digest(syn_manifest)
    assert (CONTROL_OUTPUT / 'manifest.sha256').read_text(encoding='ascii').strip() == digest(control_manifest)

    syn_report, syn_freeze = _json(SYN_OUTPUT / 'report.json'), _json(SYN_OUTPUT / 'freeze.json')
    control_report, control_freeze = _json(CONTROL_OUTPUT / 'report.json'), _json(CONTROL_OUTPUT / 'freeze.json')
    assert syn_report['dataset']['synthetic'] is True
    assert syn_report['real_fraud_precision'] is None and syn_report['real_fraud_recall'] is None
    assert syn_report['test_used_for_selection'] is False
    assert syn_freeze['classifier_fit_train_only'] is True
    assert syn_freeze['selection_calibration_only'] is True
    assert syn_freeze['test_used_for_selection'] is False
    assert syn_report['selected_model'] == syn_freeze['selected_model']
    assert syn_report['selected_threshold'] == syn_freeze['selected_threshold']
    assert control_report['dataset']['synthetic'] is True and control_report['oracle_fields'] is True
    assert control_freeze['labels_passed_to_detector'] is False
    assert control_freeze['thresholds_fit_on_examples'] is False

    source_path = ROOT / SOURCE_PATH
    assert digest(source_path) == SOURCE_SHA256
    frame = load(source_path)
    splits = pd.read_parquet(SYN_OUTPUT / 'splits.parquet')
    events = pd.read_parquet(SYN_OUTPUT / 'events.parquet')
    final_features = pd.read_parquet(SYN_OUTPUT / 'features.parquet')
    predictions = pd.read_parquet(SYN_OUTPUT / 'predictions.parquet')
    calibration_predictions = pd.read_parquet(SYN_OUTPUT / 'calibration_predictions.parquet')
    assert list(frame.columns) == RAW_COLUMNS
    assert events.index.equals(predictions.index) and events.index.equals(final_features.index)
    assert events.index.equals(splits.index[splits.partition.eq('test')])
    assert len(frame) == 100_000 and len(events) == len(predictions) == len(final_features)
    return {
        'frame': frame, 'splits': splits, 'events': events, 'features': final_features,
        'predictions': predictions, 'calibration_predictions': calibration_predictions,
        'syn_report': syn_report, 'syn_freeze': syn_freeze,
        'control_report': control_report, 'control_freeze': control_freeze,
    }


def test_all_frozen_bundle_hashes_and_scopes_verify(frozen_bundles):
    assert frozen_bundles['syn_report']['dataset']['license'] == 'CC BY 4.0'
    assert frozen_bundles['control_report']['dataset']['license'] == 'Apache-2.0'
    assert frozen_bundles['control_report']['evaluation_kind'] == 'external_synthetic_business_control_conformance'


def test_every_frozen_model_reproduces_test_scores_flags_and_selected_metrics(frozen_bundles):
    state = frozen_bundles
    predictions, events, features = state['predictions'], state['events'], state['features']
    freeze, report = state['syn_freeze'], state['syn_report']
    selected_name = report['selected_model']

    for name in freeze['thresholds']:
        model = joblib.load(SYN_OUTPUT / (name + '.joblib'))
        scores = model.scores(features)
        expected_scores = predictions[name + '_score'].to_numpy(dtype=float)
        expected_flags = predictions[name + '_flag'].to_numpy(dtype=bool)
        np.testing.assert_allclose(scores, expected_scores, rtol=1e-12, atol=1e-12)
        np.testing.assert_array_equal(scores >= float(freeze['thresholds'][name]), expected_flags)
        del model, scores
        gc.collect()

    labels = events['fraud_injected'].to_numpy(dtype=int)
    selected_scores = predictions[selected_name + '_score'].to_numpy(dtype=float)
    threshold = float(freeze['thresholds'][selected_name])
    actual = evaluate(labels, selected_scores, threshold)
    _assert_metric_values(actual, report['test_metrics'])
    flags = predictions[selected_name + '_flag'].to_numpy(dtype=bool)
    for topology in TOPOLOGIES:
        mask = events['fraud_topology'].eq(topology).to_numpy()
        positives = int(mask.sum())
        tp = int((flags & mask).sum())
        item = next(value for value in report['topologies'] if value['code'] == topology)
        assert (item['positives'], item['tp'], item['fn']) == (positives, tp, positives - tp)
        expected_recall = tp / positives if positives else None
        assert item['recall'] == pytest.approx(expected_recall) if expected_recall is not None else item['recall'] is None


def test_all_saved_final_features_recompute_from_strict_past_raw_events(frozen_bundles):
    state = frozen_bundles
    from invoice_benchmark.features import build_features

    projection = ['transaction_id', 'timestamp', 'buyer_id', 'supplier_id', 'amount', 'payment_terms_days',
                  'supplier_bank_account', 'supplier_category', 'buyer_country']
    rebuilt = build_features(state['frame'].loc[:, projection].copy())
    expected = rebuilt.loc[state['features'].index]
    pd.testing.assert_frame_equal(expected, state['features'], check_exact=False, rtol=1e-12, atol=1e-12)
    assert len(expected) == 20_000


def test_calibration_thresholds_and_selected_model_reproduce_from_calibration_only(frozen_bundles):
    state = frozen_bundles
    frame, splits = state['frame'], state['splits']
    calibration_ids = splits.index[splits.partition.eq('calibration')]
    labels_by_id = frame.set_index('transaction_id')['fraud_injected']
    calibration_labels = labels_by_id.loc[calibration_ids].to_numpy(dtype=int)
    results, thresholds = {}, state['syn_freeze']['thresholds']
    for name in thresholds:
        scores = state['calibration_predictions'][name + '_score'].to_numpy(dtype=float)
        assert state['calibration_predictions'].index.equals(calibration_ids)
        threshold, metrics = operating_point(calibration_labels, scores)
        assert threshold == pytest.approx(float(thresholds[name]), rel=1e-12, abs=1e-12)
        results[name] = metrics
        _assert_metric_values(metrics, state['syn_freeze']['calibration_results'][name])
    assert choose(results) == state['syn_freeze']['selected_model']


def test_business_controls_are_rescored_without_gold_labels(frozen_bundles):
    state = frozen_bundles
    from invoice_benchmark.controls import score_controls
    from invoice_benchmark.controls_source import load as load_controls

    inputs, purchase_orders, receipts, gold = load_controls(ROOT)
    # The rule scorer receives only the three operational input objects. Gold
    # is consulted after scoring solely to compare saved decisions.
    scored = score_controls(inputs, purchase_orders, receipts)
    assert len(scored) == len(gold) == 50
    saved = {item['record_id']: item for item in _json(CONTROL_OUTPUT / 'cases.json')}
    expected = {item['record_id']: item for item in gold}
    assert set(saved) == set(expected)
    for item in scored:
        record_id = item['record_id']
        assert item['decision'] == saved[record_id]['predicted_decision']
        assert item['decision'] in {'auto_approve', 'needs_review', 'reject'}
        assert saved[record_id]['expected_decision'] == expected[record_id]['expected_decision']
    assert state['control_report']['records'] == 50
