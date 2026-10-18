import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score

from general_benchmark.source import digest
from learner_benchmark import core, pipeline


def test_local_frozen_fits_selection_cutoffs_new_networks_and_all_scores():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'outputs' / core.VERSION
    if not (folder / 'manifest.json').exists():
        pytest.skip('Full learner sources/weights not installed')
    report = pipeline.verify(root)
    levels = json.loads((folder / 'categories.json').read_text())
    selection = json.loads((folder / 'selection.json').read_text())
    cal = json.loads((folder / 'calibration.json').read_text())
    x = pd.read_parquet(root / pipeline.PARENT / 'train_features.parquet')
    assert core.categories(x) == levels
    selection_x = pd.read_parquet(root / pipeline.PARENT / 'calibration_features.parquet')
    selection_y = pd.read_parquet(root / pipeline.PARENT / 'calibration_targets.parquet')
    values = {m: [] for m in core.METHODS}
    for seed in core.SEEDS:
        assert digest(folder / core.model_file(seed, 'catboost')) == digest(root / f'outputs/matched_repeat_v1/{seed}_control74.joblib')
        for method in core.METHODS:
            scores = core.predict(pipeline.load_model(folder, seed, method), method, selection_x, levels)
            with np.load(folder / f'{seed}_{method}.selection.npz', allow_pickle=False) as saved:
                np.testing.assert_allclose(scores, saved['score'], atol=1e-12, rtol=1e-12)
            for group in pipeline.SELECTION_SEEDS:
                mask = selection_y.network.eq(str(group)).to_numpy(bool)
                values[method].append(average_precision_score(selection_y.fraud_injected.to_numpy(int)[mask], scores[mask]))
    means = {m: float(np.mean(v)) for m, v in values.items()}
    assert means == selection['mean_selection_ap']
    assert max(core.METHODS, key=lambda m: (means[m], -core.METHODS.index(m))) == report['selected_family']
    cal_x, cal_y, cal_top, cal_group = [], [], [], []
    for seed in [*core.CALIBRATION_SEEDS, *core.TEST_SEEDS]:
        net = folder / 'networks' / str(seed)
        raw = pd.read_parquet(net / 'source.parquet')
        x = pd.read_parquet(net / 'features.parquet')
        assert len(x) == 100000 and x.index.equals(pd.Index(raw.transaction_id, name='transaction_id'))
        inputs = raw.iloc[:2000][['transaction_id', *pipeline.RAW_FIELDS]]
        replay = pipeline.build_features(inputs).join(pipeline.build_pair_features(inputs)[0])[core.COLUMNS]
        pd.testing.assert_frame_equal(x.iloc[:2000], replay)
        if seed in core.CALIBRATION_SEEDS:
            cal_x.append(x)
            cal_y.append(raw.fraud_injected.to_numpy(int))
            cal_top.append(core.text(raw.fraud_topology))
            cal_group.append(np.repeat(str(seed), len(raw)))
    x, y, topology, groups = pd.concat(cal_x), np.concatenate(cal_y), np.concatenate(cal_top), np.concatenate(cal_group)
    for seed in core.SEEDS:
        for method in core.METHODS:
            scores = core.predict(pipeline.load_model(folder, seed, method), method, x, levels)
            with np.load(folder / f'{seed}_{method}.calibration.npz', allow_pickle=False) as saved:
                np.testing.assert_allclose(scores, saved['score'], atol=1e-12, rtol=1e-12)
            cuts, gate = core.operating_points(y, scores, groups)
            assert cuts == cal[str(seed)][method]['thresholds'] and gate == cal[str(seed)][method]['precision92_gate']
            for point in core.POINTS:
                assert pipeline.evaluate(y, scores, cuts[point], topology) == cal[str(seed)][method]['metrics'][point]
    draws = []
    for cohort in report['cohorts']:
        x = pd.read_parquet(folder / f"networks/{cohort['seed']}/features.parquet")
        raw = pd.read_parquet(folder / f"networks/{cohort['seed']}/source.parquet")
        pairs = []
        for run in cohort['runs']:
            with np.load(folder / f"{cohort['seed']}_{run['seed']}.npz", allow_pickle=False) as saved:
                np.testing.assert_array_equal(saved['source_id'], core.text(raw.transaction_id))
                np.testing.assert_array_equal(saved['y'], raw.fraud_injected.to_numpy(int))
                np.testing.assert_array_equal(saved['topology'], core.text(raw.fraud_topology))
                np.testing.assert_array_equal(saved['groups'], core.text(raw.supplier_id))
                decisions = {}
                for method in core.METHODS:
                    scores = core.predict(pipeline.load_model(folder, run['seed'], method), method, x, levels)
                    np.testing.assert_allclose(scores, saved[method], atol=1e-12, rtol=1e-12)
                    for point in core.POINTS:
                        cut = cal[str(run['seed'])][method]['thresholds'][point]
                        assert pipeline.evaluate(saved['y'], scores, cut, saved['topology']) == run['metrics'][point][method]
                    decisions[method] = scores >= cal[str(run['seed'])][method]['thresholds']['precision92']
                pairs.append({'groups': saved['groups'], 'y': saved['y'], 'topology': saved['topology'],
                    'primary': decisions[report['selected_family']], 'control': decisions['catboost']})
        draws.append(pairs)
    assert pipeline.paired_recall(draws, 1000) == report['paired_recall_delta']
    for point in core.POINTS:
        for method in core.METHODS:
            for key in pipeline.KEYS:
                assert np.isclose(report['macro'][point][method][key], np.mean([r['metrics'][point][method][key] for c in report['cohorts'] for r in c['runs']]))
    assert report['hypothesis_met'] == all(report['gates'].values())
