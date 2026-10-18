import json
import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import MinMaxScaler

from benchmark_controls import core
from benchmark_controls.pipeline import run, verify
from general_benchmark.source import digest


def test_cutoff_uses_highest_threshold_and_includes_tied_scores():
    y = np.array([1, 1, 1, 1, 0, 0])
    scores = np.array([.9, .7, .7, .2, .7, .1])
    threshold = core.cutoff(y, scores, .75)
    assert threshold == .7
    metric = core.operating_metrics(y, scores, threshold)
    assert (metric['tp'], metric['fp'], metric['fn'], metric['tn']) == (3, 1, 1, 1)
    assert metric['recall'] == .75 and metric['review_fraction'] == pytest.approx(4 / 6)
    assert core.cutoff(y, scores, 1) == .2


@pytest.mark.parametrize('y,scores,target', [([1, 1], [.1, .2], .9), ([0, 1], [.1], .9),
    ([0, 1], [.1, float('nan')], .9), ([0, 1], [.1, 1.2], .9), ([0, 1], [.1, .2], 0)])
def test_invalid_calibration_data_rejected(y, scores, target):
    with pytest.raises(ValueError):
        core.cutoff(y, scores, target)


def test_three_group_partitions_align_labels_and_are_reproducible():
    rng = np.random.RandomState(4)
    x = np.repeat(rng.normal(size=(200, 4)), 3, axis=0)
    y = np.repeat(np.arange(200) % 2, 3)
    data, again = core.partition(x, y, 1), core.partition(x, y, 1)
    for prefix in ['fit', 'cal', 'test']:
        np.testing.assert_array_equal(data[prefix + '_ids'], again[prefix + '_ids'])
        np.testing.assert_array_equal(data[prefix + '_y'], y[data[prefix + '_ids']])
        np.testing.assert_array_equal(data[prefix + '_x'], x[data[prefix + '_ids']])
    for a, b in [('fit', 'cal'), ('fit', 'test'), ('cal', 'test')]:
        assert not set(data[a + '_groups']) & set(data[b + '_groups'])
        assert not set(data[a + '_ids']) & set(data[b + '_ids'])
    assert sorted(np.concatenate([data[p + '_ids'] for p in ['fit', 'cal', 'test']])) == list(range(len(y)))


def test_each_candidate_has_its_own_unfitted_scaler():
    one, two = core.model('cat', 1), core.model('cat', 1, {'depth': 8})
    assert one.steps[0][1] is not two.steps[0][1]
    assert not hasattr(one.steps[0][1], 'data_min_')
    assert two.steps[-1][1].get_params()['depth'] == 8
    assert core.model('svm', 1).steps[-1][1].steps[0][0] == 'standardscaler'


def test_shared_suite_fit_counts_selection_and_oof_coverage(monkeypatch):
    calls = []
    class RecordedLR(LogisticRegression):
        def fit(self, x, y):
            calls.append(len(y))
            return super().fit(x, y)
    monkeypatch.setattr(core, 'model', lambda *_a, **_k: make_pipeline(MinMaxScaler(), RecordedLR(max_iter=200)))
    rng = np.random.RandomState(8)
    x, y, groups = rng.normal(size=(120, 4)), np.arange(120) % 2, np.arange(120)
    bundle = core.fit_suite(x, y, groups, 1)
    # All mocked candidates identical: first wins ties, so no redundant full refits.
    assert bundle['union_base_fits'] == len(calls) == 54
    assert calls.count(120) == 4
    assert all(np.isfinite(scores).all() for scores in bundle['oof'].values())
    assert all(r['selected_candidate'] == 0 for r in bundle['selection'].values())
    assert bundle['budgets']['stack']['base_fits'] == 24
    assert bundle['budgets']['stack']['meta_fits'] == 1
    assert bundle['budgets']['tuned_cat']['base_fits'] == 21
    assert bundle['budgets']['tuned_best']['base_fits'] == 42
    predictions = core.predict(bundle, x[:12])
    np.testing.assert_allclose(predictions['mean'], np.column_stack([predictions[m] for m in core.MEMBERS]).mean(axis=1))
    np.testing.assert_array_equal(predictions['selected_member'], predictions[bundle['selected_member']])
    np.testing.assert_array_equal(predictions['tuned_best'], predictions[bundle['selected_tuned']])


def test_conditional_interval_is_paired_and_reproducible():
    runs = []
    for offset in [0, 5, 10]:
        groups = np.arange(40) + offset
        y = (groups % 3 == 0).astype(int)
        runs.append({'groups': groups, 'y': y, 'stack': y.astype(float), 'mean': np.ones(40) * .5})
    first = core.paired_interval(runs, 'mean', 40)
    assert first == core.paired_interval(runs, 'mean', 40)
    assert first['lower_pp'] > 0 and first['valid_repeats'] == 40


def test_evaluation_refuses_to_fit_or_score_without_freeze(tmp_path):
    with pytest.raises(ValueError, match='Fit and freeze ALL'):
        run(tmp_path, 'evaluate')


@pytest.mark.parametrize('changed', ['implementation.py', 'source.npz', 'outputs/weights.joblib', 'outputs/report.json'])
def test_control_reader_rejects_changed_code_data_weights_or_report(tmp_path, changed):
    output = tmp_path / 'outputs'
    output.mkdir()
    for name in ['implementation.py', 'source.npz', 'outputs/weights.joblib']:
        (tmp_path / name).write_bytes(b'fixture')
    (output / 'report.json').write_text(json.dumps({'version': 'test'}), encoding='utf8')
    manifest = {'code_sha256': {'implementation.py': digest(tmp_path / 'implementation.py')},
        'source_sha256': {'source.npz': digest(tmp_path / 'source.npz')},
        'files_sha256': {n: digest(output / n) for n in ['weights.joblib', 'report.json']}}
    (output / 'manifest.json').write_text(json.dumps(manifest), encoding='utf8')
    assert verify(tmp_path, output)['version'] == 'test'
    (tmp_path / changed).write_bytes(b'changed')
    with pytest.raises(ValueError, match='Control experiment differs'):
        verify(tmp_path, output)
