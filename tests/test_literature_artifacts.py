"""Optional replay on all real frozen dataset splits; never retrains a model."""
import json
from pathlib import Path
import warnings

import joblib
import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from literature_benchmark.metrics import evaluate
from literature_benchmark.models import METHODS, PRIMARY
from literature_benchmark.pipeline import verify
from literature_benchmark.source import obtain, split

ROOT = Path(__file__).resolve().parents[1]


def test_all_frozen_models_replay_on_identical_source_holdouts():
    output = ROOT / 'outputs/adbench_supervised_literature_v1'
    if not (output / 'manifest.json').exists():
        pytest.skip('Full local literature experiment not installed')
    report = verify(ROOT, output)
    assert len(report['runs']) == 18
    for run in report['runs']:
        _, x, y = obtain(ROOT, run['dataset'])
        data = split(x, y, run['seed'], run['mode'])
        stem = f"{run['dataset']}__{run['mode']}__{run['seed']}"
        with np.load(output / (stem + '.npz'), allow_pickle=False) as saved:
            np.testing.assert_array_equal(saved['source_id'], data['test_ids'])
            np.testing.assert_array_equal(saved['y'], data['test_y'])
            np.testing.assert_array_equal(saved['groups'], data['test_groups'])
            for name in METHODS:
                model = joblib.load(output / f'{stem}__{name}.joblib')
                with warnings.catch_warnings():
                    warnings.filterwarnings('ignore', message='X does not have valid feature names')
                    scores = model.predict_proba(data['test_x'])[:, 1]
                np.testing.assert_allclose(saved[name], scores, rtol=1e-12, atol=1e-12)
                assert evaluate(saved['y'], scores) == run['metrics'][name]
                if name == PRIMARY:
                    for train, valid in model.cv:
                        assert not set(data['train_groups'][train]) & set(data['train_groups'][valid])
        if run['mode'] == 'group_holdout':
            assert run['audit']['train_test_shared_input_groups'] == 0


def test_predeclared_gate_is_recomputed_without_changing_test_winner():
    output = ROOT / 'outputs/adbench_supervised_literature_v1'
    if not (output / 'manifest.json').exists():
        pytest.skip('Full local literature experiment not installed')
    report = verify(ROOT, output)
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf8'))
    assert frozen['selected_method'] == PRIMARY and frozen['threshold'] == .5
    assert frozen['test_scores_computed'] is False
    primary = next(row for row in report['summary'] if row['dataset'] == 'fault' and row['mode'] == 'adbench_style')
    passed = primary['delta_vs_strongest_reproduced_pp'] >= 1 and min(primary['per_seed_delta_vs_fixed_strongest_pp']) > 0 and primary['bootstrap']['lower_pp'] > 0
    assert report['success_gate_passed'] == passed
    for run in report['runs']:
        assert run['metrics'][PRIMARY]['threshold'] == .5
