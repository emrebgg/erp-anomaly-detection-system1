"""Committed summaries bind the exact experimental code in a clean CI clone."""
import json
from pathlib import Path

import pytest

from general_benchmark.source import digest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('experiment', ['general_unsupervised_v1', 'bidcorpus_text_v1'])
def test_frozen_metadata_matches_source_code_and_report(experiment):
    folder = ROOT / 'docs/benchmarks' / experiment
    plan = json.loads((folder / 'plan.json').read_text(encoding='utf8'))
    freeze = json.loads((folder / 'freeze.json').read_text(encoding='utf8'))
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    assert freeze['plan_sha256'] == digest(folder / 'plan.json')
    assert plan['code_sha256'] == manifest['code_sha256']
    assert plan['source_sha256'] == manifest['source_sha256']
    for name, checksum in plan['code_sha256'].items():
        assert digest(ROOT / name) == checksum
    for name in ['plan.json', 'freeze.json', 'report.json']:
        assert digest(folder / name) == manifest['files_sha256'][name]


def test_unsupervised_report_contains_every_dataset_mode_seed_and_negative_result():
    report = json.loads((ROOT / 'docs/benchmarks/general_unsupervised_v1/report.json').read_text(encoding='utf8'))
    assert not report['training_labels_used']
    assert report['published_result_beaten'] is None
    assert len(report['runs']) == 30 and len(report['summary']) == 10
    assert any(row['primary_ap_delta_pp'] < 0 for row in report['summary'])
    assert all(row['audit']['train_test_shared_input_groups'] == 0 for row in report['runs'] if row['mode'] == 'group_holdout')


def test_bidcorpus_improvement_has_fixed_holdout_and_no_published_superiority_claim():
    report = json.loads((ROOT / 'docs/benchmarks/bidcorpus_text_v1/report.json').read_text(encoding='utf8'))
    assert report['published_result_beaten'] is None
    assert report['confirmed_fraud_performance'] is None
    assert report['test']['word_char_tfidf']['documents'] == report['test']['word_tfidf']['documents'] == 182
    assert report['primary_micro_f1_delta_pp'] == pytest.approx(4.183006535947709)
    assert report['plan']['normalized_text_overlaps'] == {'train__validation': 0, 'train__test': 0, 'validation__test': 0}


def test_hospital_summary_preserves_unknown_labels_and_actual_coverage():
    report = json.loads((ROOT / 'docs/benchmarks/hospital_procurement_v1/report.json').read_text(encoding='utf8'))
    assert report['source']['pagination_complete']
    assert report['total_api_releases'] == 3800 and report['valid_unique_active_awards'] == 334
    assert report['scorable_awards'] == 123 and report['candidate_count'] == 3
    assert not report['labels_available'] and report['precision'] is report['recall'] is None
    for name, checksum in report['code_sha256'].items():
        assert digest(ROOT / name) == checksum
