"""CI checks the committed aggregate evidence without private/local model files."""
import hashlib
import json
from pathlib import Path

from invoice_benchmark.augmentation_models_v3 import CANDIDATES
from invoice_benchmark.augmentation_protocol_v3 import ADOPTION, CODE, FLAGS, POLICY, ROLES
from invoice_benchmark.integrity import json_bytes
from invoice_benchmark.pair_models_v2 import COLUMNS
from invoice_benchmark.pair_protocol_v2 import GENERATOR_PATH, GENERATOR_SHA256
from invoice_benchmark.source import SOURCE_PATH, SOURCE_SHA256

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'docs/benchmarks/synb2b_augmented_v3'


def read(name):
    return json.loads((FOLDER / name).read_text(encoding='utf8'))


def test_metadata_is_bound_to_current_code_and_preserves_lineage_and_roles():
    manifest, frozen, plan, report = (read(name) for name in ('manifest.json', 'freeze.json', 'plan.json', 'report.json'))
    identity = {key: value for key, value in manifest.items() if key != 'analysis_id'}
    assert hashlib.sha256(json_bytes(identity)).hexdigest() == manifest['analysis_id']
    assert (FOLDER / 'manifest.sha256').read_text().strip() == hashlib.sha256((FOLDER / 'manifest.json').read_bytes()).hexdigest()
    assert set(manifest['code']) == set(CODE)
    assert manifest['source'] == {SOURCE_PATH: SOURCE_SHA256, GENERATOR_PATH: GENERATOR_SHA256}
    assert frozen['code'] == plan['code'] == manifest['code']
    for name, expected in manifest['code'].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    parent = json.loads((ROOT / 'docs/benchmarks/synb2b_pairs_v2/manifest.json').read_text(encoding='utf8'))
    assert frozen['parent_analysis_id'] == report['parent_analysis_id'] == parent['analysis_id']
    assert frozen['parent_model']['sha256'] == parent['artifacts'][frozen['parent_model']['name']]
    assert frozen['network_roles'] == report['network_roles'] == {role: list(seeds) for role, seeds in ROLES.items()}
    assert frozen['features'] == report['feature_columns'] == COLUMNS and len(COLUMNS) == 74
    assert frozen['selection_policy'] == POLICY and frozen['adoption_policy'] == report['adoption_policy'] == ADOPTION
    assert frozen['sealed_before_test_generation'] is True
    for key, value in FLAGS.items():
        assert frozen[key] is value and report[key] is value
    for name in ('plan.json', 'freeze.json', 'report.json'):
        assert hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() == manifest['artifacts'][name]


def test_five_fresh_networks_and_all_models_keep_every_test_row():
    report, frozen = read('report.json'), read('freeze.json')
    assert report['population'] == {'rows': 500000, 'positives': 7500}
    assert [item['seed'] for item in report['replications']] == list(ROLES['test'])
    assert set(frozen['calibration_metrics']) == set(CANDIDATES)
    assert {item['name'] for item in report['all_model_results']} == set(CANDIDATES)
    for model in CANDIDATES:
        pooled = next(item['metrics'] for item in report['all_model_results'] if item['name'] == model)
        for key in ('records', 'positives', 'tp', 'fp', 'fn', 'tn', 'alarms'):
            assert pooled[key] == sum(item['all_rows_metrics'][model][key] for item in report['replications'])
        assert pooled['records'] == 500000 and pooled['positives'] == 7500
        assert pooled['precision'] == pooled['tp'] / (pooled['tp'] + pooled['fp'])
        assert pooled['recall'] == pooled['tp'] / 7500
    for item in report['replications']:
        seed = item['seed']
        assert item == read(f'networks/{seed}/report.json')
        assert item['rows'] == 100000 and item['positives'] == 1500 and item['used_for_selection'] is False
        assert all(family['positives'] == 300 for family in item['all_rows_topologies'])
    assert report['test_metrics'] == next(item['metrics'] for item in report['all_model_results'] if item['name'] == report['selected_model'])


def test_adoption_and_realism_claims_are_explicit_even_if_candidate_fails():
    report, frozen = read('report.json'), read('freeze.json')
    selected = report['selected_model']
    current = report['test_metrics']
    baseline = next(item['metrics'] for item in report['all_model_results'] if item['name'] == 'v2_frozen')
    expected = (selected != 'v2_frozen' and frozen['calibration_metrics'][selected]['network_precision_gate']
                and frozen['calibration_metrics'][selected]['recall'] > frozen['calibration_metrics']['v2_frozen']['recall']
                and current['both_90_targets_met'] and current['recall'] > baseline['recall'])
    assert report['adoption_gate_passed'] is bool(expected)
    assert report['dataset']['synthetic'] is True and report['same_generator_only'] is True
    assert report['test_networks_unseen_before_freeze'] is True
    assert report['independent_test'] is False  # same generator known during development
    assert report['real_fraud_precision'] is None and report['real_fraud_recall'] is None
    assert report['system2_used'] is False
