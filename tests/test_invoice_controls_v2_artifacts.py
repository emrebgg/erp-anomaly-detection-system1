"""Actual conformance-corpus audit; no labels passed to the rule engine."""
import json
from pathlib import Path

import numpy as np
import pytest

from invoice_benchmark.controls_integrity_v2 import verify
from invoice_benchmark.controls_source import load
from invoice_benchmark.controls_v2 import score_controls
from invoice_benchmark.metrics import evaluate

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'outputs/invoice_controls_v2'


def test_v2_decisions_and_metrics_reproduce_without_gold_inputs():
    if not (OUTPUT / 'manifest.json').exists():
        pytest.skip('Local invoice conformance bundle not present')
    manifest = verify(ROOT)
    assert manifest['dataset'] == 'invoice_controls_v2'
    records, orders, receipts, gold = load(ROOT)
    predictions = score_controls(records, orders, receipts)
    saved = {item['record_id']: item for item in json.loads((OUTPUT / 'cases.json').read_text(encoding='utf8'))}
    for item in predictions:
        assert item['decision'] == saved[item['record_id']]['predicted_decision']
        assert item['findings'] == saved[item['record_id']]['findings']
    expected = {item['record_id']: item['expected_decision'] for item in gold}
    labels = [expected[item['record_id']] != 'auto_approve' for item in predictions]
    flags = np.asarray([item['decision'] != 'auto_approve' for item in predictions], dtype=float)
    metrics = evaluate(labels, flags, .5)
    report = json.loads((OUTPUT / 'report.json').read_text(encoding='utf8'))
    for name in ('precision', 'recall', 'tp', 'fp', 'fn', 'tn'):
        assert metrics[name] == report[name]
    assert report['prior_examples_seen'] is True and report['independent_test'] is False
    assert report['oracle_fields'] is True
    assert report['real_fraud_precision'] is None
