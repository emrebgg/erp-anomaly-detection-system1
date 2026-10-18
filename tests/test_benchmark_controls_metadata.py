"""Clean-clone audit using only committed aggregate evidence, no source data or weights."""
import json
from pathlib import Path

import pytest

from benchmark_controls.core import METHODS, GRID, MEMBERS
from benchmark_controls.pipeline import VERSION
from general_benchmark.source import digest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'docs/benchmarks' / VERSION


def load(name):
    return json.loads((FOLDER / name).read_text(encoding='utf8'))


def test_control_evidence_is_bound_to_code_and_pretest_freeze():
    plan, frozen, manifest = load('plan.json'), load('freeze.json'), load('manifest.json')
    assert plan['version'] == VERSION
    assert 'already seen' in plan['status'] and 'NOT' in plan['status']
    assert frozen['test_scores_computed'] is False and frozen['all_models_and_thresholds_frozen'] is True
    assert frozen['plan_sha256'] == digest(FOLDER / 'plan.json')
    assert len(frozen['artifacts_sha256']) == 18
    assert plan['code_sha256'] == manifest['code_sha256']
    for name, checksum in plan['code_sha256'].items():
        assert digest(ROOT / name) == checksum
    for name in ['plan.json', 'freeze.json', 'report.json']:
        assert digest(FOLDER / name) == manifest['files_sha256'][name]
    for path in FOLDER.glob('*.fit.json'):
        assert digest(path) == manifest['files_sha256'][path.name] == frozen['artifacts_sha256'][path.name]


def test_every_dataset_seed_and_negative_result_retained():
    report = load('report.json')
    assert report['primary_dataset'] == 'fault' and report['primary_comparator'] == 'tuned_best'
    assert len(report['runs']) == 9 and len(report['summary']) == 3
    assert 'success_gate_passed' not in report
    for dataset in ['fault', 'PageBlocks', 'Wilt']:
        runs = [r for r in report['runs'] if r['dataset'] == dataset]
        assert sorted(r['seed'] for r in runs) == [1, 2, 3]
        summary = next(s for s in report['summary'] if s['dataset'] == dataset)
        for run in runs:
            assert set(run['fixed']) == set(run['calibrated']) == set(METHODS)
            assert run['audit']['train_test_shared_input_groups'] == 0
            assert run['audit']['fit_calibration_shared_input_groups'] == 0
            assert run['audit']['calibration_test_shared_input_groups'] == 0
            assert run['audit']['fit_rows'] + run['audit']['calibration_rows'] == run['audit']['train_rows']
            for method in METHODS:
                assert run['fixed'][method]['threshold'] == .5
                assert run['calibrated'][method]['threshold'] == run['thresholds'][method]
                assert run['fixed'][method]['average_precision'] == run['calibrated'][method]['average_precision']
        for point in ['fixed', 'calibrated']:
            for method in METHODS:
                for key, value in summary['mean_metrics'][point][method].items():
                    assert value == pytest.approx(sum(r[point][method][key] for r in runs) / 3)
        for other, comparison in summary['stack_comparisons'].items():
            differences = [100 * (r['fixed']['stack']['average_precision'] - r['fixed'][other]['average_precision']) for r in runs]
            assert comparison['per_seed_delta_pp'] == pytest.approx(differences)
            assert comparison['delta_pp'] == pytest.approx(sum(differences) / 3)
            assert comparison['bootstrap']['valid_repeats'] >= 950


def test_training_only_selection_calibration_and_budget_accounting():
    for run in load('report.json')['runs']:
        checkpoint = load(f"{run['dataset']}__{run['seed']}.fit.json")
        assert checkpoint['outer_test_unscored'] is True
        assert checkpoint['thresholds'] == run['thresholds']
        member_ap = {n: checkpoint['selection'][n]['candidates'][0]['oof_ap'] for n in MEMBERS}
        assert run['selected_member'] == max(member_ap, key=member_ap.get)
        tuned_ap = {}
        for name in GRID:
            selection = checkpoint['selection'][name]
            aps = [candidate['oof_ap'] for candidate in selection['candidates']]
            assert len(aps) == 4 and selection['selected_candidate'] == max(range(4), key=aps.__getitem__)
            assert all(c['fit_count'] == 5 for c in selection['candidates'])
            tuned_ap['tuned_' + name] = max(aps)
        assert run['selected_tuned'] == max(tuned_ap, key=tuned_ap.get)
        assert run['budgets']['stack']['base_fits'] == 24
        assert run['budgets']['stack']['meta_fits'] == 1
        assert run['budgets']['tuned_best']['base_fits'] == 42
        for method in ['tuned_cat', 'tuned_lgb']:
            assert run['budgets'][method]['base_fits'] == 21
        for method in METHODS:
            assert checkpoint['calibration'][method]['recall'] >= .9
            assert checkpoint['calibration'][method]['threshold'] == run['thresholds'][method]
            metric = run['calibrated'][method]
            assert metric['tp'] + metric['fn'] == run['audit']['test_positives']
            assert metric['tp'] + metric['fp'] + metric['fn'] + metric['tn'] == run['audit']['test_rows']
            assert metric['review_fraction'] == pytest.approx((metric['tp'] + metric['fp']) / run['audit']['test_rows'])
