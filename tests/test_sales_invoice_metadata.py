"""Source-bound aggregate evidence also remains checkable without raw data in CI."""
import hashlib
import json
from pathlib import Path

import pytest

from sales_invoices.ingest import SOURCE_SHA256, sha256
from sales_invoices.integrity import json_bytes

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('version', ['v1', 'v2', 'v3'])
def test_committed_sales_metadata_matches_bound_sources_and_scope(version):
    output = ROOT / 'docs/benchmarks' / f'sales_invoices_{version}'
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf8'))
    report = json.loads((output / 'report.json').read_text(encoding='utf8'))
    controlled = json.loads((output / 'controlled_summary.json').read_text(encoding='utf8'))
    identity = {key: value for key, value in manifest.items() if key != 'analysis_id'}
    assert hashlib.sha256(json_bytes(identity)).hexdigest() == manifest['analysis_id']
    assert (output / 'manifest.sha256').read_text(encoding='ascii').strip() == sha256(output / 'manifest.json')
    assert manifest['source']['sha256'] == SOURCE_SHA256
    for path, expected in manifest['code'].items():
        assert sha256(ROOT / path) == expected
    assert sha256(output / 'report.json') == manifest['artifacts']['report.json']
    assert sha256(output / 'freeze.json') == manifest['artifacts']['freeze.json']
    assert report['policy'] == frozen['policy']
    assert report['real_precision'] is None and report['real_recall'] is None
    assert report['population']['rows'] == 1_044_848
    assert report['population']['invoices'] == 53_628
    assert controlled['target_definition'] == 'injected_change_present'
    assert controlled['real_precision'] is None and controlled['real_recall'] is None
    assert 'examples' not in controlled
    assert controlled['original_controlled_report_sha256'] == manifest['artifacts']['controlled_report.json']
    scenarios = {scenario['code']: scenario for scenario in controlled['scenarios']}
    assert scenarios['subtle_price_up']['detected'] == 0
    assert controlled['detected_changes'] == sum(value['detected'] for value in scenarios.values())
    if version == 'v2':
        assert report['prior_test_seen'] is True and report['independent_test'] is False
        assert frozen['base_model_refitted'] is False and frozen['guards_fit_training_only'] is True
        parent = ROOT / 'docs/benchmarks/sales_invoices_v1/manifest.json'
        assert sha256(parent) == manifest['parent']['manifest_sha256']
        assert scenarios['new_product_quantity']['detected'] == 80
        assert controlled['shared_v1_scenarios'] == {'changed': 720, 'detected': 640}
    if version == 'v3':
        assert report['prior_test_seen'] is True and report['independent_test'] is False
        assert frozen['price_models_fit_training_only'] is True
        assert frozen['thresholds_calibration_only'] is True
        assert frozen['model_selected_using_test'] is False
        assert frozen['primary_model'] == 'supported_levels' and frozen['primary_budget'] == 0.01
        parent = ROOT / 'docs/benchmarks/sales_invoices_v2/manifest.json'
        assert sha256(parent) == manifest['parent']['manifest_sha256']
        experiment = report['price_context_experiment']
        assert len(experiment['models']) == 2
        assert len(experiment['paired_price_changes']) == 10
        assert controlled['inherited_v2_scenarios'] == {'changed': 800, 'detected': 720}
