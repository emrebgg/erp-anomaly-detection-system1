"""Pre-test protocol guards for the SynB2B invoice experiment."""
import pandas as pd

from invoice_benchmark.features import build_features
from invoice_benchmark.metrics import evaluate, operating_point
from invoice_benchmark.pipeline import choose
from invoice_benchmark.source import chronological_split


def _source_rows():
    rows = []
    # Two rows at each timestamp deliberately put ties on both split boundaries.
    for timestamp in range(10):
        for within_time in range(2):
            index = timestamp * 2 + within_time
            rows.append({
                'transaction_id': f'TX{index:03d}', 'invoice_id': f'INV{index:03d}',
                'timestamp': timestamp, 'datetime_utc': f'2024-01-{timestamp + 1:02d}T00:00:00Z',
                'buyer_id': f'BUY{index % 3}', 'supplier_id': f'SUP{index % 4}',
                'amount': 100.0 + index, 'payment_terms_days': 30,
                'supplier_bank_account': f'BANK{index % 5}',
                'supplier_category': 'software', 'buyer_country': 'US',
                'supplier_age_days': float(index),
                'fraud_injected': int(index in {2, 7, 11, 16}),
                'fraud_topology': 'T2_invoice_cycling' if index in {2, 7, 11, 16} else pd.NA,
            })
    # A repeated observable input with contradictory labels exercises the audit,
    # and belongs to one timestamp group so it cannot cross the time boundary.
    duplicate = rows[7].copy()
    duplicate.update(transaction_id='TX020', invoice_id='INV020', fraud_injected=0, fraud_topology=pd.NA)
    rows.append(duplicate)
    return pd.DataFrame(rows)


def test_chronological_partitions_keep_equal_timestamps_together_and_audit_collisions():
    frame = _source_rows().sort_values(['timestamp', 'transaction_id'], kind='stable').reset_index(drop=True)
    assignment, audit = chronological_split(frame)

    membership = pd.DataFrame({'timestamp': frame.timestamp, 'partition': assignment.to_numpy()})
    assert membership.groupby('timestamp').partition.nunique().max() == 1
    times = {name: frame.loc[assignment.to_numpy() == name, 'timestamp'] for name in ('train', 'calibration', 'test')}
    assert times['train'].max() < times['calibration'].min()
    assert times['calibration'].max() < times['test'].min()
    assert [part['name'] for part in audit['partitions']] == ['train', 'calibration', 'test']
    assert audit['exact_input_duplicate_groups'] == 1
    assert audit['conflicting_label_groups'] == 1
    assert audit['history_protocol'].startswith('strictly earlier unlabelled events')


def test_features_ignore_future_rows_labels_and_generator_metadata():
    earlier = pd.DataFrame([
        {'transaction_id': 'TX1', 'timestamp': 100, 'buyer_id': 'B', 'supplier_id': 'S', 'amount': 100,
         'payment_terms_days': 30, 'supplier_bank_account': 'A', 'supplier_category': 'software', 'buyer_country': 'US',
         'fraud_injected': 0, 'fraud_topology': pd.NA, 'supplier_age_days': 9999},
        {'transaction_id': 'TX2', 'timestamp': 200, 'buyer_id': 'B', 'supplier_id': 'S', 'amount': 110,
         'payment_terms_days': 30, 'supplier_bank_account': 'A', 'supplier_category': 'software', 'buyer_country': 'US',
         'fraud_injected': 0, 'fraud_topology': pd.NA, 'supplier_age_days': 9999},
    ])
    future = pd.DataFrame([
        {'transaction_id': 'TX3', 'timestamp': 300, 'buyer_id': 'B', 'supplier_id': 'S', 'amount': 10000,
         'payment_terms_days': 1, 'supplier_bank_account': 'NEW', 'supplier_category': 'software', 'buyer_country': 'US',
         'fraud_injected': 1, 'fraud_topology': 'T5_wire_redirection', 'supplier_age_days': 0},
    ])

    before = build_features(earlier)
    combined = build_features(pd.concat([earlier, future], ignore_index=True))
    pd.testing.assert_frame_equal(before, combined.loc[before.index])
    assert 'fraud_injected' not in before.columns
    assert 'fraud_topology' not in before.columns
    assert 'supplier_age_days' not in before.columns


def test_metrics_keep_all_negatives_and_return_no_alarm_precision_as_null():
    result = evaluate([1, 1, 1, 0, 0], [.9, .8, .2, .7, .1], .5)
    assert (result['tp'], result['fp'], result['fn'], result['tn']) == (2, 1, 1, 1)
    assert result['precision'] == 2 / 3
    assert result['recall'] == 2 / 3
    assert result['alarms'] == 3

    no_alarms = evaluate([1, 0], [.1, .2], .9)
    assert no_alarms['alarms'] == 0
    assert no_alarms['precision'] is None
    assert no_alarms['both_90_targets_met'] is False


def test_calibration_operating_point_is_defined_from_supplied_calibration_rows():
    threshold, result = operating_point([1, 1, 0, 0], [.95, .8, .7, .1])
    assert 0 <= threshold <= 1
    assert result['records'] == 4
    assert (result['tp'] + result['fn'], result['fp'] + result['tn']) == (2, 2)
    # Threshold selection is deterministic for the calibration arrays; test
    # labels and scores are not an argument to this API.
    assert threshold == .8


def test_model_choice_prioritizes_both_90_percent_targets_over_higher_f1():
    selected = choose({
        'higher_f1_but_misses_gate': {
            'both_90_targets_met': False, 'precision': .89, 'recall': .99,
            'f1': .938, 'average_precision': .99,
        },
        'both_targets_met': {
            'both_90_targets_met': True, 'precision': .91, 'recall': .90,
            'f1': .905, 'average_precision': .91,
        },
    })
    assert selected == 'both_targets_met'


def test_calibration_selection_prefers_precision_gated_recall_then_f1_fallback():
    labels = [1] * 12 + [0] * 10
    scores = [.99, .97, .95, .93, .91, .89, .87, .85, .83, .81, .73, .70,
              .69, .65, .60, .55, .50, .45, .40, .35, .30, .25]
    selected, metrics = operating_point(labels, scores)
    assert selected == .70
    assert metrics['precision'] == 1.0
    assert metrics['recall'] == 1.0
    assert metrics['both_90_targets_met'] is True
