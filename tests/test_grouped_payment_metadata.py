"""Repository-only verification of aggregate metadata; no private rows/weights."""
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize('name', ['erpsim_grouped_v6_complete', 'card_payments_v1'])
def test_metadata_matches_original_manifest_and_frozen_source(name):
    output = ROOT / 'docs/benchmarks' / name
    read = lambda file: json.loads((output / file).read_text(encoding='utf-8'))
    manifest, report, freeze = read('manifest.json'), read('report.json'), read('freeze.json')
    assert (output / 'manifest.sha256').read_text().strip() == digest(output / 'manifest.json')
    for path in output.iterdir():
        if path.name not in {'manifest.json', 'manifest.sha256'}:
            assert digest(path) == manifest['files'][path.name]
    assert report['analysis_id'] == manifest['analysis_id']
    assert all(report[key] == value for key, value in freeze.items())
    for path, wanted in report['code_sha256'].items():
        assert digest(ROOT / path) == wanted, path
    assert report['system2_used'] is False


def test_grouped_primary_and_card_test_are_distinct_and_count_all_negatives():
    read = lambda name: json.loads((ROOT / 'docs/benchmarks' / name / 'report.json').read_text(encoding='utf-8'))
    erp, card = read('erpsim_grouped_v6_complete'), read('card_payments_v1')
    assert erp['analysis_id'] != card['analysis_id']
    assert erp['completed_fits'] == 40
    main = erp['nested']['metrics']
    assert (main['tp'], main['fp'], main['fn'], main['tn']) == (9, 21, 9, 32519)
    assert main['fp'] + main['tn'] == 32540
    assert main['precision'] == .3 and main['recall'] == .5
    assert erp['promotion_eligible'] is False
    assert card['erp_performance'] is None and card['legal_compliance'] is None
    assert card['evaluation_kind'] == 'external_publisher_labels_real_card_transactions'
    assert card['selected_model'] == 'doc_source_xgb_onehot_none'
    for metric in card['test_metrics'].values():
        assert metric['records'] == 92576
        assert metric['tp'] + metric['fn'] == 115
        assert metric['fp'] + metric['tn'] == 92461
    main = card['test_metrics'][card['selected_model']]
    assert (main['tp'], main['fp'], main['fn'], main['tn']) == (81, 10, 34, 92451)
    assert card['target_met_on_test'] is False
