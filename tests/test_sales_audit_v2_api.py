import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from general_benchmark import service
from ledger_api.main import create_app
from ledger_api.store import Workspace
from sales_audit_v2 import service as sales


def test_v2_routes_fail_closed_read_only_and_independent_of_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(Workspace, 'dataset', lambda *_a, **_k: pytest.fail('No ledger dependency'))
    with TestClient(create_app(root=tmp_path)) as client:
        for path in ['/api/research/sales-audit-v2', '/api/research/sales-audit-v2/cases']:
            assert client.get(path).status_code == 503
            assert client.post(path).status_code == 405
        monkeypatch.setattr(service, 'sales_v2_report', lambda root: {'version': 'sales_audit_v2'})
        assert client.get('/api/research/sales-audit-v2').json()['version'] == 'sales_audit_v2'
        monkeypatch.setattr(service, 'sales_v2_cases', lambda root, outcome, page, limit, change: {'outcome': outcome, 'page': page, 'limit': limit, 'change': change})
        assert client.get('/api/research/sales-audit-v2/cases?change=lost_tp&outcome=fn&page=2&limit=5').json() == {'outcome': 'fn', 'page': 2, 'limit': 5, 'change': 'lost_tp'}
        for query in ['change=wrong', 'outcome=invalid', 'page=0', 'limit=101', 'limit=0', 'page=10001']:
            assert client.get('/api/research/sales-audit-v2/cases?' + query).status_code == 422


def test_v2_research_routes_expert_only_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/sales-audit-v2').status_code == 403
        assert client.get('/api/research/sales-audit-v2/cases').status_code == 403


def cases_fixture(tmp_path, monkeypatch):
    folder = tmp_path / 'outputs/sales_audit_v2'
    folder.mkdir(parents=True)
    frame = pd.DataFrame({'source_row': range(1, 7), 'label': [1, 1, 0, 0, 1, 0], 'score': [.9, .1, .8, .2, .7, .3],
        'threshold': [.5] * 6, 'previous_score': [.1, .9, .2, .8, .7, .3], 'previous_threshold': [.5] * 6,
        'outcome': ['tp', 'fn', 'fp', 'tn', 'tp', 'tn'], 'change': ['new_tp', 'lost_tp', 'new_fp', 'removed_fp', 'same', 'same']})
    frame.to_parquet(folder / 'cases.parquet')
    report = {'version': 'sales_audit_v2', 'primary_method': 'selected_single', 'primary_point': 'calibration_max_f1',
        'case_seed': 11, 'role_audit': {'test': {'rows': 6}}, 'comparison_vs_v1': {},
        'runs': [{'seed': 11, 'changes_vs_v1': {'new_tp': 1, 'lost_tp': 1, 'new_fp': 1, 'removed_fp': 1},
            'metrics': {'calibration_max_f1': {'selected_single': {'threshold': .5, 'tp': 2, 'fp': 1, 'fn': 1, 'tn': 2}}}}]}
    monkeypatch.setattr(sales, 'sales_report', lambda root: report)
    return frame, folder


def test_v2_change_filters_show_both_gains_and_losses_without_mutation(tmp_path, monkeypatch):
    _, folder = cases_fixture(tmp_path, monkeypatch)
    original = (folder / 'cases.parquet').read_bytes()
    for change, row in [('new_tp', 1), ('lost_tp', 2), ('new_fp', 3), ('removed_fp', 4)]:
        result = sales.sales_cases(tmp_path, change=change)
        assert result['total'] == 1 and result['rows'][0]['source_row'] == row
        assert result['counts'] == {'tp': 2, 'fp': 1, 'fn': 1, 'tn': 2}
        assert result['change_counts'] == {'new_tp': 1, 'lost_tp': 1, 'new_fp': 1, 'removed_fp': 1}
    assert sales.sales_cases(tmp_path, outcome='tp', change='lost_tp')['rows'] == []
    assert (folder / 'cases.parquet').read_bytes() == original


def test_v2_rejects_changed_previous_decision_evidence(tmp_path, monkeypatch):
    frame, folder = cases_fixture(tmp_path, monkeypatch)
    frame.loc[0, 'previous_score'] = .9
    frame.to_parquet(folder / 'cases.parquet')
    with pytest.raises(ValueError, match='changes differ'):
        sales.sales_cases(tmp_path)


def test_v2_report_rejects_wrong_version(tmp_path, monkeypatch):
    monkeypatch.setattr(sales, 'verify', lambda *_: {'version': 'sales_audit_v1'})
    with pytest.raises(ValueError, match='version differs'):
        sales.sales_report(tmp_path)
