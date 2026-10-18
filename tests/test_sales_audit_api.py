import numpy as np
import pandas as pd
import pytest
import json
from fastapi.testclient import TestClient

from general_benchmark import service
from ledger_api.main import create_app
from ledger_api.store import Workspace
from sales_audit import service as sales
from general_benchmark.source import digest


def test_sales_routes_read_only_fail_closed_and_have_no_ledger_dependency(tmp_path, monkeypatch):
    monkeypatch.setattr(Workspace, 'dataset', lambda *_a, **_k: pytest.fail('No ledger dependency'))
    with TestClient(create_app(root=tmp_path)) as client:
        for path in ['/api/research/sales-audit', '/api/research/sales-audit/cases']:
            assert client.get(path).status_code == 503
            assert client.post(path).status_code == 405
        monkeypatch.setattr(service, 'sales_report', lambda root: {'version': 'sales_audit_v1'})
        assert client.get('/api/research/sales-audit').json() == {'version': 'sales_audit_v1'}
        monkeypatch.setattr(service, 'sales_cases', lambda root, outcome, page, limit: {'outcome': outcome, 'page': page, 'limit': limit})
        assert client.get('/api/research/sales-audit/cases?outcome=fn&page=2&limit=5').json() == {'outcome': 'fn', 'page': 2, 'limit': 5}
        for query in ['outcome=invalid', 'page=0', 'limit=101', 'limit=0', 'page=10001']:
            assert client.get('/api/research/sales-audit/cases?' + query).status_code == 422


def test_sales_routes_respect_expert_only_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/sales-audit').status_code == 403
        assert client.get('/api/research/sales-audit/cases').status_code == 403


def fixture_cases(tmp_path, monkeypatch):
    frame = pd.DataFrame({'source_row': [1, 2, 3, 4], 'score': [.8, .9, .2, .1], 'threshold': [.5] * 4,
        'label': [1, 0, 1, 0], 'outcome': ['tp', 'fp', 'fn', 'tn'], 'Quant': [np.nan, 2, 3, 4]})
    folder = tmp_path / 'outputs/sales_audit_v1'
    folder.mkdir(parents=True)
    frame.to_parquet(folder / 'cases.parquet')
    report = {'version': 'sales_audit_v1', 'case_seed': 11, 'primary_method': 'profile_catboost',
        'primary_point': 'calibration_max_f1', 'role_audit': {'test': {'rows': 4}},
        'runs': [{'seed': 11, 'metrics': {'calibration_max_f1': {'profile_catboost': {'tp': 1, 'fp': 1, 'fn': 1, 'tn': 1, 'threshold': .5}}}}]}
    monkeypatch.setattr(sales, 'sales_report', lambda root: report)
    return frame, folder


def test_cases_sort_filter_paginate_null_and_do_not_mutate(tmp_path, monkeypatch):
    frame, folder = fixture_cases(tmp_path, monkeypatch)
    original = (folder / 'cases.parquet').read_bytes()
    first = sales.sales_cases(tmp_path, limit=1)
    assert first['total'] == 4 and first['rows'][0]['source_row'] == 2
    second = sales.sales_cases(tmp_path, page=2, limit=1)
    assert second['rows'][0]['source_row'] == 1 and second['rows'][0]['Quant'] is None
    assert sales.sales_cases(tmp_path, 'fn')['rows'][0]['source_row'] == 3
    assert sales.sales_cases(tmp_path, page=50)['rows'] == []
    assert (folder / 'cases.parquet').read_bytes() == original


def test_case_counts_and_decisions_must_match_report(tmp_path, monkeypatch):
    frame, folder = fixture_cases(tmp_path, monkeypatch)
    frame.loc[0, 'outcome'] = 'fn'
    frame.to_parquet(folder / 'cases.parquet')
    with pytest.raises(ValueError, match='case evidence differs'):
        sales.sales_cases(tmp_path)


def test_sales_report_rejects_wrong_version(tmp_path, monkeypatch):
    monkeypatch.setattr(sales, 'verify', lambda *_: {'version': 'wrong'})
    with pytest.raises(ValueError, match='version differs'):
        sales.sales_report(tmp_path)


@pytest.mark.parametrize('changed', ['code', 'source', 'report'])
def test_api_rejects_modified_bound_evidence_without_returning_old_result(tmp_path, changed):
    folder = tmp_path / 'outputs/sales_audit_v1'
    folder.mkdir(parents=True)
    (tmp_path / 'code.py').write_text('original code')
    (tmp_path / 'source.bin').write_bytes(b'original source')
    report = folder / 'report.json'
    report.write_text(json.dumps({'version': 'sales_audit_v1', 'primary_method': 'profile_catboost'}))
    manifest = {'code_sha256': {'code.py': digest(tmp_path / 'code.py')},
        'source_sha256': {'source.bin': digest(tmp_path / 'source.bin')}, 'files_sha256': {'report.json': digest(report)}}
    (folder / 'manifest.json').write_text(json.dumps(manifest))
    target = {'code': tmp_path / 'code.py', 'source': tmp_path / 'source.bin', 'report': report}[changed]
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/sales-audit').status_code == 200
        target.write_bytes(target.read_bytes() + b' ')
        response = client.get('/api/research/sales-audit')
        assert response.status_code == 503 and 'version' not in response.json()
