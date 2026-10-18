"""Source-free checks of every committed sales experiment summary."""
import json
from pathlib import Path

import pytest

from general_benchmark.source import digest
from sales_audit.core import METHODS, PRIMARY, SEEDS
from sales_audit.pipeline import CODE, VERSION

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'docs/benchmarks' / VERSION


def load(name):
    return json.loads((FOLDER / name).read_text(encoding='utf8'))


def test_sales_plan_and_pretest_freeze_bind_sources_code_models_and_summaries():
    plan, freeze, manifest = load('plan.json'), load('freeze.json'), load('manifest.json')
    assert plan['primary_method'] == PRIMARY and plan['primary_point'] == 'calibration_max_f1'
    assert plan['model_seeds'] == SEEDS and plan['methods'] == METHODS
    assert freeze['plan_sha256'] == digest(FOLDER / 'plan.json')
    assert freeze['all_models_and_thresholds_frozen'] is True and freeze['test_scores_computed'] is False
    assert len(freeze['artifacts_sha256']) == 6
    assert plan['code_sha256'] == manifest['code_sha256'] and set(plan['code_sha256']) == set(CODE)
    assert plan['source_sha256'] == manifest['source_sha256'] and len(plan['source_sha256']) == 3
    for name, checksum in plan['code_sha256'].items():
        assert digest(ROOT / name) == checksum
    for name in ['plan.json', 'freeze.json', 'report.json']:
        assert digest(FOLDER / name) == manifest['files_sha256'][name]
    for seed in SEEDS:
        name = f'{seed}.fit.json'
        assert digest(FOLDER / name) == manifest['files_sha256'][name] == freeze['artifacts_sha256'][name]
        assert load(name)['sha256'] == manifest['files_sha256'][f'{seed}.joblib'] == freeze['artifacts_sha256'][f'{seed}.joblib']


def test_sales_unknowns_exclusions_and_disjoint_roles_preserved():
    plan, report = load('plan.json'), load('report.json')
    assert plan['source_audit'] == report['source_audit']
    source = report['source_audit']
    assert source['raw_rows'] == 401146
    assert source['unlabelled_rows'] == 385414
    assert source['labelled_before_cleaning'] == 15732
    assert source['canonical_labelled_rows'] == 13248 and source['canonical_fraud'] == 1267
    assert source['ambiguous_labelled_rows_excluded'] == 4 and source['same_label_duplicate_rows_excluded'] == 2480
    assert source['canonical_ok'] + source['canonical_fraud'] == source['canonical_labelled_rows']
    assert source['canonical_labelled_rows'] + source['ambiguous_labelled_rows_excluded'] + source['same_label_duplicate_rows_excluded'] == source['labelled_before_cleaning']
    roles = report['role_audit']
    assert roles == plan['role_audit']
    assert [roles[key]['rows'] for key in ['train', 'calibration', 'test']] == [7929, 2877, 2442]
    assert [roles[key]['positives'] for key in ['train', 'calibration', 'test']] == [756, 258, 253]
    assert sum(roles[key]['salespeople'] for key in ['train', 'calibration', 'test']) == 2842
    for name in ['train_test_shared_salespeople', 'train_calibration_shared_salespeople', 'calibration_test_shared_salespeople']:
        assert roles[name] == 0


def test_all_seeds_methods_cutoffs_confusion_counts_and_means_retained():
    report = load('report.json')
    assert report['case_seed'] == SEEDS[0] and report['model_seeds'] == SEEDS
    assert report['primary_method'] == PRIMARY and report['primary_point'] == 'calibration_max_f1'
    for run in report['runs']:
        checkpoint = load(f"{run['seed']}.fit.json")
        assert checkpoint['outer_test_unscored'] is True and checkpoint['thresholds'] == run['thresholds']
        for point in report['mean_metrics']:
            assert set(run['metrics'][point]) == set(METHODS)
            for method in METHODS:
                m = run['metrics'][point][method]
                assert m['threshold'] == run['thresholds'][method][point]
                if point == 'calibration_recall90':
                    assert checkpoint['calibration_metrics'][point][method]['recall'] >= .9
                if point == 'fixed_half':
                    assert m['threshold'] == .5
                assert m['tp'] + m['fn'] == 253 and m['tn'] + m['fp'] == 2189
                assert m['precision'] == pytest.approx(m['tp'] / max(m['tp'] + m['fp'], 1))
                assert m['recall'] == pytest.approx(m['tp'] / 253)
                assert m['review_fraction'] == pytest.approx((m['tp'] + m['fp']) / 2442)
    for point, methods in report['mean_metrics'].items():
        for method, values in methods.items():
            for key, mean in values.items():
                assert mean == pytest.approx(sum(r['metrics'][point][method][key] for r in report['runs']) / 3)
    main = report['mean_metrics']['calibration_max_f1'][PRIMARY]
    assert report['precision_recall_target_met'] == (main['precision'] >= .9 and main['recall'] >= .9)
    assert report['bootstrap']['repeats'] == report['bootstrap']['valid_repeats'] == 1000
