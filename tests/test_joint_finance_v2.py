from types import SimpleNamespace
from pathlib import Path
import json

import numpy as np
import pandas as pd
import pytest

from joint_finance import core as old
from joint_finance_v2 import core, features, pipeline, worlds


def modules():
    return {'registry': SimpleNamespace(FEATURES=[
        SimpleNamespace(name='missing_po', source_tables='purchase_orders', feature_type='binary')])}


def invoices():
    return pd.DataFrame({
        'transaction_id': ['a', 'b', 'c', 'd'],
        'timestamp': [1704067200, 1704240000, 1704240000, 1704326400],
        'buyer_id': ['B'] * 4, 'supplier_id': ['S'] * 4,
        'amount': [100., 102., 104., 105.], 'payment_terms_days': [30] * 4,
        'supplier_bank_account': ['BANK1', 'BANK2', 'BANK1', 'BANK2'],
        'supplier_category': ['Parts'] * 4, 'buyer_country': ['TR'] * 4,
    })


def test_context_adds_observed_bank_change_without_labels_or_raw_ids():
    raw = invoices()
    result = features.synb2b(raw, modules())
    poisoned = raw.assign(fraud_injected=1, fraud_topology='all fraud', memo='F01')
    pd.testing.assert_frame_equal(result, features.synb2b(poisoned, modules()))
    assert result.loc['b', 'context__supplier_bank_changed'] == 1
    assert result.context_observed.eq(1).all()
    assert result['relation__missing_po'].isna().all()
    assert not any(c in result for c in ['buyer_id', 'supplier_id', 'fraud_injected'])
    assert result.select_dtypes('number').shape == result.shape


def test_future_and_same_timestamp_rows_do_not_change_past_context():
    raw = invoices()
    before = features.synb2b(raw.iloc[:2], modules())
    full = features.synb2b(raw, modules())
    pd.testing.assert_frame_equal(before, full.loc[before.index])
    shuffled = features.synb2b(raw.iloc[[3, 2, 1, 0]], modules())
    pd.testing.assert_frame_equal(full, shuffled.loc[full.index])
    renamed = raw.replace({'B': 'OTHER_BUYER', 'S': 'OTHER_SUPPLIER',
                           'BANK1': 'NEW1', 'BANK2': 'NEW2'})
    pd.testing.assert_frame_equal(full, features.synb2b(renamed, modules()))


def test_unavailable_context_is_unknown_not_bank_mismatch():
    base = features.previous.synb2b(invoices(), modules())
    extended = features.extend(base, None, modules())
    assert extended.context_observed.eq(0).all()
    assert extended.filter(like='context__').isna().all().all()
    pd.testing.assert_frame_equal(base, extended[base.columns])


def test_fresh_tests_and_unchanged_training_budget():
    assert core.SOURCE_TRAIN == old.SOURCE_TRAIN and core.FIN_TRAIN == old.FIN_TRAIN
    assert core.PARAMETERS == old.PARAMETERS
    assert core.FIN_CAL == old.FIN_CAL and core.SOURCE_CAL == old.SOURCE_CAL
    assert not set(core.FIN_TEST + core.SOURCE_TEST) & set(old.FIN_TEST + old.SOURCE_TEST + core.FIN_CAL + core.SOURCE_CAL + core.FIN_TRAIN + core.SOURCE_TRAIN)
    assert len(features.CONTEXT) == 72
    with pytest.raises(ValueError, match='reuses'):
        pipeline.generate('.', 'calibration')


def test_test_generation_requires_frozen_model(tmp_path):
    from finrca_benchmark.core import write_once
    out = tmp_path / 'outputs' / core.VERSION
    write_once(out / 'plan.json', {'code_sha256': {}})
    with pytest.raises(FileNotFoundError, match='freeze.json'):
        worlds.generate(tmp_path, 'synb2b', core.SOURCE_TEST[0], 'test')
    assert not (out / 'worlds').exists()


def test_observation_text_depends_only_on_inputs():
    from joint_finance_v2.service import observations
    row = pd.Series({'relations_observed': 0., 'context_observed': 1.,
                     'context__supplier_bank_changed': 1.,
                     'context__pair_same_context_7d_count': 2.,
                     'context__bank_prior_supplier_count': 3.})
    assert observations(row) == observations(pd.concat([row, pd.Series({'y': 1, 'type': 'F01', 'score': 1.})]))
    assert any('hesabı' in t for t in observations(row))
    unknown = row.copy()
    unknown['context_observed'] = 0.
    assert not any('daha önce gözlenen hesabından farklı' in t for t in observations(unknown))


def test_reference_invoices_reproduce_frozen_context_and_are_strictly_past():
    from joint_finance_v2.service import related_history
    raw = invoices()
    x = features.synb2b(raw, modules())
    evidence = related_history(raw.assign(y=1, failure_type='poison'), 'd', x.loc['d'])
    assert {r['record']['transaction_id'] for r in evidence} == {'b', 'c'}
    assert all(r['record']['timestamp'] < raw.iloc[-1].timestamp for r in evidence)
    assert all('y' not in r['record'] and 'failure_type' not in r['record'] for r in evidence)
    assert related_history(raw, 'b', x.loc['b'])[0]['record']['transaction_id'] == 'a'
    tampered = x.loc['d'].copy()
    tampered['context__pair_history_7d_count'] += 1
    with pytest.raises(ValueError, match='differs'):
        related_history(raw, 'd', tampered)


def test_case_differences_include_both_gains_and_regressions(monkeypatch):
    from joint_finance_v2 import service
    rows = pd.DataFrame({'case_id': ['gain', 'loss', 'extra_fp', 'removed_fp'],
        'score': [.8, .2, .7, .1], 'alarm': [True, False, True, False],
        'previous_alarm': [False, True, False, True], 'outcome': ['tp', 'fn', 'fp', 'tn']}).set_index('case_id')
    report = {'models': {core.CANDIDATE: {'model_sha256': 'x', 'threshold': .5}}}
    monkeypatch.setattr(service, 'context', lambda *_: (report, None, rows))
    for outcome, identity in [('new_tp', 'gain'), ('lost_tp', 'loss'), ('new_fp', 'extra_fp'), ('removed_fp', 'removed_fp')]:
        result = service.cases('.', 'dummy', outcome)
        assert result['total'] == 1
        assert result['rows'][0]['case_id'] == identity
    with pytest.raises(ValueError):
        service.cases('.', 'dummy', 'not_a_filter')


def test_api_fails_closed_without_artifacts(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from joint_finance_v2.service import router
    app = FastAPI()
    app.include_router(router(tmp_path))
    client = TestClient(app)
    assert client.get('/joint-finance-v2').status_code == 503
    assert client.get('/joint-finance-v2/cases?cohort=unknown').status_code == 404
    assert client.get('/joint-finance-v2/cases?limit=0').status_code == 422


def test_plan_binds_current_code_and_registration_history():
    from finrca_benchmark.core import sha
    root = Path(__file__).resolve().parents[1]
    published = root / 'docs/benchmarks' / core.VERSION
    plan = json.loads((published / 'plan.json').read_text())
    first = json.loads((published / 'initial_registration_before_lf_correction.json').read_text())
    assert len(plan['features']) == 232
    assert plan['roles']['source_test'] == core.SOURCE_TEST
    assert plan['parameters'] == old.PARAMETERS
    assert set(plan) == set(first)
    for name, digest in plan['code_sha256'].items():
        assert sha(root / name) == digest, name
    differences = [key for key in plan['code_sha256'] if plan['code_sha256'][key] != first['code_sha256'][key]]
    assert differences == ['joint_finance_v2/__init__.py']


def test_local_complete_bundle_and_exact_explanation():
    from joint_finance_v2 import service
    root = Path(__file__).resolve().parents[1]
    if not (root / 'outputs' / core.VERSION / 'manifest.json').exists():
        pytest.skip('Local frozen V2 artifacts absent')
    report = pipeline.verify(root)
    assert len(report['cohorts']) == 6
    assert report['source_test_cases'] == 300000 and report['finrca_test_cases'] == 6750
    for c in report['cohorts']:
        for method in core.METHODS:
            result = c['methods'][method]
            assert result['model_sha256'] == report['models'][method]['model_sha256']
            assert result['threshold'] == report['models'][method]['threshold']
            assert result['abstained_cases'] == 0
            m = result['metrics']
            assert m['tp'] + m['fp'] + m['fn'] + m['tn'] == c['cases']
    for cohort in [f'synb2b_{core.SOURCE_TEST[0]}', f'finrca_{core.FIN_TEST[0]}']:
        case = service.cases(root, cohort, 'all', limit=1)['rows'][0]
        result = service.explanation(root, cohort, case['case_id'])
        assert len(result['features']) == 232
        assert result['additivity_error'] < 1e-7
        assert result['score'] == pytest.approx(case['score'], abs=1e-7)
        assert result['source_records']
        if cohort.startswith('finrca_'):
            assert all(f['value'] is None for f in result['features'] if f['feature'].startswith('context__'))


def test_published_metadata_chain_and_denominators():
    from finrca_benchmark.core import read, sha
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/benchmarks' / core.VERSION
    if not (folder / 'publication.json').exists():
        pytest.skip('V2 experiment not yet published')
    published, report = read(folder / 'publication.json'), read(folder / 'report.json')
    for name, digest in published['metadata_sha256'].items():
        assert sha(folder / name) == digest
    assert published['all_v1_development_features_identical'] is True
    assert report['promoted'] is False
    gate = True
    differences = []
    for c in report['cohorts']:
        m = c['methods'][core.CANDIDATE]['metrics']
        assert sum(m[k] for k in ['tp', 'fp', 'fn', 'tn']) == c['cases']
        assert m['recall'] == pytest.approx(m['tp'] / (m['tp'] + m['fn']))
        assert m['precision'] == pytest.approx(m['tp'] / (m['tp'] + m['fp']))
        gate &= m['precision'] >= .9 and m['recall'] >= .9
        differences.append(m['average_precision'] - c['methods']['joint_hgb']['metrics']['average_precision'])
    assert report['success'] == gate
    assert report['equal_world_ap_delta_vs_hgb'] == pytest.approx(np.mean(differences))
    paired = read(folder / 'paired_changes.json')
    assert len(paired['same_v1_feature_values_checked']) == 11
    for change, cohort in zip(paired['cohorts'], report['cohorts']):
        a, b = [cohort['methods'][name]['metrics'] for name in [core.CANDIDATE, 'v1_joint_catboost']]
        assert change['new_tp'] - change['lost_tp'] == a['tp'] - b['tp']
        assert change['new_fp'] - change['removed_fp'] == a['fp'] - b['fp']
