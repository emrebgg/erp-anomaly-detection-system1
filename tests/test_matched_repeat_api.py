from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ledger_api.main import create_app
from matched_repeat import service
from matched_repeat.core import VERSION, FEATURES


def test_case_thresholds_follow_seed_identity_not_report_order(tmp_path, monkeypatch):
    folder = tmp_path / 'outputs' / VERSION
    network = folder / 'networks/2026101841'
    network.mkdir(parents=True)
    pd.DataFrame({'transaction_id': ['a', 'b'], 'fraud_injected': [1, 0]}).to_parquet(network / 'source.parquet')
    np.savez_compressed(folder / '2026101841_11.npz', source_id=np.array(['a', 'b']), y=np.array([1, 0]),
        control74=np.array([.4, .2]), repeat90=np.array([.8, .3]))
    metrics = {'repeat90': {'threshold': .5, 'tp': 1, 'fp': 0, 'fn': 0, 'tn': 1}, 'control74': {'threshold': .5}}
    report = {'cohorts': [{'seed': 2026101841, 'runs': [{'seed': 22, 'metrics': {}}, {'seed': 11, 'metrics': metrics}]}]}
    monkeypatch.setattr(service, 'verify', lambda _: report)
    _, rows = service.context(tmp_path, 2026101841)
    assert rows.change.tolist() == ['new_tp', 'same']
    report['cohorts'][0]['runs'] = [{'seed': 22, 'metrics': metrics}]
    with pytest.raises(ValueError, match='seed11'):
        service.context(tmp_path, 2026101841)


def test_matched_api_missing_evidence_validation_read_only_and_expert_guard(tmp_path, monkeypatch):
    with TestClient(create_app(root=tmp_path)) as client:
        for suffix in ['', '/cases', '/explanation/2026101841/TX00000000']:
            assert client.get('/api/research/matched-repeat' + suffix).status_code == 503
            assert client.post('/api/research/matched-repeat' + suffix).status_code == 405
        assert client.get('/api/research/matched-repeat/cases?cohort=1').status_code == 404
        for query in ['page=0', 'limit=101', 'change=typo', 'cohort=-1']:
            assert client.get('/api/research/matched-repeat/cases?' + query).status_code == 422
        assert client.get('/api/research/matched-repeat/explanation/0/id').status_code == 422
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/matched-repeat').status_code == 403
        assert client.get('/api/research/matched-repeat/cases').status_code == 403


def test_local_paired_changes_native_explanations_and_api():
    root = Path(__file__).resolve().parents[1]
    if not (root / 'outputs' / VERSION / 'manifest.json').exists():
        pytest.skip('Matched fitted artifacts not installed')
    for cohort in [2026101841, 2026101842, 2026101843]:
        for change in ['new_tp', 'lost_tp', 'new_fp', 'removed_fp', 'fn', 'fp', 't2', 'all']:
            cases = service.cases(root, cohort, change, limit=3)
            assert cases['version'] == VERSION and cases['model_seed'] == 11 and len(cases['rows']) <= 3
            for row in cases['rows']:
                if change in ['new_tp', 'lost_tp', 'new_fp', 'removed_fp']:
                    assert row['change'] == change
                elif change in ['fp', 'fn']:
                    assert row['outcome'] == change
                elif change == 't2':
                    assert row['fraud_topology'] == 'T2_invoice_cycling'
                if change in ['new_tp', 'lost_tp', 'new_fp', 'removed_fp']:
                    assert row['control74_alarm'] != row['repeat90_alarm']
        rows = service.cases(root, cohort, 'new_tp', limit=1)['rows']
        row = rows[0] if rows else service.cases(root, cohort, 't2', limit=1)['rows'][0]
        reason = service.explanation(root, cohort, row['transaction_id'])
        assert reason['model_seed'] == 11 and 'fraud_injected' not in reason['facts']
        for method, result in reason['models'].items():
            assert [f['feature'] for f in result['features']] == FEATURES[method]
            assert result['additivity_error'] < 1e-7
            assert np.isclose(result['score'], row[method + '_score'], atol=1e-10)
        with pytest.raises(LookupError):
            service.explanation(root, cohort, 'nonexistent')
    with TestClient(create_app(root=root)) as client:
        assert client.get('/api/research/matched-repeat').status_code == 200
        assert client.get('/api/research/matched-repeat/cases?change=new_tp').status_code == 200
        assert client.get('/api/research/matched-repeat/explanation/2026101841/nonexistent').status_code == 404
