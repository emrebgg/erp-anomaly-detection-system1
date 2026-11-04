import numpy as np
import pandas as pd
import pytest

from payables_model_v3 import core, features, pipeline, worlds


def records():
    return pd.DataFrame({
        'transaction_id': ['a', 'b', 'c', 'd', 'e', 'f'],
        'timestamp': np.array([0, 2, 4, 4, 5, 8]) * 86400. + 1704067200.,
        'buyer_id': ['buyer'] * 6, 'supplier_id': ['supplier'] * 6,
        'amount': [100., 105., 101., 103., 102., 101.5],
        'payment_terms_days': [30.] * 6, 'supplier_bank_account': ['bank'] * 6,
        'supplier_category': ['cat'] * 6, 'buyer_country': ['TR'] * 6,
    })


def test_feature_values_and_strict_same_timestamp_batch():
    raw = records()
    x = features.build(raw)
    assert x.shape == (6, 16) and np.isfinite(x.to_numpy()).all()
    assert x.loc['a'].eq(0).all()
    assert x.loc['c', 'v3__gap_count'] == 1
    assert x.loc['d', 'v3__gap_count'] == 1
    assert x.loc['c', 'v3__second_known'] == 1
    assert x.loc['c', 'v3__second_age_days'] == 2
    assert x.loc['e', 'v3__gap_count'] == 2
    assert x.loc['e', 'v3__gap_cv'] == 0
    np.testing.assert_allclose(x.loc['c', 'v3__gap_margin'], 4 / 105 - 1 / 101)


def test_future_append_and_future_mutation_do_not_change_prefix():
    raw = records()
    prefix = raw[raw.timestamp < raw.timestamp.max()]
    expected = features.build(prefix)
    actual = features.build(raw).loc[expected.index]
    pd.testing.assert_frame_equal(expected, actual)
    raw.loc[raw.timestamp == raw.timestamp.max(), ['amount', 'payment_terms_days']] = [99999., 2.]
    pd.testing.assert_frame_equal(expected, features.build(raw).loc[expected.index])


def test_permutation_and_bijective_identifier_renaming():
    raw = records()
    expected = features.build(raw)
    pd.testing.assert_frame_equal(expected, features.build(raw.sample(frac=1, random_state=33)).loc[expected.index])
    renamed = raw.copy()
    renamed['transaction_id'] = ['z', 'y', 'x', 'w', 'v', 'u']
    renamed['buyer_id'], renamed['supplier_id'], renamed['supplier_bank_account'] = '99999', '00000', 'other-bank'
    np.testing.assert_array_equal(expected.to_numpy(), features.build(renamed).to_numpy())


def test_answers_and_unrelated_group_cannot_influence_sequence_features():
    raw = records()
    expected = features.build(raw)
    noisy = raw.assign(fraud_injected=1, fraud_topology='DUPLICATE', causal_graph='secret', answer='yes')
    pd.testing.assert_frame_equal(expected, features.build(noisy))
    unrelated = raw.assign(transaction_id=lambda x: 'other-' + x.transaction_id, buyer_id='unrelated', amount=999999.)
    pd.testing.assert_frame_equal(expected, features.build(pd.concat([raw, unrelated], ignore_index=True)).loc[expected.index])


def test_missing_values_and_duplicate_identity_fail_safely():
    raw = records()
    raw.loc[1, ['amount', 'payment_terms_days']] = np.nan
    raw.loc[2, 'buyer_id'] = None
    assert np.isfinite(features.build(raw).to_numpy()).all()
    assert features.build(raw).loc['c'].eq(0).all()
    raw.loc[1, 'transaction_id'] = 'a'
    with pytest.raises(ValueError, match='identities'):
        features.build(raw)


def test_window_boundaries_are_inclusive_and_strictly_past():
    raw = records().iloc[:2].copy()
    raw['timestamp'] = [1704067200., 1704067200. + 7 * 86400]
    assert features.build(raw).loc['b', 'v3__best_predecessor_known'] == 0
    # Best predecessor known is a property of the earlier candidate itself.
    # Two candidates on the boundary must still be present for second_known.
    first = raw.iloc[[0]].assign(transaction_id='extra', amount=101.)
    assert features.build(pd.concat([first, raw])).loc['b', 'v3__second_known'] == 1
    raw.loc[1, 'timestamp'] += 1.
    assert features.build(pd.concat([first, raw])).loc['b', 'v3__second_known'] == 0


def test_fixed_budget_fresh_roles_and_matched_hyperparameters():
    from payables_model_v2 import core as old
    assert len(list(core.fits())) == 6
    assert core.PARAMETERS == old.PARAMETERS
    assert set(core.cohorts('test')).isdisjoint(old.cohorts('test') + old.cohorts('calibration'))
    assert set(core.cohorts('calibration')).isdisjoint(core.cohorts('test'))
    assert not any(k == 'finrca' for k, _ in core.cohorts('calibration'))


def test_generation_stage_gates(tmp_path):
    from finrca_benchmark.core import write_once
    write_once(tmp_path / 'outputs' / core.VERSION / 'plan.json', {'code_sha256': {}})
    with pytest.raises(ValueError, match='selection'):
        worlds.generate(tmp_path, 'synb2b', core.SOURCE_CAL[0], 'calibration')
    with pytest.raises(FileNotFoundError):
        worlds.generate(tmp_path, 'synb2b', core.SOURCE_TEST[0], 'test')


def test_real_learners_accept_new_numeric_block_and_native_class_mapping():
    from catboost import CatBoostClassifier
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.pipeline import Pipeline
    from threadpoolctl import threadpool_limits
    from payables_model_v2.preprocessing import EmptyColumnFiller
    x = features.build(records())
    x['absent'] = np.nan
    y = np.array([0, 1, 4, 5, 1, 0])
    with threadpool_limits(limits=2):
        cb = CatBoostClassifier(iterations=2, depth=2, thread_count=2, verbose=False, allow_writing_files=False)
        cb.fit(x, y, sample_weight=np.ones(6))
        hgb = Pipeline([('empty_columns', EmptyColumnFiller()), ('classifier', HistGradientBoostingClassifier(max_iter=2, min_samples_leaf=1, early_stopping=False))])
        hgb.fit(x, y, classifier__sample_weight=np.ones(6))
        for model in [cb, hgb]:
            p = pipeline.v2.probabilities(model, x)
            assert p.shape == (6, 6)
            np.testing.assert_allclose(p.sum(axis=1), 1.)
            assert (p[:, 2:4] == 0).all()


def test_test_prediction_locks_all_scores_without_reading_labels(tmp_path, monkeypatch):
    from finrca_benchmark.core import write_once, read
    out = tmp_path / 'outputs' / core.VERSION
    cohort = 'synb2b_123'
    folder = out / 'worlds' / cohort
    folder.mkdir(parents=True)
    write_once(folder / 'generation.json', {'test': True})
    matrix = out / 'matrices' / cohort
    matrix.mkdir(parents=True)
    x = pd.DataFrame({'a': [1.]}, index=['record'])
    x.to_parquet(matrix / 'features.parquet')
    fits = {'rhythm_catboost_11': {'features': ['a']}}
    write_once(out / 'freeze.json', {'fits': fits})
    monkeypatch.setattr(pipeline, 'locked', lambda _: (tmp_path, out, {}, {'fits': fits}))
    monkeypatch.setattr(pipeline.core, 'cohorts', lambda _: [('synb2b', 123)])
    monkeypatch.setattr(pipeline.source, 'pinned', lambda _: (tmp_path, {}))
    monkeypatch.setattr(pipeline.source, 'modules', lambda _: {})
    monkeypatch.setattr(pipeline, 'world_frame', lambda *_: (x, folder))
    class FakeModel:
        classes_ = np.array([0, 1, 4, 5])
        def predict_proba(self, frame):
            return np.tile([.1, .7, .1, .1], (len(frame), 1))
    monkeypatch.setattr(pipeline, 'load', lambda *_: FakeModel())
    def forbidden(*_):
        raise AssertionError('Prediction phase cannot open evaluator labels')
    monkeypatch.setattr(pipeline.v1, 'target_labels', forbidden)
    pipeline.predict(tmp_path)
    lock = read(out / 'prediction_lock.json')
    assert len(lock['artifacts']) == 3
    assert (folder / 'predictions.parquet').exists()
    with pytest.raises(FileExistsError):
        pipeline.predict(tmp_path)


def test_evaluation_requires_full_prediction_lock(tmp_path, monkeypatch):
    from finrca_benchmark.core import write_once
    out = tmp_path / 'outputs' / core.VERSION
    write_once(out / 'freeze.json', {})
    monkeypatch.setattr(pipeline, 'locked', lambda _: (tmp_path, out, {}, {}))
    with pytest.raises(FileNotFoundError):
        pipeline.evaluate(tmp_path)
