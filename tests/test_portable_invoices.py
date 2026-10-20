from pathlib import Path
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from portable_invoices import adapters, core, features, pipeline, schema


def sample():
    return [{'record_id': f'r{i}', 'observed_at': f'2025-01-{i+1:02d}T10:00:00Z', 'buyer_id': 'buyer',
             'supplier_id': 'seller', 'currency': 'USD', 'amount': str(100 + i), 'payment_terms_days': 30}
            for i in range(5)]


def test_schema_rejects_labels_duplicate_ids_missing_units_and_invalid_money():
    row = sample()[0]
    for key in ['fraud_injected', 'failure_type', 'expected_answer', 'supplier_category']:
        with pytest.raises(ValidationError):
            schema.InvoiceEvent.model_validate({**row, key: 1})
    for bad in [0, -1, 'NaN', 'Infinity', True]:
        with pytest.raises(ValidationError):
            schema.InvoiceEvent.model_validate({**row, 'amount': bad})
    with pytest.raises(ValidationError):
        schema.InvoiceEvent.model_validate({k: v for k, v in row.items() if k != 'currency'})
    with pytest.raises(ValidationError):
        schema.InvoiceEvent.model_validate({**row, 'observed_at': '2025-01-01T10:00:00'})
    with pytest.raises(ValidationError):
        schema.ScoreRequest(events=[row, row])


def test_common_features_are_money_unit_and_identity_invariant():
    rows = sample()
    expected = features.build(schema.frame(rows))
    shifted = deepcopy(rows)
    for row in shifted:
        row['record_id'] += '_new'
        row['buyer_id'], row['supplier_id'] = 'different_buyer', 'different_seller'
        row['amount'] = str(float(row['amount']) * 1000000)
    actual = features.build(schema.frame(shifted))
    assert len(expected.columns) == 41
    np.testing.assert_allclose(actual.to_numpy(), expected.to_numpy(), rtol=1e-10, atol=1e-10)
    assert not any('bank' in c or 'country' in c or 'category' in c for c in expected)


def test_currency_isolation_and_missing_terms_preserved():
    rows = sample()[:3]
    rows[1]['currency'] = 'EUR'
    rows[2]['payment_terms_days'] = None
    x = features.build(schema.frame(rows))
    assert x.buyer_history_count.tolist() == [0., 0., 1.]
    assert x.edge_history_count.tolist() == [0., 0., 1.]
    assert x.payment_terms_missing.tolist() == [0., 0., 1.]
    assert x.closest7_terms_known.iloc[2] == 0
    assert x.buyer_age_days.iloc[2] == 2


def test_history_never_uses_future_or_same_timestamp_rows():
    rows = sample()
    prefix = features.build(schema.frame(rows[:3]))
    full = features.build(schema.frame(rows))
    np.testing.assert_array_equal(prefix, full.iloc[:3])
    rows[1]['observed_at'] = rows[0]['observed_at']
    rows[1]['amount'] = rows[0]['amount']
    x = features.build(schema.frame(rows))
    assert x.edge_history_count.iloc[:2].tolist() == [0., 0.]
    assert x.near7_count.iloc[:2].tolist() == [0., 0.]
    reversed_x = features.build(schema.frame(list(reversed(rows)))).loc[x.index]
    np.testing.assert_allclose(x, reversed_x)


def test_adapters_ignore_target_metadata_and_do_not_invent_vendor_fields():
    raw = pd.DataFrame({'transaction_id': ['a'], 'timestamp': [1704067200], 'buyer_id': ['b'], 'supplier_id': ['s'],
                        'amount': [100], 'payment_terms_days': [30], 'fraud_injected': [1], 'fraud_topology': ['T1']})
    first = adapters.synb2b(raw)
    raw['fraud_injected'], raw['fraud_topology'] = 0, 'T5'
    pd.testing.assert_frame_equal(first, adapters.synb2b(raw))
    invoice = pd.DataFrame({'invoice_id': ['i'], 'created_at': ['2025-01-01T08:00:00'], 'vendor_id': ['v'],
        'currency': ['EUR'], 'invoice_total': ['100'], 'payment_terms': ['NET45'], 'country': ['ZZ'],
        'vendor_type': ['company'], 'bank_account_token': ['future_bank'], 'failure_type': ['F01']})
    converted, rejected = adapters.finrca(invoice, 'tenant')
    assert not rejected and converted.payment_terms_days.iloc[0] == 45
    assert converted.buyer_id.iloc[0] == 'tenant' and list(converted) == schema.FIELDS
    invoice['invoice_total'] = '-5'
    # No valid positives is an error, not a silent empty success.
    with pytest.raises(ValueError):
        adapters.finrca(invoice, 'tenant')


def test_net_terms_parser_does_not_guess_unknown_agreements():
    assert schema.terms('NET30') == 30 and schema.terms('Net 45') == 45
    assert schema.terms('DUE_ON_RECEIPT') == 0
    assert schema.terms('2%10 unknown') is None


def test_no_refit_or_target_generation_without_freeze(tmp_path):
    with pytest.raises(FileNotFoundError, match='plan.json|freeze.json'):
        pipeline.generate(tmp_path)
    folder = tmp_path / 'outputs' / core.VERSION
    folder.mkdir(parents=True)
    (folder / 'freeze.json').write_text('{}')
    with pytest.raises(FileExistsError, match='No refitting'):
        pipeline.train(tmp_path)


def test_published_registration_binds_features_and_single_source_only_fit():
    root = Path(__file__).resolve().parents[1]
    path = root / 'docs/benchmarks' / core.VERSION / 'plan.json'
    if not path.exists():
        pytest.skip('Portable registration not published yet')
    record = pipeline.read(path)
    pipeline.unchanged(root, record)
    assert record['features'] == features.COLUMNS
    assert record['source_test_seeds'] == core.SOURCE_TEST_SEEDS
    assert not set(core.TARGET_SEEDS).intersection(core.SOURCE_TEST_SEEDS)


def test_api_rejects_invalid_contract_and_does_not_train(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from catboost import CatBoostClassifier
    from portable_invoices.service import router
    monkeypatch.setattr(CatBoostClassifier, 'fit', lambda *a, **k: pytest.fail('Inference must never fit'))
    app = FastAPI()
    app.include_router(router(tmp_path), prefix='/api/research')
    with TestClient(app) as client:
        assert client.get('/api/research/portable-invoices').status_code == 503
        assert client.post('/api/research/portable-invoices/score', json={'events': sample()}).status_code == 503
        assert client.post('/api/research/portable-invoices/score', json={'events': sample(), 'threshold': .1}).status_code == 422
        rows = sample()
        rows[0]['fraud_injected'] = 1
        assert client.post('/api/research/portable-invoices/score', json={'events': rows}).status_code == 422
        assert client.get('/api/research/portable-invoices/cases?limit=101').status_code == 422


def test_published_results_bind_model_prediction_lock_and_all_case_denominators():
    """Runs in CI without private weights or raw data; never drops abstentions."""
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/benchmarks' / core.VERSION
    published = pipeline.read(folder / 'publication.json')
    for name, checksum in published['files_sha256'].items():
        assert pipeline.sha(folder / name) == checksum
    plan, freeze = pipeline.read(folder / 'plan.json'), pipeline.read(folder / 'freeze.json')
    report = pipeline.read(folder / 'report.json')
    lock = pipeline.read(folder / 'prediction_lock.json')
    manifest = pipeline.read(folder / 'manifest.json')
    assert published['protocol_commit'].startswith('1426d86')
    assert freeze['plan_sha256'] == report['plan_sha256'] == pipeline.sha(folder / 'plan.json')
    assert lock['freeze_sha256'] == report['freeze_sha256'] == pipeline.sha(folder / 'freeze.json')
    assert report['prediction_lock_sha256'] == pipeline.sha(folder / 'prediction_lock.json')
    assert manifest['artifacts']['report.json'] == pipeline.sha(folder / 'report.json')
    assert manifest['artifacts']['model.cbm'] == freeze['model_sha256'] == report['model_sha256']
    assert report['target_training_rows'] == report['target_calibration_rows'] == 0
    assert report['fit_count'] == 1 and freeze['fit_rows'] == report['source_training_rows'] == 360000
    assert len(report['cohorts']) == 6 and len(report['features']) == 41
    assert lock['target_labels_used_for_prediction'] is False
    for c in report['cohorts']:
        assert c['model_sha256'] == report['model_sha256'] and c['threshold'] == report['threshold']
        assert c['scored_cases'] + c['abstained_cases'] == c['cases']
        m = c['scored_metrics']
        assert m['tp'] + m['fp'] + m['tn'] + m['fn'] == c['scored_cases']
        assert m['tp'] + m['fn'] + c['positive_abstentions'] == c['positive_cases']
        assert m['precision'] == pytest.approx(m['tp'] / (m['tp'] + m['fp']))
        assert m['recall'] == pytest.approx(m['tp'] / (m['tp'] + m['fn']))
        assert c['all_positive_case_detection'] == pytest.approx(m['tp'] / c['positive_cases'])
        assert sum(t['cases'] for t in c['by_type']) == c['cases']
        name = f"worlds/{c['kind']}_{c['seed']}/generation.json"
        generation = pipeline.read(folder / name)
        assert generation['freeze_sha256'] == pipeline.sha(folder / 'freeze.json')
        assert generation['quality']['passed'] is True
        assert 'evaluation_labels.csv' in generation['files_sha256']
        assert pipeline.sha(folder / name) == lock['artifacts'][name]
    assert plan['features'] == report['features']
    assert report['success'] == all(c['scored_metrics']['precision'] >= .9 and c['scored_metrics']['recall'] >= .9
                                  and c['all_positive_case_detection'] >= .9 for c in report['cohorts'] if c['kind'] == 'finrca')


def test_mutated_evaluation_labels_fail_source_integrity_check(tmp_path):
    from finrca_benchmark.core import write_once, sha
    out = tmp_path / 'study'
    folder = out / 'worlds' / 'test'
    folder.mkdir(parents=True)
    write_once(out / 'freeze.json', {})
    label = folder / 'evaluation_labels.csv'
    label.write_text('case_id,y\na,0\n')
    write_once(folder / 'generation.json', {'freeze_sha256': sha(out / 'freeze.json'), 'files_sha256': {'evaluation_labels.csv': sha(label)}})
    pipeline.verify_world(folder, {})
    label.write_text('case_id,y\na,1\n')
    with pytest.raises(ValueError, match='bytes differ'):
        pipeline.verify_world(folder, {})


ARTIFACTS = Path(__file__).resolve().parents[1] / 'outputs' / core.VERSION / 'manifest.json'


@pytest.mark.skipif(not ARTIFACTS.exists(), reason='Local cross-source model and data not redistributed')
def test_all_six_cohorts_really_use_one_frozen_classifier():
    from portable_invoices import service
    root = Path(__file__).resolve().parents[1]
    report = pipeline.verify(root)
    assert report['fit_count'] == 1 and report['target_training_rows'] == report['target_calibration_rows'] == 0
    assert len(report['cohorts']) == 6
    assert {c['model_sha256'] for c in report['cohorts']} == {report['model_sha256']}
    assert {c['threshold'] for c in report['cohorts']} == {report['threshold']}
    assert sum(c['cases'] for c in report['cohorts'] if c['kind'] == 'synb2b') == 300000
    assert sum(c['cases'] for c in report['cohorts'] if c['kind'] == 'finrca') == 6750
    cohort = 'finrca_' + str(core.TARGET_SEEDS[0])
    expected = next(c for c in report['cohorts'] if c['kind'] == 'finrca' and c['seed'] == core.TARGET_SEEDS[0])
    for outcome in ['fp', 'fn', 'abstained']:
        result = service.cases(root, cohort, outcome)
        assert result['total'] == (expected['abstained_cases'] if outcome == 'abstained' else expected['scored_metrics'][outcome])
    chosen = service.cases(root, cohort, 'flagged')['rows'][0]
    reason = service.explanation(root, cohort, chosen['case_id'])
    assert len(reason['features']) == 41 and reason['additivity_error'] < 1e-7
    np.testing.assert_allclose(reason['score'], chosen['score'], atol=1e-7)
    skipped = service.cases(root, cohort, 'abstained')['rows'][0]
    reason = service.explanation(root, cohort, skipped['case_id'])
    assert reason['status'] == 'abstained' and 'features' not in reason and 'score' not in reason


@pytest.mark.skipif(not ARTIFACTS.exists(), reason='Local cross-source model and data not redistributed')
def test_operational_api_uses_same_weights_without_persistence_or_refit(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from catboost import CatBoostClassifier
    from portable_invoices import service
    root = Path(__file__).resolve().parents[1]
    out = root / 'outputs' / core.VERSION
    before = pipeline.sha(out / 'model.cbm'), pipeline.sha(out / 'freeze.json')
    monkeypatch.setattr(CatBoostClassifier, 'fit', lambda *a, **k: pytest.fail('Operational scoring refitted model'))
    app = FastAPI()
    app.include_router(service.router(root), prefix='/api/research')
    with TestClient(app) as client:
        response = client.post('/api/research/portable-invoices/score', json={'events': sample()})
        assert response.status_code == 200
        result = response.json()
        assert result['model_sha256'] == before[0] and result['refitted'] is False and len(result['rows']) == 5
        assert client.get('/api/research/portable-invoices/explanation/missing/id').status_code == 404
    assert before == (pipeline.sha(out / 'model.cbm'), pipeline.sha(out / 'freeze.json'))
