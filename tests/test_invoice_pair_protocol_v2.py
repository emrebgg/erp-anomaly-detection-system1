import numpy as np
import pandas as pd
import pytest

from invoice_benchmark.pair_features_v2 import PAIR_COLUMNS
from invoice_benchmark.pair_models_v2 import COLUMNS, PairClassifier
from invoice_benchmark.pair_pipeline_v2 import PROTOCOL, topology_metrics
from invoice_benchmark.pair_protocol_v2 import GENERATOR_SHA256, REPLICA_ARGS, SEEDS


def test_fixed_protocol_discloses_seen_test_and_prespecifies_five_replica_seeds():
    assert len(set(SEEDS)) == len(SEEDS) == 5 and 42 not in SEEDS
    assert REPLICA_ARGS == {'n': 100000, 'fraud_rate': .015, 'span_days': 540, 'start': '2024-01-01'}
    assert len(GENERATOR_SHA256) == 64
    assert PROTOCOL['prior_test_seen'] and not PROTOCOL['independent_test']
    assert not PROTOCOL['replicas_used_for_selection'] and PROTOCOL['replicas_generated_after_freeze']
    assert PROTOCOL['selection_calibration_only'] and PROTOCOL['classifier_fit_train_only']
    assert len(COLUMNS) == 74 and len(PAIR_COLUMNS) == 22
    assert not {'fraud_injected', 'fraud_topology', 'transaction_id', 'invoice_id', 'buyer_id', 'supplier_id'} & set(COLUMNS)


def test_multiclass_scores_sum_all_non_normal_classes_without_topology_features():
    class Probabilities:
        classes_ = np.array([0, 1, 2, 3])

        def predict_proba(self, features):
            assert features.columns.tolist() == COLUMNS
            return np.array([[.4, .1, .2, .3], [.8, .1, .05, .05]])

    model = PairClassifier('pair_multiclass_d6', 'CPU')
    model.model = Probabilities()
    inputs = pd.DataFrame(0., index=range(2), columns=COLUMNS)
    inputs['fraud_topology'] = ['should not enter predictor', 'never']
    np.testing.assert_allclose(model.scores(inputs), [.6, .2])


def test_topology_metrics_keep_missing_normal_labels_and_count_all_positives():
    frame = pd.DataFrame({'fraud_topology': [pd.NA, 'T2_invoice_cycling', 'T2_invoice_cycling', pd.NA]}, dtype='string')
    metrics = topology_metrics(frame, np.array([True, True, False, False]))
    cycling = next(item for item in metrics if item['code'] == 'T2_invoice_cycling')
    assert cycling == {'code': 'T2_invoice_cycling', 'positives': 2, 'tp': 1, 'fn': 1, 'recall': .5}
    assert sum(item['positives'] for item in metrics) == 2
    assert all(item['recall'] is None for item in metrics if item['positives'] == 0)


def test_unknown_model_is_rejected():
    with pytest.raises(ValueError):
        PairClassifier('unregistered-model')
