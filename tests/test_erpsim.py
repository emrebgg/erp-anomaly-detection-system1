from pathlib import Path
import json

import numpy as np
import pandas as pd
import pytest

from erp_benchmark.pipeline import load_run, features_only, MarginalRarity, select_threshold, EXPECTED, BENIGN


def test_metadata_and_labels_do_not_change_model_features():
    frame = pd.DataFrame({'vendor': ['V1'], 'amount': [100.], 'Label': ['NonFraud'], 'Belegnummer': ['1'], 'is_fraud': [False]})
    original = features_only(frame, ['vendor'], ['amount']).copy()
    frame['Label'], frame['Belegnummer'], frame['is_fraud'] = 'Fraud', '999', True
    pd.testing.assert_frame_equal(original, features_only(frame, ['vendor'], ['amount']))
    with pytest.raises(ValueError):
        features_only(frame, ['vendor', 'Label'], ['amount'])


def test_common_zero_amount_is_not_rare_but_unseen_vendor_is():
    frame = pd.DataFrame({'vendor': ['A'] * 100, 'amount': [0.] * 100})
    rarity = MarginalRarity().fit(frame, ['vendor'], ['amount'])
    normal = rarity.contributions(frame).iloc[0]
    changed = rarity.contributions(pd.DataFrame({'vendor': ['B'], 'amount': [100.]})).iloc[0]
    assert normal['amount'] == 0
    assert changed['vendor'] > normal['vendor'] and changed['amount'] > normal['amount']


def test_single_validation_positive_cannot_meet_precision_target():
    threshold, selection = select_threshold(np.array([0, 0, 1]), np.array([.1, .2, .9]))
    assert not selection['precision_target_met']
    assert selection['minimum_true_positives_for_precision_claim'] == 10
    assert threshold == .9


def test_threshold_can_meet_supported_precision_target():
    y = np.r_[np.zeros(80), np.ones(20)]
    scores = np.r_[np.linspace(0, .4, 80), np.linspace(.6, 1, 20)]
    threshold, selection = select_threshold(y, scores)
    assert selection['precision_target_met'] and selection['validation_recall'] == 1
    assert ((scores >= threshold) & (y == 0)).sum() == 0


def test_publisher_counts_benign_events_and_run_ids():
    raw = Path(__file__).resolve().parents[1] / 'data/erpsim/raw'
    if not (raw / 'normal_2.csv').exists():
        pytest.skip('ERPsim indirilmedi')
    identifiers = []
    for name, (rows, frauds) in EXPECTED.items():
        frame, cat, num = load_run(raw, name)
        assert len(frame) == rows and int(frame.is_fraud.sum()) == frauds
        assert frame.record_id.is_unique
        assert not set(cat + num) & {'Label', 'Belegnummer', 'Position', 'Erfassungsuhrzeit', 'Transaktionsart'}
        assert not frame.loc[frame.Label.isin(BENIGN), 'is_fraud'].any()
        identifiers.append(set(frame.record_id))
    assert all(identifiers[i].isdisjoint(identifiers[j]) for i in range(5) for j in range(i))


def test_saved_metrics_match_predictions_and_document_truth():
    out = Path(__file__).resolve().parents[1] / 'outputs/erpsim'
    if not (out / 'benchmark.json').exists():
        pytest.skip('ERPsim eğitilmedi')
    r = json.loads((out / 'benchmark.json').read_text(encoding='utf-8'))
    p = pd.read_parquet(out / 'predictions.parquet')
    assert len(p) == 37407 and int(p.is_fraud.sum()) == 86
    docs = p.groupby('document_id').is_fraud.max()
    assert docs.sum() == r['dataset']['files']['fraud_3.csv']['fraud_documents']
    for name, values in r['metrics'].items():
        flags = p[f'{name}_flag']
        assert int((flags & p.is_fraud).sum()) == values['tp']
        assert int((flags & ~p.is_fraud).sum()) == values['fp']
    assert not r['system2_used']


def test_external_benchmark_ui_and_catalog():
    from streamlit.testing.v1 import AppTest
    root = Path(__file__).resolve().parents[1]
    if not (root / 'outputs/erpsim/benchmark.json').exists():
        pytest.skip('ERPsim eğitilmedi')
    app = AppTest.from_file(str(root / 'app.py')).run(timeout=60)
    app.sidebar.checkbox[0].set_value(True).run(timeout=60)
    app.sidebar.selectbox[0].set_value('ERPsim · Yayıncı etiketli bağımsız test').run(timeout=60)
    assert not app.exception
    assert app.metric[0].value == '37.407'
    view = next(x for x in app.selectbox if x.label == 'Kayıt görünümü')
    view.set_value('Modelin kaçırdığı hileli satırlar').run(timeout=60)
    assert not app.exception
    app.sidebar.selectbox[0].set_value('Veri setleri · Araştırma ve kapsam').run(timeout=60)
    assert not app.exception
