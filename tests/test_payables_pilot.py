import json

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from payables_pilot import analysis, core, pipeline, service


def sample():
    # Highest score is a known OUTSIDE failure: capacity must still spend a slot.
    rows = pd.DataFrame([
        {'cohort': 'a', 'case_id': 'z', 'scope': 'outside', 'family': None, 'y': 1, 'score': .99},
        {'cohort': 'a', 'case_id': 'a', 'scope': 'normal', 'family': None, 'y': 0, 'score': .9},
        {'cohort': 'a', 'case_id': 'b', 'scope': 'target', 'family': 'invoice_repeat', 'y': 1, 'score': .9},
        {'cohort': 'a', 'case_id': 'c', 'scope': 'target', 'family': 'payment_balance', 'y': 1, 'score': .1},
    ])
    for method in core.METHODS:
        rows[method + '_score'] = rows.score
        rows[method + '_alarm'] = rows.score.ge(.5)
    return rows


def test_scope_is_exhaustive_disjoint_and_unknown_labels_fail():
    for source in core.SOURCES:
        targets = [label for family in core.FAMILIES for label in family['labels'][source]]
        assert len(targets) == len(set(targets))
        assert not set(targets) & set(core.OUTSIDE[source])
        for label in targets:
            assert core.classify(source, label, 1)[0] == 'target'
        for label in core.OUTSIDE[source]:
            assert core.classify(source, label, 1) == ('outside', None)
    assert core.classify('finrca', 'NO_FAILURE', 0) == ('normal', None)
    for args in [('finrca', 'NEW_SCENARIO', 1), ('finrca', 'F01_DUPLICATE_INVOICE', 0), ('synb2b', '', 1)]:
        with pytest.raises(ValueError):
            core.classify(*args)


def test_outside_failures_are_not_negative_cases_or_false_positives():
    m = analysis.counts(sample(), 'joint_catboost')
    assert (m['tp'], m['fp'], m['fn'], m['tn']) == (1, 1, 1, 0)
    assert m['cases'] == 3 and m['all_cases'] == 4
    assert m['outside_cases'] == m['outside_alarms'] == 1
    assert m['precision'] == m['recall'] == .5


def test_capacity_ranks_entire_source_without_using_scope_labels():
    rows = sample()
    result = analysis.capacity(rows, 'joint_catboost', .5)
    assert result['reviewed'] == 2 and result['outside_reviewed'] == 1
    assert result['normal_reviewed'] == 1 and result['target_found'] == 0
    # The tie is resolved by stable identity, not target membership.
    changed = rows.copy()
    changed.loc[changed.case_id.eq('a'), ['scope', 'y']] = ['target', 1]
    changed.loc[changed.case_id.eq('b'), ['scope', 'y']] = ['normal', 0]
    other = analysis.capacity(changed, 'joint_catboost', .5)
    assert other['reviewed'] == result['reviewed'] and other['target_found'] == 1


def test_no_positives_means_recall_unknown_not_zero_or_perfect():
    rows = sample().loc[lambda x: x.scope.eq('normal')]
    assert analysis.counts(rows, 'joint_catboost')['recall'] is None
    assert analysis.capacity(rows, 'joint_catboost', .05)['target_detection'] is None
    with pytest.raises(ValueError):
        analysis.validate_scores(pd.concat([rows, rows]))


def test_case_family_is_evaluation_only_and_normals_are_not_assigned_to_it(monkeypatch):
    rows = sample().assign(source='finrca', cohort=core.COHORTS['finrca'][0],
                           primary_entity_id='example', primary_entity_type='invoice', type='evaluation')
    monkeypatch.setattr(service, 'frame', lambda _: ({'analysis_id': 'test'}, rows))
    result = service.cases('.', family='invoice_repeat', outcome='all')
    assert {r['case_id'] for r in result['rows']} == {'a', 'b'}
    assert next(r for r in result['rows'] if r['case_id'] == 'a')['family'] is None
    assert result['filter_origin'].startswith('publisher_evaluation')
    assert service.cases('.', outcome='outside')['total'] == 1


def test_api_is_read_only_and_fails_closed_without_publication(tmp_path):
    app = FastAPI()
    app.include_router(service.router(tmp_path))
    client = TestClient(app)
    assert client.get('/api/payables-pilot/catalog').json()['model_predicts_family'] is False
    assert client.get('/api/payables-pilot/report').status_code == 503
    assert client.get('/api/payables-pilot/cases?source=finrca&cohort=unregistered').status_code == 404
    assert client.get('/api/payables-pilot/cases?limit=0').status_code == 422
    assert client.get('/api/payables-pilot/cases?family=arbitrary').status_code == 422
    assert client.post('/api/payables-pilot/report').status_code == 405
    folder = tmp_path / 'docs/benchmarks' / core.VERSION
    folder.mkdir(parents=True)
    (folder / 'publication.json').write_text('{}')
    assert client.get('/api/payables-pilot/report').status_code == 503


def test_publication_tampering_and_contract_mismatch_are_rejected(tmp_path):
    from finrca_benchmark.core import sha
    destination = tmp_path / 'docs/benchmarks' / core.VERSION
    destination.mkdir(parents=True)
    report = {'version': core.VERSION, 'contract_sha256': core.catalog()['contract_sha256']}
    report['analysis_id'] = core.digest(report)
    path = destination / 'report.json'
    path.write_text(json.dumps(report))
    for name in pipeline.CODE:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('test bytes')
    publication = {'version': core.VERSION, 'contract_sha256': report['contract_sha256'],
        'analysis_id': report['analysis_id'], 'report_sha256': sha(path),
        'code_sha256': {name: sha(tmp_path / name) for name in pipeline.CODE}}
    (destination / 'publication.json').write_text(json.dumps(publication))
    assert pipeline.verify(tmp_path)['analysis_id'] == report['analysis_id']
    path.write_text(json.dumps({**report, 'version': 'wrong'}))
    with pytest.raises(ValueError, match='integrity'):
        pipeline.verify(tmp_path)


def test_catalog_does_not_turn_generic_tax_or_anomaly_into_legal_validation():
    catalog = core.catalog()
    assert catalog['legal_validation'] is False
    assert all(item['status'] == 'not_evaluated' for item in catalog['legislation'])
    assert {'TTK', 'KGK', 'TMS/TFRS', 'KVKK'} == set(catalog['later'])


def test_reviewer_only_deployment_does_not_expose_pilot_labels(tmp_path):
    from ledger_api.review_mode import ReviewOnlyGuard
    app = FastAPI()
    app.include_router(service.router(tmp_path))
    client = TestClient(ReviewOnlyGuard(app, enabled=True))
    assert client.get('/api/payables-pilot/catalog').status_code == 403
    assert client.get('/api/payables-pilot/cases').status_code == 403
