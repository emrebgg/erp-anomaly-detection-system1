import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from general_benchmark.source import digest
from matched_repeat import core, pipeline
from repeat_benchmark.metrics import evaluate

ROOT = Path(__file__).resolve().parents[1]


def test_matched_contract_has_equal_budget_and_disjoint_roles():
    assert core.PARAMETERS['iterations'] == 1000 and core.PARAMETERS['depth'] == 6
    assert core.PARAMETERS['learning_rate'] == .04 and core.PARAMETERS['task_type'] == 'GPU'
    assert len(core.FEATURES['control74']) == 74 and len(core.FEATURES['repeat90']) == 90
    assert core.FEATURES['repeat90'][:74] == core.FEATURES['control74']
    forbidden = {'fraud_injected', 'fraud_topology', 'transaction_id', 'buyer_id', 'supplier_id', 'network'}
    assert not forbidden.intersection(core.ALL_COLUMNS)
    core.validate_roles(pipeline.TRAIN_SEEDS, pipeline.CALIBRATION_SEEDS)
    with pytest.raises(ValueError, match='overlap'):
        core.validate_roles(core.FRESH_SEEDS, pipeline.CALIBRATION_SEEDS)
    assert not set(core.FRESH_SEEDS).intersection([2026101831, 2026101832, 2026101833, *range(2026101621, 2026101626)])


def test_nullable_text_preserves_full_topology_and_fitting_rejects_wrong_rows():
    values = pd.Series(['T2_invoice_cycling', None, 'normal'], dtype='string')
    assert core.text(values).tolist() == ['T2_invoice_cycling', '', 'normal']
    with pytest.raises(ValueError, match='360000'):
        core.fit(pd.DataFrame(index=range(100)), np.tile([0, 1], 50), 'repeat90', 11)
    with pytest.raises(ValueError, match='identity'):
        core.predict(SimpleNamespace(feature_names_=['fraud_injected']), pd.DataFrame(), 'control74')


def test_fresh_generation_rejects_missing_or_incomplete_freeze(tmp_path):
    with pytest.raises(FileNotFoundError):
        pipeline.fresh(tmp_path, tmp_path, core.FRESH_SEEDS[0])
    (tmp_path / 'freeze.json').write_text('{"all_six_models_frozen_before_test_generation": false}')
    with pytest.raises(ValueError, match='incomplete'):
        pipeline.fresh(tmp_path, tmp_path, core.FRESH_SEEDS[0])


def test_registered_metadata_binds_source_code_parents_and_unequivocal_scope():
    folder = ROOT / 'docs/benchmarks' / core.VERSION
    plan = json.loads((folder / 'plan.json').read_text(encoding='utf8'))
    assert plan['train_rows'] == 360000 and plan['calibration_rows'] == 200000
    assert plan['primary'] == 'repeat90' and plan['methods'] == core.METHODS
    assert plan['parameters'] == core.PARAMETERS and plan['model_seeds'] == core.SEEDS
    assert plan['fresh_seeds'] == core.FRESH_SEEDS and plan['fresh_requires_freeze']
    assert plan['parent_manifest_sha256'] == digest(ROOT / 'docs/benchmarks/synb2b_augmented_v3/manifest.json')
    assert 'not real companies' in ' '.join(plan['limits'])
    for path, sha in plan['code_sha256'].items():
        assert digest(ROOT / path) == sha, path
    if (folder / 'manifest.json').exists():
        manifest = json.loads((folder / 'manifest.json').read_text())
        for path in folder.glob('*.json'):
            if path.name != 'manifest.json':
                assert digest(path) == manifest['files_sha256'][path.name]


def test_local_matched_features_targets_fits_and_all_fresh_scores():
    folder = ROOT / 'outputs' / core.VERSION
    if not (folder / 'manifest.json').exists():
        pytest.skip('Matched fitted weights/full publisher sources not installed')
    import joblib
    report = pipeline.verify(ROOT)
    for role in ['train', 'calibration']:
        x = pd.read_parquet(folder / f'{role}_features.parquet')
        old = pd.read_parquet(ROOT / pipeline.PARENT / f'{role}_features.parquet')
        target = pd.read_parquet(ROOT / pipeline.PARENT / f'{role}_targets.parquet')
        pd.testing.assert_frame_equal(x[core.COLUMNS], old)
        assert x.index.equals(target.index) and x.index.is_unique
        networks = ['original', *pipeline.TRAIN_SEEDS] if role == 'train' else pipeline.CALIBRATION_SEEDS
        for network in networks:
            raw = pipeline.load(ROOT / pipeline.SOURCE_PATH) if network == 'original' else pd.read_parquet(ROOT / pipeline.PARENT / 'networks' / str(network) / 'source.parquet')
            # IDs repeat across networks; each network must start with its own
            # empty history, never inherit state from the previous network.
            replay = pipeline.build(raw.iloc[:1000][['transaction_id', *pipeline.RAW_FIELDS]])
            replay.index = pd.Index([f'{network}:{i}' for i in replay.index], name='transaction_id')
            pd.testing.assert_frame_equal(x.loc[replay.index, core.ALL_COLUMNS[74:]], replay)
    cal = pd.read_parquet(folder / 'calibration_features.parquet')
    target = pd.read_parquet(ROOT / pipeline.PARENT / 'calibration_targets.parquet')
    for seed in core.SEEDS:
        for method in core.METHODS:
            base = f'{seed}_{method}'
            model = joblib.load(folder / f'{base}.joblib')
            scores = core.predict(model, cal, method)
            with np.load(folder / f'{base}.calibration.npz', allow_pickle=False) as saved:
                np.testing.assert_allclose(scores, saved['score'], atol=1e-12, rtol=1e-12)
            cut, metrics = pipeline.grouped_operating_point(target.fraud_injected.to_numpy(int), scores, core.text(target.network))
            checkpoint = json.loads((folder / f'{base}.fit.json').read_text())
            assert cut == checkpoint['threshold'] and metrics == checkpoint['calibration']
    draws = []
    for cohort in report['cohorts']:
        net = folder / 'networks' / str(cohort['seed'])
        raw, x = pd.read_parquet(net / 'source.parquet'), pd.read_parquet(net / 'features.parquet')
        assert x.index.equals(pd.Index(raw.transaction_id, name='transaction_id'))
        # All 16 history features independently replayed for every fresh row.
        pd.testing.assert_frame_equal(x[core.ALL_COLUMNS[74:]], pipeline.build(raw[['transaction_id', *pipeline.RAW_FIELDS]]))
        pairs = []
        for run in cohort['runs']:
            decisions = {}
            with np.load(folder / f"{cohort['seed']}_{run['seed']}.npz", allow_pickle=False) as saved:
                np.testing.assert_array_equal(saved['y'], raw.fraud_injected.to_numpy(int))
                np.testing.assert_array_equal(saved['source_id'], core.text(raw.transaction_id))
                np.testing.assert_array_equal(saved['groups'], core.text(raw.supplier_id))
                np.testing.assert_array_equal(saved['topology'], core.text(raw.fraud_topology))
                for method in core.METHODS:
                    model = joblib.load(folder / f"{run['seed']}_{method}.joblib")
                    scores = core.predict(model, x, method)
                    np.testing.assert_allclose(scores, saved[method], atol=1e-12, rtol=1e-12)
                    cut = run['metrics'][method]['threshold']
                    assert evaluate(saved['y'], scores, cut, saved['topology']) == run['metrics'][method]
                    decisions[method] = scores >= cut
                pairs.append({'groups': saved['groups'], 'y': saved['y'], 'topology': saved['topology'],
                    'primary': decisions['repeat90'], 'control': decisions['control74']})
        draws.append(pairs)
    assert pipeline.paired_recall(draws, 1000) == report['paired_recall_delta']
    for method in core.METHODS:
        for key in pipeline.KEYS:
            assert np.isclose(report['macro'][method][key], np.mean([r['metrics'][method][key] for c in report['cohorts'] for r in c['runs']]))
    assert report['hypothesis_met'] == all(report['gates'].values())
