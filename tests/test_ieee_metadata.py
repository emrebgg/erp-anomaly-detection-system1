"""Verify repository metadata without redistributing transaction rows or weights."""
import hashlib
import json
from pathlib import Path
import pytest
from anomaly_recognition.integrity import json_bytes

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('name', ['ieee_real_recall_v1', 'ieee_context_recall_v2'])
def test_ieee_aggregate_metadata_matches_frozen_bytes_and_counts(name):
    directory = ROOT / 'docs/benchmarks' / name
    if not (directory / 'manifest.json').exists():
        pytest.skip('Completed aggregate metadata not yet available')
    read = lambda file: json.loads((directory / file).read_text(encoding='utf-8'))
    digest = lambda file: hashlib.sha256(file.read_bytes()).hexdigest()
    report, frozen, manifest = read('report.json'), read('freeze.json'), read('manifest.json')
    assert (directory / 'manifest.sha256').read_text().strip() == digest(directory / 'manifest.json')
    for file in directory.iterdir():
        if file.name not in {'manifest.json', 'manifest.sha256'}:
            assert manifest['files'][file.name] == digest(file)
    assert report['analysis_id'] == manifest['analysis_id'] == hashlib.sha256(json_bytes(frozen)).hexdigest()
    assert all(report[key] == item for key, item in frozen.items())
    for file, wanted in report['code_sha256'].items():
        assert digest(ROOT / file) == wanted, file
    assert report['split_summary']['rows']['test'] == 92427
    assert report['split_summary']['positives']['test'] == 3213
    assert report['erp_performance'] is report['legal_compliance'] is None
    for metric in report['test_metrics'].values():
        assert metric['fp'] + metric['tn'] == 89214
        assert metric['tp'] + metric['fn'] == 3213
        assert metric['precision'] == pytest.approx(metric['tp'] / (metric['tp'] + metric['fp']))
        assert metric['recall'] == pytest.approx(metric['tp'] / 3213)
    if name.endswith('v2'):
        assert report['protocol']['prior_test_seen'] is True
        assert report['protocol']['independent_test'] is False
        assert report['evaluation_kind'] == 'reused_ieee_forward_time_development_v2'
