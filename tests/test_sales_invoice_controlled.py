"""A hit must identify the inserted edit, not an unrelated original alert."""
import json

import joblib
import pandas as pd
import pytest

from sales_invoices.benchmark import run_controlled
from sales_invoices.detector import InvoiceDetector


def rows(prefix, count, date):
    result = []
    for i in range(count):
        for j in range(2):
            result.append({'row_id': f'{prefix}-{i}-{j}', 'invoice_id': f'{prefix}-{i}',
                           'stock_code': '22001', 'description': 'Actual product fixture',
                           'quantity': 1 + i % 4, 'unit_price': 10., 'customer_id': '10000',
                           'country': 'United Kingdom', 'invoice_date': pd.Timestamp(date)})
    return pd.DataFrame(result)


def test_controlled_changes_do_not_refit_or_call_originals_verified_normals(tmp_path):
    detector = InvoiceDetector().fit(rows('train', 30, '2010-01-01'), rows('cal', 12, '2011-01-01'))
    fingerprint = joblib.hash(detector)
    report = run_controlled(detector, rows('real', 10, '2011-10-01'), tmp_path, per_scenario=3)
    assert joblib.hash(detector) == fingerprint
    assert report['target_definition'] == 'injected_change_present'
    assert report['real_precision'] is None and report['real_recall'] is None
    assert report['changed_invoices'] == 27
    assert report['control_invoices'] == 10
    scenarios = {entry['code']: entry for entry in report['scenarios']}
    for code, value in scenarios.items():
        assert value['detected'] == (0 if code == 'subtle_price_up' else 3)
    assert report['recall_on_injected_changes'] == pytest.approx(24 / 27)
    scores = pd.read_parquet(tmp_path / 'scores.parquet')
    changes = pd.read_parquet(tmp_path / 'changes.parquet')
    for score in scores.itertuples():
        change = changes.loc[changes.synthetic_invoice_id.eq(score.invoice_id)].iloc[0]
        codes = {finding['code'] for finding in json.loads(score.findings_json)}
        assert score.intended_finding_detected == (change.expected_finding in codes)


def test_unrelated_existing_alert_does_not_turn_subtle_miss_into_hit(tmp_path):
    detector = InvoiceDetector().fit(rows('train', 30, '2010-01-01'), rows('cal', 12, '2011-01-01'))
    detector.threshold = -1  # Force an unrelated statistical alert for every original.
    report = run_controlled(detector, rows('real', 5, '2011-10-01'), tmp_path, per_scenario=2)
    scenario = next(entry for entry in report['scenarios'] if entry['code'] == 'subtle_price_up')
    assert scenario['baseline_alerts'] == scenario['changed'] == scenario['any_alerts'] == 2
    assert scenario['detected'] == 0
    assert scenario['newly_flagged'] == 0
