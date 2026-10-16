"""Optional full-bundle replay. Raw networks/models are deliberately not in Git."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from invoice_benchmark.augmentation_integrity_v3 import verify
from invoice_benchmark.augmentation_metrics_v3 import grouped_metrics, grouped_operating_point, select_candidate
from invoice_benchmark.augmentation_models_v3 import PARAMETERS, candidate_scores
from invoice_benchmark.augmentation_pipeline_v3 import features_and_evidence
from invoice_benchmark.augmentation_protocol_v3 import ROLES
from invoice_benchmark.augmentation_service_v3 import AugmentedInvoiceService
from invoice_benchmark.metrics import evaluate
from invoice_benchmark.pair_pipeline_v2 import topology_metrics
from invoice_benchmark.source import SOURCE_PATH, chronological_split, load

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'outputs/synb2b_augmented_v3'
pytestmark = pytest.mark.skipif(not (OUTPUT / 'manifest.json').exists(), reason='Local V3 generated networks/models are not distributed in Git')


@pytest.fixture(scope='module')
def bundle():
    manifest = verify(ROOT, OUTPUT)
    frozen = json.loads((OUTPUT / 'freeze.json').read_text(encoding='utf8'))
    report = json.loads((OUTPUT / 'report.json').read_text(encoding='utf8'))
    models = {name: joblib.load(OUTPUT / (name + '.joblib')) for name in PARAMETERS}
    models['v2_frozen'] = joblib.load(ROOT / 'outputs/synb2b_pairs_v2' / frozen['parent_model']['name'])
    return manifest, frozen, report, models


def test_calibration_scores_thresholds_groups_and_selection_replay(bundle):
    _, frozen, _, models = bundle
    features = pd.read_parquet(OUTPUT / 'calibration_features.parquet')
    targets = pd.read_parquet(OUTPUT / 'calibration_targets.parquet')
    predictions = pd.read_parquet(OUTPUT / 'calibration_predictions.parquet')
    training = pd.read_parquet(OUTPUT / 'train_targets.parquet')
    assert features.index.equals(targets.index) and features.index.equals(predictions.index)
    assert len(training) == 360000 and training.index.is_unique and int(training.fraud_injected.sum()) == 4995
    assert training.network.value_counts().to_dict() == {'2026101611': 100000, '2026101612': 100000, '2026101613': 100000, 'original': 60000}
    original = load(ROOT / SOURCE_PATH)
    assignment, _ = chronological_split(original)
    expected_ids = assignment.index[assignment.eq('train')]
    actual_original = training[training.network.eq('original')]
    assert actual_original.index.tolist() == [f'original:{identity}' for identity in expected_ids]
    np.testing.assert_array_equal(actual_original.fraud_injected, original.set_index('transaction_id').loc[expected_ids].fraud_injected)
    assert len(features) == 200000 and set(targets.network) == set(map(str, ROLES['calibration']))
    assert not set(features.index) & set(training.index)
    results = {}
    for name, values in candidate_scores(models, features).items():
        np.testing.assert_allclose(values, predictions[name + '_score'], atol=1e-12, rtol=0)
        if name == 'v2_frozen':
            threshold = frozen['thresholds'][name]
            result = grouped_metrics(targets.fraud_injected, values, targets.network, threshold)
        else:
            threshold, result = grouped_operating_point(targets.fraud_injected, values, targets.network)
        assert threshold == pytest.approx(frozen['thresholds'][name], abs=1e-12)
        assert result == frozen['calibration_metrics'][name]
        np.testing.assert_array_equal(values >= threshold, predictions[name + '_flag'])
        results[name] = result
    assert select_candidate(results) == frozen['selected_model']


def test_every_fresh_network_all_models_and_pooled_metrics_replay(bundle):
    _, frozen, report, models = bundle
    labels, by_model, raw_frames = [], {name: [] for name in frozen['thresholds']}, []
    for seed in ROLES['test']:
        folder = OUTPUT / 'networks' / str(seed)
        raw = pd.read_parquet(folder / 'source.parquet')
        features = pd.read_parquet(folder / 'features.parquet')
        predictions = pd.read_parquet(folder / 'predictions.parquet')
        item = json.loads((folder / 'report.json').read_text(encoding='utf8'))
        assert len(raw) == 100000 and int(raw.fraud_injected.sum()) == 1500
        assert raw.transaction_id.tolist() == features.index.tolist()
        assert features.index.equals(predictions.index)
        for name, scores in candidate_scores(models, features).items():
            threshold = frozen['thresholds'][name]
            np.testing.assert_allclose(scores, predictions[name + '_score'], atol=1e-12, rtol=0)
            np.testing.assert_array_equal(scores >= threshold, predictions[name + '_flag'])
            assert evaluate(raw.fraud_injected, scores, threshold) == item['all_rows_metrics'][name]
            by_model[name].append(scores)
        assert topology_metrics(raw, predictions[frozen['selected_model'] + '_flag']) == item['all_rows_topologies']
        assert topology_metrics(raw, predictions['v2_frozen_flag']) == item['baseline_topologies']
        labels.append(raw.fraud_injected.to_numpy())
        raw_frames.append(raw[['fraud_topology', 'fraud_injected']])
    for result in report['all_model_results']:
        name = result['name']
        actual = evaluate(np.concatenate(labels), np.concatenate(by_model[name]), frozen['thresholds'][name])
        assert actual == result['metrics']
        if name == report['selected_model']: assert actual == report['test_metrics']
    assert report['test_metrics']['records'] == 500000 and report['test_metrics']['positives'] == 7500
    assert topology_metrics(pd.concat(raw_frames, ignore_index=True),
        np.concatenate(by_model[report['selected_model']]) >= report['selected_threshold']) == report['topologies']


def test_independent_feature_histories_recompute_in_each_role(bundle):
    for seeds in ROLES.values():
        folder = OUTPUT / 'networks' / str(seeds[0])
        raw = pd.read_parquet(folder / 'source.parquet')
        features, evidence = features_and_evidence(raw)
        pd.testing.assert_frame_equal(features, pd.read_parquet(folder / 'features.parquet'))
        if (folder / 'pair_evidence.parquet').exists():
            pd.testing.assert_frame_equal(evidence, pd.read_parquet(folder / 'pair_evidence.parquet'))
        indexed = raw.set_index('transaction_id')
        for column in evidence:
            keys = evidence[column].dropna()
            current = indexed.loc[keys.index]
            prior = indexed.loc[keys.to_numpy()]
            assert np.all(prior.timestamp.to_numpy() < current.timestamp.to_numpy())
            assert np.array_equal(prior.buyer_id.to_numpy(), current.buyer_id.to_numpy())
            assert np.array_equal(prior.supplier_id.to_numpy(), current.supplier_id.to_numpy())


def test_service_preserves_all_denominators_namespaces_and_earlier_evidence(bundle):
    manifest, _, report, _ = bundle
    service = AugmentedInvoiceService(ROOT)
    assert service.metadata()['analysis_id'] == manifest['analysis_id']
    assert service.cases(page_size=1)['total'] == 500000
    for outcome in ('tp', 'fp', 'fn', 'tn'):
        cases = service.cases(outcome=outcome, page_size=1)
        assert cases['total'] == report['test_metrics'][outcome]
        if cases['items']:
            event = cases['items'][0]
            assert event['network_seed'] in ROLES['test']
            assert event['transaction_id'] == f"{event['network_seed']}:{event['source_transaction_id']}"
    cases = service.cases(outcome='tp', topology='T2_invoice_cycling', page_size=1)
    detail = service.evidence(cases['items'][0]['transaction_id'])
    assert len(detail['features']) == 74
    ref, event = detail['pair_reference'], detail['event']
    assert ref['causal_earlier'] and ref['age_days'] > 0
    assert ref['network_seed'] == event['network_seed']
    assert ref['buyer_id'] == event['buyer_id'] and ref['supplier_id'] == event['supplier_id']
    assert event['supplier_bank_account'] == ref['supplier_bank_account']
    assert 'label' not in ref and 'topology' not in ref and 'fraud_injected' not in ref
