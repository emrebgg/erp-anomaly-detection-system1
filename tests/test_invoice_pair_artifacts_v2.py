"""Optional local replay audits of actual model files and every fresh network."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from invoice_benchmark.features import build_features
from invoice_benchmark.metrics import evaluate, operating_point
from invoice_benchmark.pair_features_v2 import PAIR_COLUMNS, build_pair_features
from invoice_benchmark.pair_integrity_v2 import verify
from invoice_benchmark.pair_pipeline_v2 import predictors, topology_metrics
from invoice_benchmark.pair_protocol_v2 import SEEDS
from invoice_benchmark.pipeline import choose
from invoice_benchmark.source import SOURCE_PATH

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'outputs/synb2b_pairs_v2'


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def compare(actual, expected):
    for name in ('records', 'positives', 'tp', 'fp', 'fn', 'tn', 'alarms', 'both_90_targets_met'):
        assert actual[name] == expected[name], name
    for name in ('precision', 'recall', 'f1', 'average_precision'):
        assert actual[name] == pytest.approx(expected[name], rel=1e-12, abs=1e-12), name


@pytest.fixture(scope='module')
def bundle():
    if not (OUTPUT / 'manifest.json').exists():
        pytest.skip('Local v2 models/generated records are not distributed in Git')
    manifest = verify(ROOT)
    frozen, report = read(OUTPUT / 'freeze.json'), read(OUTPUT / 'report.json')
    models = {'v1_frozen': joblib.load(ROOT / 'outputs/synb2b_v1' / frozen['parent_model']['name'])}
    models.update({name.removesuffix('.joblib'): joblib.load(OUTPUT / name) for name in frozen['models']})
    return manifest, frozen, report, models


def test_all_calibration_scores_cutoffs_and_model_selection_reproduce(bundle):
    _, frozen, report, models = bundle
    features = pd.read_parquet(OUTPUT / 'calibration_features.parquet')
    saved = pd.read_parquet(OUTPUT / 'calibration_predictions.parquet')
    raw = pd.read_parquet(ROOT / SOURCE_PATH).set_index('transaction_id').loc[features.index]
    selected_metrics = {}
    for name, model in models.items():
        scores = model.scores(features)
        np.testing.assert_allclose(scores, saved[name + '_score'], atol=1e-12, rtol=1e-12)
        if name != 'v1_frozen':
            threshold, metric = operating_point(raw.fraud_injected, scores)
            assert threshold == pytest.approx(frozen['thresholds'][name], abs=1e-12)
        else:
            metric = evaluate(raw.fraud_injected, scores, frozen['thresholds'][name])
        compare(metric, frozen['calibration_results'][name])
        selected_metrics[name] = metric
    assert choose(selected_metrics) == report['selected_model']


def test_seen_period_pair_features_and_every_reference_are_causal(bundle):
    _, _, report, models = bundle
    raw = pd.read_parquet(ROOT / SOURCE_PATH)
    pair, evidence = build_pair_features(predictors(raw))
    features = pd.read_parquet(OUTPUT / 'features.parquet')
    pd.testing.assert_frame_equal(pair.loc[features.index], features[PAIR_COLUMNS])
    pd.testing.assert_frame_equal(evidence.loc[features.index], pd.read_parquet(OUTPUT / 'pair_evidence.parquet'))
    source = raw.set_index('transaction_id')
    for identity, row in evidence.loc[features.index].iterrows():
        for reference in row.dropna():
            assert source.loc[reference, 'timestamp'] < source.loc[identity, 'timestamp']
            assert source.loc[reference, 'buyer_id'] == source.loc[identity, 'buyer_id']
            assert source.loc[reference, 'supplier_id'] == source.loc[identity, 'supplier_id']
    saved = pd.read_parquet(OUTPUT / 'predictions.parquet')
    for entry in report['all_model_results']:
        scores = models[entry['name']].scores(features)
        np.testing.assert_allclose(scores, saved[entry['name'] + '_score'], atol=1e-12, rtol=1e-12)
        compare(evaluate(source.loc[features.index].fraud_injected, scores, entry['threshold']), entry['metrics'])


def test_all_five_fresh_networks_replay_pair_features_scores_and_complete_metrics(bundle):
    _, frozen, report, models = bundle
    for item in report['replications']:
        folder = OUTPUT / 'replicas' / str(item['seed'])
        raw = pd.read_parquet(folder / 'source.parquet')
        features = pd.read_parquet(folder / 'features.parquet')
        saved = pd.read_parquet(folder / 'predictions.parquet')
        assert raw.transaction_id.tolist() == features.index.tolist() == saved.index.tolist()
        assert len(raw) == 100000 and int(raw.fraud_injected.sum()) == 1500
        actual, _ = build_pair_features(predictors(raw))
        pd.testing.assert_frame_equal(actual, features[PAIR_COLUMNS])
        if item['seed'] == SEEDS[0]:
            # The inherited 52-feature path is also recomputed on a fresh network.
            base = build_features(predictors(raw))
            pd.testing.assert_frame_equal(base, features[base.columns])
        for name, model in models.items():
            scores = model.scores(features)
            np.testing.assert_allclose(scores, saved[name + '_score'], atol=1e-12, rtol=1e-12)
            metric = evaluate(raw.fraud_injected, scores, frozen['thresholds'][name])
            compare(metric, item['all_rows_metrics'][name])
        assert topology_metrics(raw, saved[report['selected_model'] + '_flag']) == item['all_rows_topologies']
        assert topology_metrics(raw, saved['v1_frozen_flag']) == item['baseline_topologies']
