from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import csv

import numpy as np
import pandas as pd
import pytest

from joint_finance import core, features, metrics, pipeline, worlds
from portable_invoices import features as history


def definitions():
    return SimpleNamespace(registry=SimpleNamespace(FEATURES=[
        SimpleNamespace(name='invoice_total', source_tables='invoices', feature_type='numeric'),
        SimpleNamespace(name='missing_po', source_tables='purchase_orders', feature_type='binary'),
        SimpleNamespace(name='invoice_status', source_tables='invoices', feature_type='categorical'),
        SimpleNamespace(name='fx_event_count', source_tables='audit_log', feature_type='numeric'),
        SimpleNamespace(name='vendor_name_length', source_tables='vendors', feature_type='numeric'),
    ]))


def test_unobserved_relations_are_unknown_not_failed_joins():
    modules = definitions().__dict__
    original = pd.DataFrame(np.ones((2, 41)), index=['i1', 'i2'], columns=history.COLUMNS)
    result = features.expand_history(original, modules)
    assert result['relations_observed'].tolist() == [0., 0.]
    assert result['relation__missing_po'].isna().all()
    assert not any('status' in c or 'fx_event' in c or 'vendor_name' in c for c in result)
    np.testing.assert_array_equal(result.iloc[:, :41], original)
    with pytest.raises(ValueError, match='schema'):
        features.validate(result.assign(failure_type=1), modules)
    with pytest.raises(ValueError, match='Infinite'):
        features.validate(result.assign(relation__invoice_total=np.inf), modules)


def test_equal_source_weights_do_not_let_larger_source_dominate():
    groups = ['synb2b_a'] * 20 + ['synb2b_b'] * 10 + ['finrca_a'] * 3 + ['finrca_b'] * 7 + ['finrca_c'] * 5
    weights = pipeline.equal_source_weights(groups)
    assert weights.sum() == pytest.approx(len(groups))
    for source in ['synb2b', 'finrca']:
        mask = np.asarray([g.startswith(source) for g in groups])
        assert weights[mask].sum() == pytest.approx(len(groups) / 2)
        totals = [weights[np.asarray(groups) == g].sum() for g in set(groups) if g.startswith(source)]
        assert len(set(round(t, 8) for t in totals)) == 1


@pytest.mark.parametrize('feasible', [True, False])
def test_global_threshold_matches_exhaustive_equal_world_selection(feasible):
    y = np.array([0, 1] * 20 + [0, 1] * 15)
    group = np.array(['source'] * 40 + ['finance'] * 30)
    scores = np.linspace(.01, .99, len(y)) if not feasible else np.where(y, .7, .1) + np.arange(len(y)) * .001
    selected, record = metrics.operating_point(y, scores, group)
    all_options = [(float(t), metrics.grouped(y, scores, group, float(t))) for t in np.unique(scores)]
    eligible = [(t, r) for t, r in all_options if r['precision_gate']]
    if eligible:
        expected = max(eligible, key=lambda pair: (pair[1]['macro_recall'], pair[1]['macro_f1'], pair[1]['macro_precision'], pair[0]))
    else:
        expected = max(all_options, key=lambda pair: (pair[1]['macro_f1'], pair[1]['macro_recall'], pair[1]['macro_precision'], pair[0]))
    assert selected == expected[0]
    assert record['precision_gate'] == feasible
    with pytest.raises(ValueError):
        metrics.operating_point(y, scores, ['same'] * len(y))


def test_generation_requires_registered_role_and_frozen_weights(tmp_path):
    from finrca_benchmark.core import write_once
    out = tmp_path / 'outputs' / core.VERSION
    write_once(out / 'plan.json', {'code_sha256': {}})
    with pytest.raises(ValueError, match='Unregistered'):
        worlds.generate(tmp_path, 'finrca', core.FIN_TRAIN[0], 'test')
    with pytest.raises(FileNotFoundError, match='freeze.json'):
        worlds.generate(tmp_path, 'finrca', core.FIN_TEST[0], 'test')
    assert not (out / 'worlds').exists()


def test_raw_labels_are_verified_again_before_evaluation_read(tmp_path):
    from finrca_benchmark.core import write_once, sha
    out = tmp_path / 'outputs' / core.VERSION
    folder = out / 'worlds' / 'finrca_test'; folder.mkdir(parents=True)
    write_once(out / 'plan.json', {}); write_once(out / 'freeze.json', {})
    label = folder / 'evaluation_labels.csv'; label.write_text('case_id,y\na,0\n')
    write_once(folder / 'generation.json', {'role': 'test', 'plan_sha256': sha(out / 'plan.json'),
        'freeze_sha256': sha(out / 'freeze.json'), 'files_sha256': {'evaluation_labels.csv': sha(label)}})
    pipeline.verify_world(tmp_path, folder, 'test')
    label.write_text('case_id,y\na,1\n')
    with pytest.raises(ValueError, match='source bytes differ'):
        pipeline.verify_world(tmp_path, folder, 'test')


SOURCE = Path(__file__).resolve().parents[1] / 'data/finrca/raw/76c93ec32536e29826e2ab9e68b58e0351410bc7'


@pytest.fixture
def financial_source():
    if not SOURCE.exists():
        pytest.skip('Pinned public FinRCA source must be prepared locally')
    from finrca_benchmark import source
    return source.modules(SOURCE)


def fixture_tables(folder, modules):
    schema = modules['schema'].TABLE_SCHEMAS
    rows = {name: [] for name in schema}
    rows['vendors'] = [{'vendor_id': 'V1', 'vendor_name': 'Ordinary', 'currency': 'USD', 'payment_terms': 'NET30', 'vendor_status': 'ACTIVE'}]
    rows['purchase_orders'] = [{'po_id': 'P1', 'vendor_id': 'V1', 'currency': 'USD', 'po_total': '100', 'subtotal': '100', 'tax': '0', 'shipping': '0', 'po_date': '2025-01-01'}]
    rows['po_lines'] = [{'po_id': 'P1', 'po_line_id': 'PL1', 'quantity': '2', 'unit_price': '50', 'line_amount': '100'}]
    rows['invoices'] = [{'invoice_id': 'I1', 'vendor_id': 'V1', 'po_id': 'P1', 'invoice_number': 'NORMAL1', 'currency': 'USD',
        'invoice_total': '120', 'subtotal': '100', 'tax': '20', 'shipping': '0', 'invoice_date': '2025-01-02',
        'received_date': '2025-01-02', 'due_date': '2025-02-01', 'created_at': '2025-01-02T10:00:00', 'payment_terms': 'NET30', 'status': 'OPEN'}]
    rows['invoice_lines'] = [{'invoice_id': 'I1', 'invoice_line_id': 'IL1', 'po_line_id': 'PL1', 'quantity': '2', 'unit_price': '50', 'line_amount': '100'}]
    for table, fields in schema.items():
        with (folder / (table + '.csv')).open('w', encoding='utf8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader(); writer.writerows([{k: r.get(k, '') for k in fields} for r in rows[table]])


def test_operational_joins_and_forbidden_provenance_boundary(tmp_path, financial_source, monkeypatch):
    modules = financial_source
    fixture_tables(tmp_path, modules)
    (tmp_path / 'audit_log.csv').write_text('THIS FILE MUST NEVER BE OPENED')
    original = Path.open
    opened = []
    def guarded(path, *a, **kw):
        opened.append(path.name)
        assert path.name not in ['audit_log.csv', 'evaluation_labels.csv', 'case_entity_records.jsonl']
        return original(path, *a, **kw)
    monkeypatch.setattr(Path, 'open', guarded)
    route = [{'case_id': 'C1', 'primary_entity_type': 'invoice', 'primary_entity_id': 'I1'}]
    x, audit = features.finrca(tmp_path, route, 'ledger', modules)
    assert len(x.columns) == 159
    assert x.relation__invoice_po_total_abs_diff.iloc[0] == 20
    assert x.relation__invoice_po_vendor_match.iloc[0] == 1
    assert x.relation__po_found.iloc[0] == 1
    assert x.relations_observed.iloc[0] == 1
    assert audit['source_access']['status'] == 'PASS' and len(set(opened)) == 13
    assert audit['source_access']['prohibited_column_accesses'] == []
    # Note/provenance values are not consulted even when present in raw schema.
    with original(tmp_path / 'invoices.csv', encoding='utf8', newline='') as handle:
        rows = list(csv.DictReader(handle))
    rows[0]['duplicate_reference'] = 'FRAUD_LABEL_DO_NOT_READ'
    with original(tmp_path / 'invoices.csv', 'w', encoding='utf8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=modules['schema'].TABLE_SCHEMAS['invoices'])
        writer.writeheader(); writer.writerows(rows)
    poisoned, _ = features.finrca(tmp_path, route, 'ledger', modules)
    pd.testing.assert_frame_equal(x, poisoned)
    with pytest.raises(ValueError, match='Unwhitelisted'):
        features.finrca(tmp_path, [{**route[0], 'failure_type': 'F02'}], 'ledger', modules)


def test_joint_plan_will_keep_world_roles_disjoint():
    assert not set(core.SOURCE_TEST) & set(core.SOURCE_TRAIN + core.SOURCE_CAL)
    assert not set(core.FIN_TEST) & set(core.FIN_TRAIN + core.FIN_CAL)
    assert core.CANDIDATE == 'joint_catboost'
    assert all(m in core.PARAMETERS for m in core.METHODS)


def test_observations_use_only_observed_relations_and_never_labels():
    from joint_finance.service import observations
    unknown = pd.Series({'relations_observed': 0., 'relation__missing_bank_transaction': 1., 'failure_type': 'F12'})
    assert len(observations(unknown)) == 1 and 'gözlenmiyor' in observations(unknown)[0]
    row = pd.Series({'relations_observed': 1., 'relation__invoice_po_vendor_match': 0.,
                     'relation__invoice_po_total_abs_diff': 20., 'relation__payment_bank_token_match': -1.})
    first = observations(row)
    assert any('satıcısı' in text for text in first) and any('20' in text for text in first)
    assert not any('tokenı farklı' in text for text in first)
    row['y'], row['failure_type'], row['expected_answer'] = 0, 'NO_FAILURE', 'normal'
    assert observations(row) == first
    row['y'], row['failure_type'], row['expected_answer'] = 1, 'F02', 'fraud'
    assert observations(row) == first
    unpaid = pd.Series({'relations_observed': 1., 'relation__scope_payment_count': 0.,
                        'relation__missing_bank_transaction': 1., 'relation__invoice_paid_abs_diff': 100.})
    assert not any('banka kaydı bulunamadı' in text or 'ödeme toplam farkı' in text for text in observations(unpaid))


def test_inference_router_never_fits_and_rejects_label_injection(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from catboost import CatBoostClassifier
    from joint_finance.service import router
    monkeypatch.setattr(CatBoostClassifier, 'fit', lambda *a, **kw: pytest.fail('API must never fit'))
    app = FastAPI(); app.include_router(router(tmp_path), prefix='/api/research')
    row = {'record_id': 'I1', 'observed_at': '2025-01-01T10:00:00Z', 'buyer_id': 'B', 'supplier_id': 'S',
           'amount': '100', 'currency': 'EUR', 'payment_terms_days': 30}
    with TestClient(app) as client:
        assert client.get('/api/research/joint-finance').status_code == 503
        assert client.get('/api/research/joint-finance/cases?cohort=wrong').status_code == 404
        assert client.get('/api/research/joint-finance/cases?limit=101').status_code == 422
        assert client.post('/api/research/joint-finance/score-invoices', json={'events': [row]}).status_code == 503
        assert client.post('/api/research/joint-finance/score-invoices', json={'events': [row], 'threshold': .1}).status_code == 422
        assert client.post('/api/research/joint-finance/score-invoices', json={'events': [{**row, 'failure_type': 'F01'}]}).status_code == 422


def test_registered_joint_plan_binds_code_and_excludes_label_features():
    root = Path(__file__).resolve().parents[1]
    plan = pipeline.read(root / 'docs/benchmarks' / core.VERSION / 'plan.json')
    pipeline.code(root, plan)
    assert len(plan['features']) == 159 and len(set(plan['features'])) == 159
    assert len(plan['relational_feature_definitions']) == 117
    assert all('audit_log' not in f['source_tables'] for f in plan['relational_feature_definitions'])
    assert not any('failure_type' in f or 'case_id' in f or 'source_id' in f for f in plan['features'])


def test_published_joint_results_bind_models_sources_and_all_case_denominators():
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/benchmarks' / core.VERSION
    pub = pipeline.read(folder / 'publication.json')
    assert pub['protocol_commit'].startswith('9dd17f1')
    for name, checksum in pub['files_sha256'].items():
        assert pipeline.sha(folder / name) == checksum
    plan, freeze = pipeline.read(folder / 'plan.json'), pipeline.read(folder / 'freeze.json')
    report, lock = pipeline.read(folder / 'report.json'), pipeline.read(folder / 'prediction_lock.json')
    manifest = pipeline.read(folder / 'manifest.json')
    assert report['plan_sha256'] == freeze['plan_sha256'] == pipeline.sha(folder / 'plan.json')
    assert report['freeze_sha256'] == lock['freeze_sha256'] == pipeline.sha(folder / 'freeze.json')
    assert report['prediction_lock_sha256'] == pipeline.sha(folder / 'prediction_lock.json')
    assert manifest['artifacts']['report.json'] == pipeline.sha(folder / 'report.json')
    assert report['candidate'] == core.CANDIDATE and report['promoted'] is False and lock['target_labels_used'] is False
    assert report['source_test_cases'] == 300000 and report['finrca_test_cases'] == 6750
    assert report['train_rows'] == report['source_train_rows'] + report['finrca_train_rows'] == 366750
    assert len(report['features']) == 159 and report['features'] == plan['features']
    deltas = []
    for c in report['cohorts']:
        for method in core.METHODS:
            result = c['methods'][method]; m = result['metrics']; model = report['models'][method]
            assert model['fit_count'] == 1 and result['model_sha256'] == model['model_sha256']
            assert result['threshold'] == model['threshold']
            assert manifest['artifacts'][model['filename']] == model['model_sha256']
            assert m['tp'] + m['fp'] + m['tn'] + m['fn'] == result['scored_cases']
            assert result['scored_cases'] + result['abstained_cases'] == c['cases']
            assert m['tp'] + m['fn'] + result['positive_abstentions'] == c['positives']
            assert m['precision'] == pytest.approx(m['tp'] / (m['tp'] + m['fp']))
            assert m['recall'] == pytest.approx(m['tp'] / (m['tp'] + m['fn']))
            assert sum(t['cases'] for t in result['by_type']) == c['cases']
        name = f"worlds/{c['kind']}_{c['seed']}/generation.json"
        gen = pipeline.read(folder / name)
        assert gen['role'] == 'test' and gen['freeze_sha256'] == pipeline.sha(folder / 'freeze.json')
        assert gen['quality']['passed'] is True and 'evaluation_labels.csv' in gen['files_sha256']
        assert lock['artifacts'][name] == pipeline.sha(folder / name)
        audit_name = f"worlds/{c['kind']}_{c['seed']}/access_audit.json"
        audit = pipeline.read(folder / audit_name)
        assert audit['target_labels_used'] is False
        if c['kind'] == 'finrca':
            assert audit['source_access']['status'] == 'PASS'
            assert not any('audit_log' in path for path in audit['source_access']['opened_paths'])
        deltas.append(c['methods'][core.CANDIDATE]['metrics']['average_precision'] - c['methods']['joint_hgb']['metrics']['average_precision'])
    assert report['equal_world_ap_delta_vs_hgb'] == pytest.approx(np.mean(deltas))
    assert report['comparison_target_met'] == (np.mean(deltas) >= .01)
    expected = all(c['methods'][core.CANDIDATE]['metrics']['precision'] >= .9 and c['methods'][core.CANDIDATE]['metrics']['recall'] >= .9
                   and c['methods'][core.CANDIDATE]['all_positive_case_detection'] >= .9 and c['methods'][core.CANDIDATE]['abstained_cases'] == 0 for c in report['cohorts'])
    assert report['success'] == expected


ARTIFACTS = Path(__file__).resolve().parents[1] / 'outputs' / core.VERSION / 'manifest.json'


@pytest.mark.skipif(not ARTIFACTS.exists(), reason='Local joint model weights and full source tables not redistributed')
def test_joint_test_denominators_and_native_explanation_use_one_classifier():
    from joint_finance import service
    root = Path(__file__).resolve().parents[1]
    report = pipeline.verify(root)
    assert report['source_test_cases'] == 300000 and report['finrca_test_cases'] == 6750
    assert report['train_rows'] == 366750 and report['finrca_train_rows'] == 6750
    info = report['models'][core.CANDIDATE]
    assert info['fit_count'] == 1 and len(report['features']) == 159
    for cohort in report['cohorts']:
        for method in core.METHODS:
            result = cohort['methods'][method]
            assert result['model_sha256'] == report['models'][method]['model_sha256']
            assert result['threshold'] == report['models'][method]['threshold']
            assert result['scored_cases'] == cohort['cases'] and result['abstained_cases'] == 0
            assert sum(result['metrics'][v] for v in ['tp', 'fp', 'tn', 'fn']) == cohort['cases']
    cohort = 'finrca_' + str(core.FIN_TEST[0])
    for outcome in ['all', 'flagged', 'fp', 'fn', 'new_tp', 'new_fp']:
        result = service.cases(root, cohort, outcome)
        assert result['model_sha256'] == info['model_sha256'] and result['threshold'] == info['threshold']
    selected = service.cases(root, cohort, 'all', label='F02_PO_INVOICE_AMOUNT_MISMATCH')
    assert selected['total'] == 100 and all(r['type'] == 'F02_PO_INVOICE_AMOUNT_MISMATCH' for r in selected['rows'])
    with pytest.raises(LookupError, match='etiketi'):
        service.cases(root, cohort, label='invented_failure')
    chosen = service.cases(root, cohort, 'flagged')['rows'][0]
    reason = service.explanation(root, cohort, chosen['case_id'])
    assert reason['case_id'] == chosen['case_id'] and reason['model_sha256'] == info['model_sha256']
    assert len(reason['features']) == 159 and reason['additivity_error'] < 1e-7
    assert reason['score'] == pytest.approx(chosen['score'], abs=1e-7)
    assert reason['expected_margin'] + sum(f['contribution'] for f in reason['features']) == pytest.approx(reason['raw_margin'], abs=1e-7)
    assert len(reason['observations']) > 0
    assert len(reason['source_records']) > 0
    assert 'failure_type' not in reason['source_records'][0] and 'duplicate_reference' not in reason['source_records'][0]


@pytest.mark.skipif(not ARTIFACTS.exists(), reason='Local joint model weights and full source tables not redistributed')
def test_joint_operational_inference_does_not_refit_or_persist(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from catboost import CatBoostClassifier
    from joint_finance import service
    root = Path(__file__).resolve().parents[1]
    frozen = pipeline.read(root / 'outputs' / core.VERSION / 'freeze.json')
    info = frozen['models'][core.CANDIDATE]
    model_path = root / 'outputs' / core.VERSION / info['filename']
    before = pipeline.sha(model_path)
    monkeypatch.setattr(CatBoostClassifier, 'fit', lambda *a, **kw: pytest.fail('API refitted joint classifier'))
    app = FastAPI(); app.include_router(service.router(root), prefix='/api/research')
    rows = [{'record_id': f'I{i}', 'observed_at': f'2025-01-0{i}T10:00:00Z', 'buyer_id': 'B', 'supplier_id': 'S',
             'currency': 'EUR', 'amount': str(100+i), 'payment_terms_days': 30} for i in range(1, 4)]
    with TestClient(app) as client:
        response = client.post('/api/research/joint-finance/score-invoices', json={'events': rows})
        assert response.status_code == 200
        value = response.json()
        assert value['model_sha256'] == info['model_sha256'] and value['threshold'] == info['threshold']
        assert value['refitted'] is False and value['relations_observed'] is False
        assert len(value['rows']) == 3
    assert before == pipeline.sha(model_path)
