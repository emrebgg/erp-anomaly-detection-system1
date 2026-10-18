import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from general_benchmark.source import digest
from learner_benchmark import core, pipeline


def test_contract_roles_and_strict_feature_allowlist():
    assert len(core.COLUMNS) == 74
    assert not {'fraud_injected', 'fraud_topology', 'transaction_id', 'buyer_id', 'supplier_id', 'network'}.intersection(core.COLUMNS)
    roles = [set(pipeline.TRAIN_SEEDS), set(pipeline.SELECTION_SEEDS), set(core.CALIBRATION_SEEDS), set(core.TEST_SEEDS)]
    assert all(not roles[i].intersection(roles[j]) for i in range(4) for j in range(i))
    assert not (set(core.CALIBRATION_SEEDS) | set(core.TEST_SEEDS)).intersection(range(2026101841, 2026101844))
    for method in ['lightgbm', 'xgboost']:
        assert core.PARAMETERS[method]['n_estimators'] == 1000
        assert core.PARAMETERS[method]['max_depth'] == 6 and core.PARAMETERS[method]['learning_rate'] == .04
    with pytest.raises(ValueError):
        core.estimator('catboost', 11)


def test_train_category_mapping_unknowns_and_label_exclusion():
    x = pd.DataFrame({name: [0., 1.] for name in core.COLUMNS})
    for name in core.CATEGORICAL_COLUMNS:
        x[name] = ['a', 'b']
    levels = core.categories(x)
    x.loc[0, 'buyer_country'] = 'unseen'
    x['fraud_injected'] = [1, 0]
    result = core.encoded(x, levels)
    assert list(result) == core.COLUMNS and pd.isna(result.buyer_country.iloc[0])
    assert result.buyer_country.cat.categories.tolist() == ['a', 'b']
    assert core.text(pd.Series(['T2_invoice_cycling', None], dtype='string')).tolist() == ['T2_invoice_cycling', '']


def test_cutoff_is_calibration_only_with_per_network_precision_gate():
    y = np.tile(np.r_[np.ones(20), np.zeros(80)], 2).astype(int)
    score = np.tile(np.r_[np.linspace(.99, .8, 20), np.linspace(.4, .01, 80)], 2)
    groups = np.repeat(['a', 'b'], 100)
    cuts, passed = core.operating_points(y, score, groups)
    assert passed
    for group in ['a', 'b']:
        mask = groups == group
        result = pipeline.evaluate(y[mask], score[mask], cuts['precision92'], np.where(y[mask], 'T2_invoice_cycling', ''))
        assert result['precision'] >= .92 and result['tp'] >= 10
    assert (score[y == 1] >= cuts['pooled_recall95']).mean() >= .95
    with pytest.raises(ValueError, match='Two aligned'):
        core.operating_points(y, score, np.repeat('a', len(y)))


def test_generation_requires_correct_role_and_completed_freeze(tmp_path):
    with pytest.raises(ValueError, match='Unregistered'):
        pipeline.generated(tmp_path, tmp_path, core.TEST_SEEDS[0], 'calibration')
    with pytest.raises(FileNotFoundError):
        pipeline.generated(tmp_path, tmp_path, core.TEST_SEEDS[0], 'test')


def test_native_categorical_learners_survive_serialization(tmp_path):
    rng = np.random.default_rng(42)
    x = pd.DataFrame(rng.normal(size=(200, len(core.COLUMNS))), columns=core.COLUMNS)
    for name in core.CATEGORICAL_COLUMNS:
        x[name] = np.where(np.arange(len(x)) % 2, 'a', 'b')
    y = (x.log_amount > 0).to_numpy(int)
    levels = core.categories(x)
    for method in ['lightgbm', 'xgboost']:
        model = core.estimator(method, 11).set_params(n_estimators=3, max_depth=2)
        model.fit(core.encoded(x, levels), y)
        path = tmp_path / core.model_file(11, method)
        if method == 'xgboost':
            model.save_model(path)
        else:
            joblib.dump(model, path)
        restored = pipeline.load_model(tmp_path, 11, method)
        np.testing.assert_allclose(core.predict(restored, method, x, levels), core.predict(model, method, x, levels), atol=1e-7)


def test_registration_metadata_is_bound_to_code_and_all_roles():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/benchmarks' / core.VERSION
    plan = json.loads((folder / 'plan.json').read_text())
    assert plan['selection_rows'] == 200000 and plan['independent_calibration_rows'] == 200000
    assert plan['test_seeds'] == core.TEST_SEEDS and plan['calibration_seeds'] == core.CALIBRATION_SEEDS
    assert plan['parent_manifest_sha256'] == digest(root / 'docs/benchmarks/matched_repeat_v1/manifest.json')
    assert plan['parameters'] == core.PARAMETERS
    for name, sha in plan['code_sha256'].items():
        assert digest(root / name) == sha, name
    if (folder / 'manifest.json').exists():
        manifest = json.loads((folder / 'manifest.json').read_text())
        for path in folder.glob('*.json'):
            if path.name != 'manifest.json':
                assert digest(path) == manifest['files_sha256'][path.name]
