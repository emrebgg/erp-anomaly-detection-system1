import json
import sys
import types
from unittest.mock import Mock

import pandas as pd
from fastapi.testclient import TestClient

from ledger_api.main import create_app


def test_invoice_api_is_independent_and_reports_unavailable_outputs(tmp_path):
    client = TestClient(create_app(tmp_path))
    dataset = Mock(side_effect=AssertionError('sales invoices must not consult the ledger dataset'))
    client.app.state.workspace.dataset = dataset
    assert client.get('/api/health').status_code == 200
    assert client.get('/api/sales-invoices/report?version=v1').status_code == 503
    assert client.get('/api/sales-invoices/report?version=v3').status_code == 503
    dataset.assert_not_called()


def test_invoice_api_strict_filters_and_missing_invoice(tmp_path, monkeypatch):
    output = tmp_path / 'outputs' / 'sales_invoices_v1'
    output.mkdir(parents=True)
    (tmp_path / 'sales_invoices').mkdir(exist_ok=True)
    (tmp_path / 'sales_invoices' / 'service.py').write_text('# test', encoding='utf-8')
    (tmp_path / 'sales_invoices' / 'integrity.py').write_text('# test', encoding='utf-8')
    (output / 'report.json').write_text(json.dumps({'dataset': {}, 'population': {}, 'partitions': [], 'limitations': []}), encoding='utf-8')
    (output / 'controlled_report.json').write_text(json.dumps({'scenarios': [], 'limitations': []}), encoding='utf-8')
    (output / 'review_sample.csv').write_text('invoice_id,stratum,population_in_stratum,sample_in_stratum,label,reviewer_id,note\nINV-1,candidate,1,1,,,\n', encoding='utf-8')
    docs = pd.DataFrame([
        {'invoice_id': 'INV-1', 'partition': 'test', 'customer_id': 'C-1', 'country': 'UK',
         'score': .9, 'flagged': True, 'channels_json': '["structural"]',
         'findings_json': '[{"code":"negative_unit_price","title":"Negatif fiyat","meaning":"Kaynağı inceleyin."}]'},
        {'invoice_id': 'INV-2', 'partition': 'test', 'customer_id': 'C-2', 'country': 'UK',
         'score': .1, 'flagged': False, 'channels_json': '[]', 'findings_json': '[]'},
    ])
    line_rows = []
    for index in range(102):
        line_rows.append({
            'row_id': f'row-{index + 1}', 'invoice_id': 'INV-1', 'stock_code': 'SKU',
            'description': '=SUM(1,1)' if index == 0 else 'ordinary', 'quantity': 1,
            'unit_price': -2.0 if index == 101 else 5.0,
            'invoice_date': pd.Timestamp('2011-01-01'), 'customer_id': 'C-1', 'country': 'UK',
            'source_sheet': 'test', 'source_row': index + 2, 'unit_price_reference': 5.0,
            'price_history_count': 0, 'price_ratio': float('nan'), 'quantity_reference': float('nan'),
            'quantity_upper_bound': float('nan'), 'quantity_ratio': float('nan'),
        })
    line_rows.append({
        'row_id': 'row-other', 'invoice_id': 'INV-2', 'stock_code': 'SKU', 'description': 'ordinary',
        'quantity': 1, 'unit_price': 3.0, 'invoice_date': pd.Timestamp('2011-01-02'),
        'customer_id': 'C-2', 'country': 'UK', 'source_sheet': 'test', 'source_row': 104,
        'unit_price_reference': 5.0, 'price_history_count': 0, 'price_ratio': float('nan'),
        'quantity_reference': float('nan'), 'quantity_upper_bound': float('nan'), 'quantity_ratio': float('nan'),
    })
    lines = pd.DataFrame(line_rows)
    docs.to_parquet(output / 'documents.parquet')
    lines.to_parquet(output / 'lines.parquet')
    integrity = types.ModuleType('sales_invoices.integrity')
    integrity.verify_run = lambda root, out: {'analysis_id': 'fixture'}
    monkeypatch.setitem(sys.modules, 'sales_invoices.integrity', integrity)
    client = TestClient(create_app(tmp_path))
    queued = client.get('/api/sales-invoices/candidates?version=v1&partition=test&q=C-1&page=1&page_size=1')
    assert queued.status_code == 200
    assert queued.json()['analysis_id'] == 'fixture'
    assert queued.json()['version'] == 'v1'
    assert queued.json()['total'] == 1
    assert queued.json()['items'][0]['invoice_id'] == 'INV-1'
    assert client.get('/api/sales-invoices/candidates?version=v1&partition=bogus').status_code == 422
    assert client.get('/api/sales-invoices/candidates?version=v1&channel=bogus').status_code == 422
    assert client.get('/api/sales-invoices/documents/missing/evidence?version=v1').status_code == 404
    evidence = client.get('/api/sales-invoices/documents/INV-1/evidence?version=v1')
    assert evidence.status_code == 200
    assert evidence.json()['lines'][0]['price_ratio'] is None
    assert evidence.json()['lines'][0]['quantity_reference'] is None
    assert evidence.json()['line_total'] == 102
    assert evidence.json()['lines'][0]['row_id'] == 'row-102'
    assert evidence.json()['lines'][0]['is_focused'] is True
    sample = client.get('/api/sales-invoices/review-sample?version=v1')
    assert sample.status_code == 200
    assert sample.json()['items'] == [{'invoice_id': 'INV-1'}]
    assert 'stratum' not in sample.text and 'score' not in sample.text
    blind = client.get('/api/sales-invoices/review-sample/INV-1/evidence?version=v1')
    assert blind.status_code == 200
    packet = blind.json()
    assert set(packet) == {'analysis_id', 'invoice_id', 'header', 'lines', 'line_total'}
    assert set(packet['header']) == {'invoice_id', 'invoice_date', 'customer_id', 'country', 'line_count', 'total_gbp'}
    assert set(packet['lines'][0]) == {'row_id', 'invoice_id', 'stock_code', 'description', 'quantity', 'unit_price', 'invoice_date', 'customer_id', 'country', 'source_sheet', 'source_row'}
    assert client.get('/api/sales-invoices/review-sample/INV-2/evidence?version=v1').status_code == 404
    template = client.get('/api/sales-invoices/review-template.csv?version=v1')
    assert template.status_code == 200
    assert template.text.splitlines()[0] == 'analysis_id,invoice_id,label,reviewer_id,note'
    response = client.get('/api/sales-invoices/documents/INV-1/lines.csv?version=v1')
    assert response.status_code == 200
    assert "'=SUM(1,1)" in response.text
    assert len(response.text.splitlines()) == 103
    # Existing app instances must fail closed after a bound artifact changes.
    (output / 'report.json').write_text('{"changed":true}', encoding='utf-8')
    stale = client.get('/api/sales-invoices/report?version=v1')
    assert stale.status_code == 503



def test_invoice_api_v2_context_is_retroactive_and_versioned(tmp_path, monkeypatch):
    output = tmp_path / 'outputs' / 'sales_invoices_v2'
    output.mkdir(parents=True)
    code_dir = tmp_path / 'sales_invoices'
    code_dir.mkdir(exist_ok=True)
    for name in ('service.py', 'integrity_v2.py'):
        (code_dir / name).write_text('# test', encoding='utf-8')
    report = {
        'version': 'v2', 'parent_analysis_id': 'parent',
        'evaluation_kind': 'reused_sales_invoice_development_v2',
        'prior_test_seen': True, 'independent_test': False,
        'real_precision': None, 'real_recall': None,
        'policy': {'global_guards': {'global_quantity_threshold': 576.0}},
        'dataset': {}, 'population': {}, 'partitions': [], 'limitations': [],
        'delta': {'base_candidates': 10, 'additional_candidates': 1, 'removed_candidates': 0},
    }
    (output / 'report.json').write_text(json.dumps(report), encoding='utf-8')
    (output / 'controlled_report.json').write_text(json.dumps({'scenarios': [], 'limitations': []}), encoding='utf-8')
    invoice_ids = ['INV-1', 'CINV-2', 'INV-3', 'CINV-4', 'INV-5', 'CINV-6']
    docs = pd.DataFrame([{
        'invoice_id': invoice_id, 'partition': 'test', 'customer_id': 'C-1', 'country': 'UK',
        'score': .99 if invoice_id == 'INV-1' else .1, 'flagged': invoice_id == 'INV-1',
        'channels_json': '["company_context"]' if invoice_id == 'INV-1' else '[]',
        'findings_json': '[{"code":"global_quantity_extreme","title":"Uç miktar","meaning":"İnceleyin"}]' if invoice_id == 'INV-1' else '[]',
    } for invoice_id in invoice_ids])
    rows = []
    invoice_lines = [('INV-1', 1, '2011-01-01 09:00:00', source_row) for source_row in range(2, 12)]
    invoice_lines += [
        ('INV-1', 600, '2011-01-01 10:00:00', 102),
        ('CINV-2', -600, '2011-01-01 10:02:00', 3),
        ('INV-3', 80995, '2011-01-02 10:00:00', 4),
        ('CINV-4', -80995, '2011-01-02 10:02:00', 5),
        ('INV-5', 80995, '2011-01-03 10:00:00', 6),
        ('CINV-6', -80995, '2011-01-03 10:02:00', 7),
    ]
    for invoice_id, quantity, date, source_row in invoice_lines:
        rows.append({'row_id': f'{invoice_id}:r{source_row}', 'invoice_id': invoice_id,
                     'stock_code': '23456', 'description': 'merchandise', 'quantity': quantity,
                     'unit_price': (2.081 if invoice_id == 'INV-5' else 2.079 if invoice_id == 'CINV-6' else 2.08), 'invoice_date': pd.Timestamp(date),
                     'customer_id': 'C-1', 'country': 'UK', 'source_sheet': 'sheet', 'source_row': source_row,
                     'unit_price_reference': float('nan'), 'price_history_count': 0,
                     'price_ratio': float('nan'), 'quantity_reference': float('nan'),
                     'quantity_upper_bound': float('nan'), 'quantity_ratio': float('nan')})
    docs.to_parquet(output / 'documents.parquet')
    pd.DataFrame(rows).to_parquet(output / 'lines.parquet')
    integrity = types.ModuleType('sales_invoices.integrity_v2')
    integrity.verify_run = lambda root, out: {'analysis_id': 'v2-fixture'}
    monkeypatch.setitem(sys.modules, 'sales_invoices.integrity_v2', integrity)
    client = TestClient(create_app(tmp_path))
    assert client.get('/api/sales-invoices/report?version=v4').status_code == 422
    report_response = client.get('/api/sales-invoices/report?version=v2')
    assert report_response.status_code == 200
    assert report_response.json()['version'] == 'v2'
    assert report_response.json()['analysis_id'] == 'v2-fixture'
    assert report_response.json()['independent_test'] is False
    assert report_response.json()['real_precision'] is None
    packet = client.get('/api/sales-invoices/documents/INV-1/evidence?version=v2').json()
    assert packet['analysis_id'] == 'v2-fixture' and packet['version'] == 'v2'
    assert len(packet['company_context']['matches']) == 1
    match = packet['company_context']['matches'][0]
    assert match['counterpart_invoice_id'] == 'CINV-2'
    assert match['minutes_apart'] == 2
    assert 'resolved' not in packet['company_context']
    assert packet['company_context']['source_rows_truncated'] is True
    assert packet['company_context']['source_rows_examined'] == 10
    assert packet['company_context']['matches'][0]['source_row_id'] == 'INV-1:r102'
    assert all(line['is_focused'] for line in packet['lines'][:1])
    exact_pair = client.get('/api/sales-invoices/documents/INV-3/evidence?version=v2').json()['company_context']
    assert exact_pair['potential_offset_pairs'] == 1
    assert exact_pair['matches'][0]['counterpart_invoice_id'] == 'CINV-4'
    near_prices = client.get('/api/sales-invoices/documents/INV-5/evidence?version=v2').json()['company_context']
    assert near_prices['potential_offset_pairs'] == 0
    base_packet = client.get('/api/sales-invoices/documents/INV-1/evidence?version=v1')
    assert base_packet.status_code == 503  # no v1 artifacts in this isolated test
