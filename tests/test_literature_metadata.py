"""Clean-clone audit of immutable aggregate evidence without source rows or weights."""
import json
from pathlib import Path

import pytest

from general_benchmark.source import digest
from literature_benchmark.models import BASELINES, METHODS, PRIMARY
from literature_benchmark.source import PUBLISHED

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'docs/benchmarks/adbench_supervised_literature_v1'


def load(name):
    return json.loads((FOLDER / name).read_text(encoding='utf8'))


def test_literature_aggregate_evidence_binds_code_and_pretest_freeze():
    plan, frozen, manifest = load('plan.json'), load('freeze.json'), load('manifest.json')
    assert frozen['plan_sha256'] == digest(FOLDER / 'plan.json')
    assert frozen['test_scores_computed'] is False and frozen['selected_method'] == PRIMARY
    assert len(frozen['model_sha256']) == 108
    assert plan['code_sha256'] == manifest['code_sha256']
    for name, checksum in plan['code_sha256'].items():
        assert digest(ROOT / name) == checksum
    for name in ['plan.json', 'freeze.json', 'report.json']:
        assert digest(FOLDER / name) == manifest['files_sha256'][name]


def test_all_modes_methods_and_seeds_are_reported_without_promoting_secondary_task():
    report = load('report.json')
    assert report['primary_dataset'] == 'fault' and report['supervision'] == 'fully_supervised'
    assert len(report['runs']) == 18 and len(report['summary']) == 6
    for dataset in ['fault', 'PageBlocks', 'Wilt']:
        for mode in ['adbench_style', 'group_holdout']:
            runs = [r for r in report['runs'] if r['dataset'] == dataset and r['mode'] == mode]
            assert sorted(r['seed'] for r in runs) == [1, 2, 3]
            for run in runs:
                assert set(run['metrics']) == set(METHODS)
                assert all(m['threshold'] == .5 for m in run['metrics'].values())
                if mode == 'group_holdout':
                    assert run['audit']['train_test_shared_input_groups'] == 0
            summary = next(s for s in report['summary'] if s['dataset'] == dataset and s['mode'] == mode)
            for method in METHODS:
                expected = sum(r['metrics'][method]['average_precision'] for r in runs) / 3
                assert summary['mean_metrics'][method]['average_precision'] == pytest.approx(expected)
            assert summary['strongest_reproduced_baseline'] in BASELINES
            if mode == 'group_holdout':
                assert summary['published_best_ap'] is None and summary['delta_vs_published_best_pp'] is None
            else:
                assert summary['published_best_ap'] == PUBLISHED[dataset]['best_16']


def test_success_gate_uses_preregistered_primary_and_conditional_ci():
    report = load('report.json')
    primary = next(s for s in report['summary'] if s['dataset'] == 'fault' and s['mode'] == 'adbench_style')
    expected = primary['delta_vs_strongest_reproduced_pp'] >= 1 and min(primary['per_seed_delta_vs_fixed_strongest_pp']) > 0 and primary['bootstrap']['lower_pp'] > 0
    assert report['success_gate_passed'] == expected
    assert primary['bootstrap']['repeats'] == 1000
    assert 'refitting uncertainty' in primary['bootstrap']['interpretation']
