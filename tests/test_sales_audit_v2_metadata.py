"""Clean-clone aggregate evidence, without private local weights or source rows."""
import json
from pathlib import Path

import pytest

from general_benchmark.source import digest
from sales_audit_v2.core import CANDIDATES, METHODS, SEEDS, PRIMARY, POINTS, choose
from sales_audit_v2.pipeline import CODE, VERSION

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'docs/benchmarks' / VERSION


def load(name):
    return json.loads((FOLDER / name).read_text(encoding='utf8'))


def test_v2_plan_freeze_bind_selection_baseline_source_code_and_all_summaries():
    plan, freeze, manifest = load('plan.json'), load('freeze.json'), load('manifest.json')
    assert plan['evaluation_status'] == 'development_comparison_on_already_seen_v1_holdout'
    assert plan['budget'] == {'selection_base_fits': 15, 'final_new_base_fits': 12, 'reused_v1_catboost_models': 6}
    assert plan['code_sha256'] == manifest['code_sha256'] and set(plan['code_sha256']) == set(CODE)
    assert plan['source_sha256'] == manifest['source_sha256'] and len(plan['source_sha256']) == 7
    assert freeze['all_models_and_thresholds_frozen'] is True
    assert freeze['v2_test_scores_computed'] is False and freeze['v1_test_previously_seen'] is True
    assert freeze['plan_sha256'] == digest(FOLDER / 'plan.json')
    assert len(freeze['artifacts_sha256']) == 14
    for path, checksum in plan['code_sha256'].items():
        assert digest(ROOT / path) == checksum
    for name in ['plan.json', 'freeze.json', 'selection.json', 'report.json'] + [f'{s}.fit.json' for s in SEEDS] + [f'oof-{f}.fit.json' for f in range(3)]:
        assert digest(FOLDER / name) == manifest['files_sha256'][name]
        if name not in ['plan.json', 'freeze.json', 'report.json']:
            assert digest(FOLDER / name) == freeze['artifacts_sha256'][name]


def test_v2_single_family_selected_by_train_oof_only_and_counts_not_pooled():
    report, selection = load('report.json'), load('selection.json')
    assert report['selection'] == selection
    assert set(selection['oof_ap']) == set(CANDIDATES)
    assert selection['chosen'] == max(CANDIDATES, key=lambda name: selection['oof_ap'][name])
    assert selection['base_fits'] == 15 and selection['test_unscored'] is True
    assert sum(f['validation_rows'] for f in selection['folds']) == 7929
    assert all(f['shared_salespeople'] == 0 for f in selection['folds'])
    assert report['case_seed'] == SEEDS[0] and report['model_seeds'] == SEEDS
    assert report['primary_method'] == PRIMARY
    for run in report['runs']:
        checkpoint = load(f"{run['seed']}.fit.json")
        assert run['chosen'] == selection['chosen'] == checkpoint['chosen']
        assert checkpoint['thresholds'] == run['thresholds'] and checkpoint['test_unscored'] is True
        for point in POINTS:
            assert set(run['metrics'][point]) == set(METHODS)
            for name in METHODS:
                m = run['metrics'][point][name]
                assert m['threshold'] == run['thresholds'][name][point]
                assert m['tp'] + m['fn'] == 253 and m['tn'] + m['fp'] == 2189
                assert m['precision'] == pytest.approx(m['tp'] / max(m['tp'] + m['fp'], 1))
                assert m['recall'] == pytest.approx(m['tp'] / 253)
                if point == 'calibration_recall90':
                    assert checkpoint['calibration_metrics'][point][name]['recall'] >= .9
                if point == 'calibration_precision90':
                    cal = checkpoint['calibration_metrics'][point][name]
                    assert cal['precision'] >= .9 or (cal['review_fraction'] == 0 and m['threshold'] > 1)
    for point in POINTS:
        for method in METHODS:
            for key, value in report['mean_metrics'][point][method].items():
                assert value == pytest.approx(sum(r['metrics'][point][method][key] for r in report['runs']) / 3)
    main = report['mean_metrics']['calibration_max_f1'][PRIMARY]
    assert report['precision_recall_target_met'] == (main['precision'] >= .9 and main['recall'] >= .9)


def test_v2_baseline_is_exact_original_v1_and_paired_changes_include_losses():
    report = load('report.json')
    previous = json.loads((ROOT / 'docs/benchmarks/sales_audit_v1/report.json').read_text(encoding='utf8'))
    comparison = report['comparison_vs_v1']
    assert comparison['independent_blind'] is False and comparison['same_test_rows'] is True
    for run in report['runs']:
        old = next(r for r in previous['runs'] if r['seed'] == run['seed'])
        for point in ['calibration_max_f1', 'fixed_half', 'calibration_recall90']:
            for method in ['raw_catboost', 'profile_catboost']:
                assert run['metrics'][point][method] == old['metrics'][point][method]
        m, b, c = run['metrics']['calibration_max_f1'][PRIMARY], old['metrics']['calibration_max_f1']['profile_catboost'], run['changes_vs_v1']
        assert m['tp'] - b['tp'] == c['new_tp'] - c['lost_tp']
        assert m['fp'] - b['fp'] == c['new_fp'] - c['removed_fp']
    for key, value in comparison['mean_delta_pp'].items():
        assert value == pytest.approx(100 * (report['mean_metrics']['calibration_max_f1'][PRIMARY][key] - previous['mean_metrics']['calibration_max_f1']['profile_catboost'][key]))
    assert comparison['bootstrap']['repeats'] == comparison['bootstrap']['valid_repeats'] == 1000
