"""Leakage, threshold and evidence-additivity checks for the focus benchmark."""
import numpy as np
import pandas as pd
import pytest

from anomaly_focus.data import FEATURES, PAST_FEATURES, V, add_features, chronological_split
from anomaly_focus.model import STATE_DIR, best_f1_threshold, confusion, recall_threshold


def synthetic(n=600, seed=0):
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame(rng.normal(size=(n, 28)), columns=V)
    frame['Time'] = np.sort(rng.integers(0, 20000, n)).astype(float)
    frame['Amount'] = np.round(rng.exponential(40, n), 2)
    frame['Class'] = (rng.random(n) < 0.02).astype(int)
    frame.insert(0, 'tx_id', np.arange(n))
    return frame


def test_engineered_features_use_only_the_past():
    frame = synthetic()
    base = add_features(frame, scale_rows=120)
    changed = frame.copy()
    changed.loc[400:, V] = changed.loc[400:, V] * 7 + 3        # rewrite the future
    changed.loc[400:, 'Amount'] = 9999.0
    changed.loc[400:, 'Class'] = 1                              # and its labels
    after = add_features(changed, scale_rows=120)
    pd.testing.assert_frame_equal(base.loc[:399, PAST_FEATURES], after.loc[:399, PAST_FEATURES])


def test_labels_do_not_change_features():
    frame = synthetic()
    flipped = frame.copy(); flipped['Class'] = 1 - flipped['Class']
    pd.testing.assert_frame_equal(add_features(frame)[FEATURES], add_features(flipped)[FEATURES])


def test_split_is_chronological_and_complete():
    cut, blocks = chronological_split(1000)
    assert cut == 800
    joined = np.concatenate(blocks)
    assert (joined == np.arange(800)).all()
    assert all(b[0] > a[-1] for a, b in zip(blocks, blocks[1:]))


def test_threshold_helpers():
    y = np.array([0, 0, 0, 1, 0, 1, 1, 1])
    s = np.array([0.1, 0.2, 0.3, 0.35, 0.4, 0.8, 0.9, 0.95])
    t = recall_threshold(y, s, 0.75)
    assert confusion(y, s >= t)['recall'] >= 0.75
    assert t == 0.8
    assert best_f1_threshold(y, s) in s
    c = confusion(y, s >= 0.5)
    assert (c['tp'], c['fp'], c['fn'], c['tn']) == (3, 0, 1, 4)


trained = pytest.mark.skipif(not (STATE_DIR / 'state.json').is_file(), reason='focus model not trained on this machine')


@trained
def test_evidence_is_exactly_additive_and_label_free():
    from anomaly_focus.evidence import focus
    f = focus()
    for case in f.queue(include_missed=True)[:5]:
        pack = f.pack(case['tx_id'])
        assert 'label' not in pack and 'Class' not in str(pack.keys())
        row = f.position[case['tx_id']]
        contrib, bias = f.contributions(row)
        assert abs(bias + contrib.sum() - f.test_margin[row - f.cut]) < 1e-3
        top = [abs(x['contribution']) for x in pack['factors']]
        assert top == sorted(top, reverse=True)


@trained
def test_reported_metrics_match_stored_scores():
    import json
    from anomaly_focus.evidence import focus
    f = focus()
    metrics = json.loads((STATE_DIR / 'state.json').read_text(encoding='utf-8'))
    y = f.label[f.cut:]
    for tier in ('high', 'review'):
        flag = f.test_margin >= metrics['thresholds'][tier]['log_odds']
        assert confusion(y, flag)['tp'] == metrics['test'][tier]['tp']
        assert confusion(y, flag)['fp'] == metrics['test'][tier]['fp']
    # The review rule was changed after a test look; the run must say so.
    assert metrics['protocol']['test_labels_used_for_selection'] is True
    assert metrics['protocol']['selection_disclosure']
