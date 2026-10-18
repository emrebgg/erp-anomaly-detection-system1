import json
from pathlib import Path

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import MinMaxScaler

from prospective_benchmark import core, source
from prospective_benchmark.pipeline import run, verify
from general_benchmark.source import digest


def test_single_partition_is_fixed_and_all_three_group_sets_disjoint():
    rng = np.random.RandomState(8)
    x = np.repeat(rng.normal(size=(180, 4)), 3, axis=0)
    y = np.repeat(np.arange(180) % 2, 3)
    data, again = core.partition(x, y), core.partition(x, y)
    for name in ['fit', 'cal', 'test']:
        np.testing.assert_array_equal(data[name + '_ids'], again[name + '_ids'])
        np.testing.assert_array_equal(data[name + '_x'], x[data[name + '_ids']])
        np.testing.assert_array_equal(data[name + '_y'], y[data[name + '_ids']])
    for a, b in [('fit', 'cal'), ('fit', 'test'), ('cal', 'test')]:
        assert not set(data[a + '_groups']) & set(data[b + '_groups'])


def test_fixed_policy_uses_only_fit_oof_and_29_base_fits(monkeypatch):
    calls = []
    class RecordedLR(LogisticRegression):
        def fit(self, x, y):
            calls.append(len(y))
            return super().fit(x, y)
    monkeypatch.setattr(core, 'model', lambda *_a: make_pipeline(MinMaxScaler(), RecordedLR(max_iter=200)))
    monkeypatch.setattr(core, 'estimator', lambda *_a: RecordedLR(max_iter=200))
    rng = np.random.RandomState(3)
    x, y, groups = rng.normal(size=(120, 4)), np.arange(120) % 2, np.arange(120)
    bundle = core.fit_suite(x, y, groups, 1)
    assert len(calls) == bundle['union_base_fits'] == 29
    assert calls.count(120) == 9
    assert bundle['chosen'] == 'cat'  # mocked members identical, tie goes first
    assert all(np.isfinite(v).all() for v in bundle['oof'].values())
    assert bundle['budgets']['default_CatB']['base_fits'] == 1
    assert bundle['budgets']['selected_single']['base_fits'] == 24
    scores = core.predict(bundle, x[:10])
    assert set(scores) == set(core.METHODS)
    np.testing.assert_array_equal(scores['selected_single'], scores[bundle['chosen']])
    np.testing.assert_allclose(scores['mean'], np.mean([scores[n] for n in core.MEMBERS], axis=0))


def test_bootstrap_preserves_shared_model_seed_rows_and_is_deterministic():
    predictions = {}
    for task in ['a', 'b', 'c', 'd']:
        predictions[task] = []
        for _ in [1, 2, 3]:
            y, groups = np.arange(60) % 3 == 0, np.arange(60)
            predictions[task].append({'y': y.astype(int), 'groups': groups,
                core.PRIMARY: y.astype(float), **{n: np.ones(60) * .5 for n in core.BASELINES}})
    first = core.baseline_bootstrap(predictions, 40)
    assert first == core.baseline_bootstrap(predictions, 40)
    assert first['lower_pp'] > 0 and first['valid_repeats'] == 40


def test_source_hash_and_schema_are_checked_before_use(tmp_path, monkeypatch):
    path = tmp_path / 'data/general_adbench/raw/fixture.npz'
    path.parent.mkdir(parents=True)
    np.savez(path, X=np.arange(16).reshape(8, 2), y=np.arange(8) % 2)
    entry = ('fixture.npz', 8, 2, 4, path.stat().st_size, digest(path))
    monkeypatch.setitem(source.DATASETS, 'fixture', entry)
    _, x, y = source.obtain(tmp_path, 'fixture')
    assert x.shape == (8, 2) and y.sum() == 4
    monkeypatch.setitem(source.DATASETS, 'fixture', (entry[0], 9, *entry[2:]))
    with pytest.raises(ValueError, match='schema'):
        source.obtain(tmp_path, 'fixture')
    path.write_bytes(b'changed')
    with pytest.raises(ValueError, match='source differs'):
        source.obtain(tmp_path, 'fixture')


def test_evaluate_requires_pretest_freeze(tmp_path):
    with pytest.raises(ValueError, match='Freeze ALL'):
        run(tmp_path, 'evaluate')


@pytest.mark.parametrize('changed', ['code.py', 'data.npz', 'out/model.joblib', 'out/report.json'])
def test_reader_rejects_tampered_evidence(tmp_path, changed):
    output = tmp_path / 'out'
    output.mkdir()
    for name in ['code.py', 'data.npz', 'out/model.joblib']:
        (tmp_path / name).write_bytes(b'fixture')
    (output / 'report.json').write_text(json.dumps({'version': 'test'}), encoding='utf8')
    manifest = {'code_sha256': {'code.py': digest(tmp_path / 'code.py')}, 'source_sha256': {'data.npz': digest(tmp_path / 'data.npz')},
        'files_sha256': {n: digest(output / n) for n in ['model.joblib', 'report.json']}}
    (output / 'manifest.json').write_text(json.dumps(manifest), encoding='utf8')
    assert verify(tmp_path, output)['version'] == 'test'
    (tmp_path / changed).write_bytes(b'changed')
    with pytest.raises(ValueError, match='evidence differs'):
        verify(tmp_path, output)
