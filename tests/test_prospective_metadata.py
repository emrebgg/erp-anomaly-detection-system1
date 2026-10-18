"""Committed source-free evidence validates clean CI without downloading or fitting."""
import json
from pathlib import Path

import pytest

from general_benchmark.source import digest
from prospective_benchmark.core import BASELINES, MEMBERS, METHODS, PRIMARY, SPLIT_SEED
from prospective_benchmark.pipeline import VERSION
from prospective_benchmark.source import DATASETS

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'docs/benchmarks' / VERSION


def load(name):
    return json.loads((FOLDER / name).read_text(encoding='utf8'))


def test_prospective_plan_and_pretest_freeze_bind_all_12_bundles():
    plan, freeze, manifest = load('plan.json'), load('freeze.json'), load('manifest.json')
    assert plan['primary_method'] == PRIMARY and plan['split_seed'] == SPLIT_SEED
    assert plan['model_seeds'] == [1, 2, 3] and set(plan['datasets']) == set(DATASETS)
    assert 'Not used in previous' in plan['source_status']
    assert freeze['plan_sha256'] == digest(FOLDER / 'plan.json')
    assert freeze['all_models_and_thresholds_frozen'] is True and freeze['test_scores_computed'] is False
    assert len(freeze['artifacts_sha256']) == 24
    assert plan['code_sha256'] == manifest['code_sha256']
    for name, checksum in plan['code_sha256'].items():
        assert digest(ROOT / name) == checksum
    for name in ['plan.json', 'freeze.json', 'report.json']:
        assert digest(FOLDER / name) == manifest['files_sha256'][name]
    for path in FOLDER.glob('*.fit.json'):
        assert digest(path) == manifest['files_sha256'][path.name] == freeze['artifacts_sha256'][path.name]


def test_all_sources_seeds_and_methods_retained_without_relabeling_winner():
    report = load('report.json')
    assert report['primary_method'] == PRIMARY and report['evaluation_status'] == 'first_project_evaluation_on_these_sources'
    assert len(report['runs']) == 12 and len(report['summary']) == 4
    for name in DATASETS:
        runs = [r for r in report['runs'] if r['dataset'] == name]
        assert sorted(r['seed'] for r in runs) == [1, 2, 3]
        summary = next(s for s in report['summary'] if s['dataset'] == name)
        for run in runs:
            assert set(run['fixed']) == set(run['calibrated']) == set(METHODS)
            assert run['audit'] == runs[0]['audit']
            assert run['audit']['sampled_rows'] == DATASETS[name][1]
            assert run['audit']['train_test_shared_input_groups'] == 0
            assert run['audit']['fit_calibration_shared_input_groups'] == 0
            assert run['audit']['calibration_test_shared_input_groups'] == 0
            checkpoint = load(f"{name}__{run['seed']}.fit.json")
            assert checkpoint['outer_test_unscored'] is True
            aps = {m: checkpoint['selection'][m]['oof_ap'] for m in MEMBERS}
            assert run['chosen'] == checkpoint['chosen'] == max(aps, key=aps.get)
            assert checkpoint['union_base_fits'] == 29 and checkpoint['meta_fits'] == 1
            for m in METHODS:
                assert checkpoint['calibration'][m]['recall'] >= .9
                assert checkpoint['thresholds'][m] == run['thresholds'][m] == run['calibrated'][m]['threshold']
                assert run['fixed'][m]['threshold'] == .5
                assert run['fixed'][m]['average_precision'] == run['calibrated'][m]['average_precision']
        for point in ['fixed', 'calibrated']:
            for m in METHODS:
                for key, value in summary['mean_metrics'][point][m].items():
                    assert value == pytest.approx(sum(r[point][m][key] for r in runs) / 3)
        best = max(BASELINES, key=lambda n: summary['mean_metrics']['fixed'][n]['average_precision'])
        assert summary['strongest_default'] == best
        delta = 100 * (summary['mean_metrics']['fixed'][PRIMARY]['average_precision'] - summary['mean_metrics']['fixed'][best]['average_precision'])
        assert summary['delta_vs_strongest_default_pp'] == pytest.approx(delta)


def test_predeclared_macro_gate_is_recomputed_including_negative_tasks():
    report = load('report.json')
    differences = [s['delta_vs_strongest_default_pp'] for s in report['summary']]
    assert report['macro_delta_pp'] == pytest.approx(sum(differences) / 4)
    expected = report['macro_delta_pp'] >= 1 and min(differences) > 0 and report['macro_bootstrap']['lower_pp'] > 0
    assert report['success_gate_passed'] == expected
    assert report['macro_bootstrap']['repeats'] == 1000 and report['macro_bootstrap']['valid_repeats'] >= 950
