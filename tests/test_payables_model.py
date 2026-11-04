import numpy as np
import pandas as pd
import pytest

from payables_model import core, features, metrics, worlds
from finrca_benchmark.core import write_once


def test_evaluation_labels_map_outside_to_its_own_class():
    result = metrics.labels('synb2b', [(0, ''), (1, 'T2_invoice_cycling'), (1, 'T1_vendor_injection')])
    assert result.tolist() == [0, 1, 5]
    assert metrics.labels('finrca', [(1, 'F05_PAYMENT_WITHOUT_VALID_INVOICE'), (1, 'F12_ERP_PAYMENT_MISSING_FROM_BANK')]).tolist() == [2, 5]
    with pytest.raises(ValueError):
        metrics.labels('finrca', [(1, 'unknown')])


def test_local_source_features_ignore_labels_ids_and_future_history():
    raw = pd.DataFrame({'transaction_id': ['one', 'two'], 'timestamp': [1704067200, 1704153600],
                        'amount': [100., 110.], 'payment_terms_days': [30, 60]})
    a = features.syn_local(raw.assign(fraud_topology='ANSWER', fraud_injected=1), ['one'])
    b = features.syn_local(raw.iloc[:1].assign(fraud_topology='different'), ['one'])
    pd.testing.assert_frame_equal(a, b)
    assert list(a) == features.LOCAL
    assert a.loc['one', 'local__amount'] == 100
    assert not any('id' in c or 'fraud' in c for c in a)
    changed = raw.copy()
    changed.loc[0, 'amount'] = 1000
    assert features.syn_local(changed, ['one']).loc['one', 'local__amount'] == 1000


def test_missing_payment_evidence_causes_abstention_not_normal():
    p = np.array([[.01, .02, .9, .02, .02, .03]])
    syn = metrics.decode(p, ['synb2b'], .5)
    assert syn['decision'].tolist() == [-1]
    assert syn['available'].tolist() == [False]
    assert not syn['alarm'][0]
    fin = metrics.decode(p, ['finrca'], .5)
    assert fin['decision'].tolist() == [2] and fin['alarm'][0]
    m = metrics.summary(np.array([1]), p, ['synb2b'], .5)
    assert m['positive_abstentions'] == m['target_fn'] == 1
    assert m['target_recall'] == 0 and m['decision_coverage'] == 0


def test_target_precision_counts_normal_and_outside_workload_separately():
    p = np.array([[.01, .9, .02, .02, .02, .03]] * 3)
    m = metrics.summary([1, 0, 5], p, ['finrca'] * 3, .5, ['target', 'normal', 'outside'])
    assert m['target_tp'] == m['normal_false_alarms'] == m['outside_target_alarms'] == 1
    assert m['target_precision'] == pytest.approx(1 / 3)
    assert m['normal_cases'] == m['outside_cases'] == 1
    assert sum(sum(r) for r in m['confusion']) == 3


def test_typed_recall_does_not_credit_wrong_family_even_when_target_detected():
    p = np.array([[.01, .02, .9, .02, .02, .03]])
    m = metrics.summary([1], p, ['finrca'], .5)
    assert m['target_recall'] == 1
    assert m['families'][0]['typed_recall'] == 0
    assert m['families'][1]['typed_precision'] == 0


def test_capacity_uses_all_records_and_identity_ties_without_truth_filter():
    p = np.array([[.01, .9, .02, .02, .02, .03]] * 3)
    m = metrics.summary([1, 0, 5], p, ['finrca'] * 3, .5, ['z-target', 'a-normal', 'b-outside'])
    assert m['capacities'][0]['reviewed'] == 1
    assert m['capacities'][0]['target_found'] == 0
    assert m['capacities'][0]['normal_reviewed'] == 1


def test_threshold_selection_respects_off_target_alarms():
    # No possible threshold can separate identical target/OUTSIDE scores.
    p = np.array([[.01, .9, .02, .02, .02, .03]] * 12)
    y = np.array([1] * 6 + [5] * 6)
    point = metrics.choose_threshold([(y, p, ['finrca'] * 12)])
    assert point['precision_gate_met'] is False
    assert point['macro_precision'] <= .5


def test_test_world_generation_requires_frozen_models(tmp_path):
    out = tmp_path / 'outputs' / core.VERSION
    write_once(out / 'plan.json', {'code_sha256': {}})
    with pytest.raises(FileNotFoundError, match='freeze.json'):
        worlds.generate(tmp_path, 'synb2b', core.SOURCE_TEST[0], 'test')
    assert not (out / 'worlds').exists()


def test_plan_keeps_sources_classes_and_repeated_seed_samples_distinct():
    assert len(core.fits()) == 9
    assert len(core.CLASSES) == 6 and core.CLASSES[-1] == 'outside'
    assert not set(core.SOURCE_CAL + core.FIN_CAL) & set(core.SOURCE_TEST + core.FIN_TEST)
    assert len(features.LOCAL) == 16
