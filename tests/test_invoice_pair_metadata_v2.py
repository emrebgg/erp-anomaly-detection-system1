"""CI checks for aggregate evidence without distributing generated rows/weights."""
import hashlib
import json
from pathlib import Path

import pytest

from invoice_benchmark.integrity import json_bytes
from invoice_benchmark.pair_pipeline_v2 import PROTOCOL
from invoice_benchmark.pair_protocol_v2 import CODE, GENERATOR_PATH, GENERATOR_SHA256, REPLICA_ARGS, SEEDS
from invoice_benchmark.pipeline import choose
from invoice_benchmark.source import SOURCE_PATH, SOURCE_SHA256, digest

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'docs/benchmarks/synb2b_pairs_v2'


def read(name):
    return json.loads((OUTPUT / name).read_text(encoding='utf8'))


def test_v2_committed_evidence_binds_sources_parent_models_and_frozen_contract():
    manifest, frozen, report = read('manifest.json'), read('freeze.json'), read('report.json')
    identity = {key: value for key, value in manifest.items() if key != 'analysis_id'}
    assert hashlib.sha256(json_bytes(identity)).hexdigest() == manifest['analysis_id']
    assert (OUTPUT / 'manifest.sha256').read_text(encoding='ascii').strip() == digest(OUTPUT / 'manifest.json')
    assert manifest['source'] == {SOURCE_PATH: SOURCE_SHA256, GENERATOR_PATH: GENERATOR_SHA256}
    assert set(manifest['code']) == set(CODE)
    for name, expected in manifest['code'].items():
        assert digest(ROOT / name) == expected
    for name in ('report.json', 'freeze.json', 'plan.json'):
        assert digest(OUTPUT / name) == manifest['artifacts'][name]
    assert frozen['code'] == manifest['code'] and frozen['source'] == manifest['source']
    parent_output = ROOT / 'docs/benchmarks/synb2b_v1'
    parent = json.loads((parent_output / 'manifest.json').read_text(encoding='utf8'))
    assert frozen['parent_analysis_id'] == parent['analysis_id']
    assert frozen['parent_manifest_sha256'] == digest(parent_output / 'manifest.json')
    assert parent['artifacts'][frozen['parent_model']['name']] == frozen['parent_model']['sha256']
    for name, expected in {**frozen['models'], **frozen['development_files']}.items():
        assert manifest['artifacts'][name] == expected
    assert frozen['replica_seeds'] == list(SEEDS) and frozen['replica_arguments'] == REPLICA_ARGS
    for key, expected in PROTOCOL.items():
        assert frozen[key] is expected and report[key] is expected
    assert report['dataset']['synthetic'] is True and not report['system2_used']
    assert report['real_fraud_precision'] is None and report['real_fraud_recall'] is None
    assert choose(frozen['calibration_results']) == report['selected_model'] == frozen['selected_model']
    assert report['selected_threshold'] == frozen['selected_threshold']
    assert len(report['feature_columns']) == 74
    assert not {'transaction_id', 'invoice_id', 'buyer_id', 'supplier_id', 'fraud_injected', 'fraud_topology'} & set(report['feature_columns'])
    assert not list(OUTPUT.rglob('*.parquet')) and not list(OUTPUT.rglob('*.joblib'))


def test_seen_period_is_disclosed_and_counts_preserve_every_test_record():
    report = read('report.json')
    metric = report['test_metrics']
    assert report['prior_test_seen'] and not report['independent_test']
    assert (metric['tp'], metric['fp'], metric['fn'], metric['tn']) == (729, 9, 36, 19226)
    assert sum(metric[key] for key in ('tp', 'fp', 'fn', 'tn')) == metric['records'] == 20000
    assert metric['precision'] == pytest.approx(729 / 738)
    assert metric['recall'] == pytest.approx(729 / 765)
    cycling = next(item for item in report['topologies'] if item['code'] == 'T2_invoice_cycling')
    assert cycling['tp'] == 42 and cycling['fn'] == 20


def test_all_five_fresh_networks_and_the_precision_recall_tradeoff_remain_visible():
    report, manifest = read('report.json'), read('manifest.json')
    assert [item['seed'] for item in report['replications']] == list(SEEDS)
    assert sum(item['rows'] for item in report['replications']) == 500000
    assert sum(item['positives'] for item in report['replications']) == 7500
    aggregate = {key: 0 for key in ('tp', 'fp', 'fn', 'tn')}
    baseline = dict(aggregate)
    selected_t2 = old_t2 = 0
    for item in report['replications']:
        relative = f"replicas/{item['seed']}/report.json"
        assert read(relative) == item
        assert digest(OUTPUT / relative) == manifest['artifacts'][relative]
        assert item['source_sha256'] == manifest['artifacts'][f"replicas/{item['seed']}/source.parquet"]
        assert item['all_rows_from_cold_start'] and not item['used_for_selection']
        for target, name in ((aggregate, report['selected_model']), (baseline, 'v1_frozen')):
            metric = item['all_rows_metrics'][name]
            assert sum(metric[key] for key in target) == 100000
            for key in target:
                target[key] += metric[key]
        assert item['all_rows_metrics'][report['selected_model']]['both_90_targets_met'] is False
        selected_t2 += next(t['tp'] for t in item['all_rows_topologies'] if t['code'] == 'T2_invoice_cycling')
        old_t2 += next(t['tp'] for t in item['baseline_topologies'] if t['code'] == 'T2_invoice_cycling')
    assert aggregate == {'tp': 6578, 'fp': 495, 'fn': 922, 'tn': 492005}
    assert baseline == {'tp': 6042, 'fp': 347, 'fn': 1458, 'tn': 492153}
    assert (selected_t2, old_t2) == (913, 424)
    assert aggregate['fp'] > baseline['fp'] and aggregate['tp'] > baseline['tp']
