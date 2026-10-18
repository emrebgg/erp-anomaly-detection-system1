from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from repeat_benchmark import core, pipeline, service
from repeat_benchmark.features import build, EXTRA
from repeat_benchmark.metrics import evaluate, paired_recall
from invoice_benchmark.features import RAW_FIELDS


def installed():
    root = Path(__file__).resolve().parents[1]
    if not (root / 'outputs' / pipeline.VERSION / 'manifest.json').exists():
        pytest.skip('Full repeat source/models not installed')
    return root


def test_local_repeat_all_sources_predictions_metrics_and_training_roles_replay():
    root = installed()
    report = pipeline.verify(root)
    folder = root / 'outputs' / pipeline.VERSION
    raw, x = pipeline.source(root)
    pd.testing.assert_frame_equal(build(raw[['transaction_id', *RAW_FIELDS]]), x[EXTRA])
    for cohort in report['cohorts']:
        if cohort['cohort'] == 'seen_source':
            source, features = raw.iloc[70000:], x.iloc[70000:]
        else:
            seed = int(cohort['cohort'].split('_')[-1])
            source = pd.read_parquet(folder / f'networks/{seed}/source.parquet')
            features = pd.read_parquet(folder / f'networks/{seed}/features.parquet')
            # These16 features recompute from raw observations, without labels.
            pd.testing.assert_frame_equal(build(source[['transaction_id', *RAW_FIELDS]]), features[EXTRA])
        for seed in core.SEEDS:
            bundle = joblib.load(folder / f'{seed}.joblib')
            np.testing.assert_array_equal(bundle['source_train_ids'], raw.transaction_id.iloc[:50000].to_numpy())
            scores = core.predict(bundle, features)
            run = next(r for r in cohort['runs'] if r['seed'] == seed)
            with np.load(folder / f"{cohort['cohort']}_{seed}.npz", allow_pickle=False) as saved:
                np.testing.assert_array_equal(saved['source_id'], source.transaction_id.to_numpy())
                assert int((saved['topology'] == core.T2).sum()) == cohort['t2_positives']
                for method, score in scores.items():
                    np.testing.assert_allclose(score, saved[method], atol=1e-12, rtol=1e-12)
                    for point in core.POINTS:
                        assert evaluate(saved['y'], saved[method], bundle['thresholds'][method][point], saved['topology']) == run['metrics'][point][method]
                np.testing.assert_array_equal(saved[core.PRIMARY], saved[report['chosen']])


def test_local_repeat_case_counts_and_native_explanations_for_tp_fp_fn():
    root = installed()
    for outcome in ['tp', 'fp', 'fn']:
        result = service.cases(root, outcome=outcome, limit=1)
        assert result['model_seed'] == 11 and result['point'] == 'precision_policy'
        if result['rows']:
            row = result['rows'][0]
            explanation = service.explanation(root, result['cohort'], row['transaction_id'])
            assert explanation['score'] == pytest.approx(row['score'])
            assert explanation['threshold'] == pytest.approx(row['threshold'])
            assert explanation['additivity_error'] < 1e-7
            assert len(explanation['features']) in [74, 90]
            assert not {'fraud_injected', 'fraud_topology', 'label'} & {f['feature'] for f in explanation['features']}
    with pytest.raises(LookupError):
        service.explanation(root, core.FRESH_SEEDS[0], 'absent')


def test_supplier_bootstrap_identical_models_has_exact_zero_delta():
    y = np.array([1, 0, 1, 0])
    run = {'groups': np.array(['a', 'a', 'b', 'b']), 'y': y,
        'topology': np.array([core.T2, '', core.T2, '']), 'primary': y == 1, 'control': y == 1}
    result = paired_recall([[run, run]], repeats=20)
    assert result['t2_recall']['low_pp'] == result['t2_recall']['high_pp'] == 0.
