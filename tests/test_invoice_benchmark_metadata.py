"""Aggregate evidence stays auditable in CI without distributing source records."""
import hashlib
import json
from pathlib import Path

import pytest

from invoice_benchmark.controls_source import FILESET_SHA256, ROOT_PATH, UPSTREAM_COMMIT
from invoice_benchmark.integrity import json_bytes
from invoice_benchmark.pipeline import choose
from invoice_benchmark.source import SOURCE_PATH, SOURCE_SHA256, digest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'docs/benchmarks'


@pytest.mark.parametrize('dataset', ['synb2b_v1', 'invoice_controls_v1', 'invoice_controls_v2'])
def test_committed_invoice_evidence_matches_bound_code_and_aggregate_scope(dataset):
    output = EVIDENCE / dataset
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf8'))
    report = json.loads((output / 'report.json').read_text(encoding='utf8'))
    identity = {key: value for key, value in manifest.items() if key != 'analysis_id'}
    assert hashlib.sha256(json_bytes(identity)).hexdigest() == manifest['analysis_id']
    assert (output / 'manifest.sha256').read_text(encoding='ascii').strip() == digest(output / 'manifest.json')
    assert manifest['dataset'] == dataset
    assert manifest['code'] == frozen['code']
    assert manifest['source'] == frozen['source']
    for name, wanted in manifest['code'].items():
        assert digest(ROOT / name) == wanted
    for name in ('freeze.json', 'report.json'):
        assert digest(output / name) == manifest['artifacts'][name]
    assert report['dataset']['synthetic'] is True
    assert report['real_fraud_precision'] is None and report['real_fraud_recall'] is None
    assert not list(output.glob('*.parquet')) and not list(output.glob('*.joblib'))
    assert not (output / 'cases.json').exists()
    if dataset == 'synb2b_v1':
        assert manifest['source'] == {SOURCE_PATH: SOURCE_SHA256}
        assert digest(output / 'plan.json') == manifest['artifacts']['plan.json']
        assert frozen['classifier_fit_train_only'] and frozen['selection_calibration_only']
        assert frozen['strict_past_history'] and not frozen['test_used_for_selection']
        assert not report['test_used_for_selection'] and not report['system2_used']
        assert report['selected_model'] == frozen['selected_model']
        assert report['selected_threshold'] == frozen['selected_threshold']
        assert choose(frozen['calibration_results']) == frozen['selected_model']
        forbidden = {'fraud_injected', 'fraud_topology', 'transaction_id', 'invoice_id',
                     'buyer_id', 'supplier_id', 'supplier_bank_account', 'supplier_age_days', 'timestamp', 'datetime_utc'}
        assert len(report['feature_columns']) == 52
        assert not forbidden.intersection(report['feature_columns'])
        for name, wanted in frozen['models'].items():
            assert manifest['artifacts'][name] == wanted
    else:
        source = {Path(name).relative_to(ROOT_PATH).as_posix(): value for name, value in manifest['source'].items()}
        assert len(source) == 53
        assert hashlib.sha256(json_bytes(source)).hexdigest() == FILESET_SHA256
        assert frozen['upstream_commit'] == UPSTREAM_COMMIT
        assert frozen['oracle_fields'] and report['oracle_fields']
        assert not frozen['labels_passed_to_detector']
        assert not frozen['thresholds_fit_on_examples']
        if dataset.endswith('v2'):
            parent = EVIDENCE / 'invoice_controls_v1'
            assert digest(parent / 'manifest.json') == frozen['parent_manifest_sha256']
            assert json.loads((parent / 'manifest.json').read_text(encoding='utf8'))['analysis_id'] == frozen['parent_analysis_id']
            assert report['prior_examples_seen'] and not report['independent_test']
            assert frozen['prior_examples_seen'] and not frozen['independent_test']
            assert report['baseline_metrics'] == json.loads((parent / 'report.json').read_text(encoding='utf8'))


def test_synb2b_final_counts_and_weak_topology_are_reported_without_exclusions():
    report = json.loads((EVIDENCE / 'synb2b_v1/report.json').read_text(encoding='utf8'))
    splits = report['splits']
    assert [part['records'] for part in splits] == [60000, 20000, 20000]
    assert [part['positives'] for part in splits] == [495, 240, 765]
    assert all(left['end'] < right['start'] for left, right in zip(splits, splits[1:]))
    metrics = report['test_metrics']
    assert (metrics['tp'], metrics['fp'], metrics['fn'], metrics['tn']) == (698, 10, 67, 19225)
    assert sum(metrics[key] for key in ('tp', 'fp', 'fn', 'tn')) == 20000
    assert metrics['precision'] == pytest.approx(698 / 708)
    assert metrics['recall'] == pytest.approx(698 / 765)
    assert sum(item['tp'] for item in report['topologies']) == metrics['tp']
    assert sum(item['fn'] for item in report['topologies']) == metrics['fn']
    cycling = next(item for item in report['topologies'] if item['code'] == 'T2_invoice_cycling')
    assert cycling['recall'] == pytest.approx(19 / 62)
    intervals = metrics['supplier_cluster_intervals95']
    assert intervals['recall'][0] < .90 < metrics['recall'] < intervals['recall'][1]


def test_controls_refinement_retains_the_oracle_ocr_miss_and_all_negatives():
    report = json.loads((EVIDENCE / 'invoice_controls_v2/report.json').read_text(encoding='utf8'))
    assert (report['records'], report['positives']) == (50, 20)
    assert (report['tp'], report['fp'], report['fn'], report['tn']) == (19, 0, 1, 30)
    assert report['precision'] == 1 and report['recall'] == .95
    assert report['decisions_correct'] == 49
    assert report['prior_examples_seen'] and not report['independent_test']
