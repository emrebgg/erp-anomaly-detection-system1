from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from catboost import CatBoostClassifier

from finrca_benchmark import core, pipeline, service
from finrca_benchmark.source import routing_audit, routes
from research_sources.finrca_download import file_path, selected, git_blob


def test_metrics_separate_binary_detection_and_error_type():
    classes = ['F01', 'F02', core.NORMAL]
    result = core.metrics(['F01', 'F02', core.NORMAL, core.NORMAL], ['F02', core.NORMAL, 'F01', core.NORMAL], classes)
    assert [result[k] for k in ['tp', 'fp', 'fn', 'tn']] == [1, 1, 1, 1]
    assert result['binary_precision'] == result['binary_recall'] == .5
    assert result['exact_accuracy'] == .25
    with pytest.raises(ValueError, match='aligned'):
        core.metrics(['F01'], [], classes)
    with pytest.raises(ValueError, match='Unknown'):
        core.metrics(['unknown'], ['F01'], classes)


def test_labels_align_by_id_and_reject_duplicates():
    frame = pd.DataFrame({'case_id': ['b', 'a'], 'failure_type': ['F01', core.NORMAL]})
    assert core.align_labels(frame, ['a', 'b']).tolist() == [core.NORMAL, 'F01']
    with pytest.raises(ValueError):
        core.align_labels(frame, ['a', 'missing'])
    with pytest.raises(ValueError):
        core.align_labels(pd.concat([frame, frame]), ['a', 'b'])


def test_heldout_labels_require_completed_prediction_lock(tmp_path):
    out = tmp_path / 'outputs' / core.VERSION
    out.mkdir(parents=True)
    for split in ['test', 'challenge_test']:
        with pytest.raises(FileNotFoundError, match='prediction_lock'):
            pipeline.labels(tmp_path, out, split, [])
    with pytest.raises(ValueError, match='Unknown split'):
        pipeline.labels(tmp_path, out, '../train', [])


def test_source_paths_and_hidden_artifacts(tmp_path):
    for name in ['../escape', '/absolute', 'C:/escape', 'src/../../escape', 'src\\escape']:
        with pytest.raises(ValueError):
            file_path(tmp_path, name)
    for name in ['results/scores.json', 'data/raw_clean/invoices.csv', 'data/benchmark/causal_edges.csv', 'data/benchmark/internal/mutation_log.jsonl', 'data/benchmark/benchmark_questions.jsonl']:
        assert not selected(name)
    assert selected('data/benchmark/full/invoices.csv')
    assert git_blob(b'') == 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'


def test_purged_view_excludes_train_validation_and_unresolved_vendors():
    class Snapshot:
        def row(self, table, identity):
            return {'vendor_id': identity.split(':')[0]}
    def route(identity, kind='invoice'):
        return {'case_id': identity, 'primary_entity_type': kind, 'primary_entity_id': identity}
    audited = routing_audit(Snapshot(), {'train': [route('a:1')], 'validation': [route('b:1')],
        'test': [route('a:2'), route('b:2'), route('c:1'), route('bank', 'bank_transaction')], 'challenge_test': [route('d:1')]})
    assert audited['direct_vendor_purged_case_ids']['test'] == ['c:1']
    assert audited['direct_vendor_overlap']['test:train'] == 1
    assert audited['unresolved_vendor_routes']['test'] == 1


def test_routes_reject_answers_and_cross_split_case_reuse(tmp_path):
    def with_answer(path):
        return [{'case_id': path.name, 'primary_entity_type': 'invoice', 'primary_entity_id': 'INV1', 'expected_answer': True}]
    with pytest.raises(ValueError, match='Unwhitelisted'):
        routes(tmp_path, with_answer)
    def overlapping(path):
        return [{'case_id': 'same', 'primary_entity_type': 'invoice', 'primary_entity_id': 'INV1'}]
    with pytest.raises(ValueError, match='overlap'):
        routes(tmp_path, overlapping)


def test_native_multiclass_shap_for_alarm_and_normal():
    rng = np.random.default_rng(42)
    x = pd.DataFrame({'amount': rng.normal(size=180), 'kind': np.tile(['a', 'b', 'c'], 60)})
    y = np.where(x.amount < -.3, 'F01', np.where(x.amount > .3, 'F02', core.NORMAL))
    model = CatBoostClassifier(iterations=20, depth=3, loss_function='MultiClass', cat_features=['kind'],
        thread_count=1, verbose=False, allow_writing_files=False).fit(x, y)
    predictions = []
    for position in [int(np.argmin(abs(x.amount))), int(np.argmax(x.amount))]:
        result = service.native_attribution(model, x.iloc[[position]])
        predictions.append(result['predicted'])
        assert result['additivity_error'] < 1e-7
        assert abs(sum(result['contributions']) + result['expected_margin_gap'] - result['raw_margin_gap']) < 1e-7
        assert result['predicted'] != result['reference']
        assert len(result['contributions']) == 2
    assert core.NORMAL in predictions and any(p != core.NORMAL for p in predictions)
    with pytest.raises(ValueError, match='Exactly one'):
        service.native_attribution(model, x.iloc[:2])
    with pytest.raises(ValueError, match='registered'):
        service.native_attribution(model, x.iloc[:1].assign(failure_type='F01'))


def test_registration_bound_to_code_when_published():
    root = Path(__file__).resolve().parents[1]
    path = root / 'docs/benchmarks' / core.VERSION / 'plan.json'
    if not path.exists():
        pytest.skip('FinRCA aggregate registration not published yet')
    plan = core.read(path)
    pipeline.verify_code(root, plan)
    assert len(plan['features']) == 147 and plan['seeds'] == [11, 22, 33]
    assert sum(plan['routing_audit']['counts'].values()) == 2250
    assert any(plan['routing_audit']['direct_vendor_overlap'].values())
    labels_path = root / 'web/src/lib/finrca-feature-labels.ts'
    source = labels_path.read_text(encoding='utf8')
    import re
    labeled = re.findall(r"\b([a-z][a-z0-9_]+):\s*'", source)
    assert len(labeled) == len(set(labeled)) == 147
    assert set(labeled) == {f['name'] for f in plan['features']}
    publication = path.parent / 'publication.json'
    if publication.exists():
        record = core.read(publication)
        assert record['protocol_git_commit'] == '99472cd'
        assert record['raw_data_or_model_weights_redistributed'] is False
        for name, checksum in record['files_sha256'].items():
            assert core.sha(path.parent / name) == checksum, name


def test_api_validates_inputs_and_missing_bundles(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from general_benchmark.service import router
    app = FastAPI()
    app.include_router(router(tmp_path))
    with TestClient(app) as client:
        assert client.get('/api/research/finrca').status_code == 503
        assert client.get('/api/research/finrca/cases?split=train').status_code == 422
        assert client.get('/api/research/finrca/cases?limit=101').status_code == 422
        assert client.get('/api/research/finrca/cases?outcome=unknown').status_code == 422
        assert client.get('/api/research/finrca/explanation/train/a').status_code == 422
        assert client.get('/api/research/dataset-readiness').status_code == 503


def test_historical_dataset_readiness_does_not_invent_real_data_metrics():
    from research_sources.readiness import report
    root = Path(__file__).resolve().parents[1]
    path = root / 'docs/research/2026-10-20/manifest.json'
    if not path.exists():
        pytest.skip('Research metadata not published yet')
    result = report(root)
    real = result['european_cartels']
    assert real['raw_rows_before_publisher_filters'] == 3861477
    assert real['labeled_rows_before_publisher_filters'] == 18807
    assert real['model_trained'] is real['unlabeled_are_negatives'] is False
    assert not any(key in real for key in ['precision', 'recall', 'f1'])


def test_tampered_dataset_summary_is_not_served(tmp_path):
    import shutil
    from research_sources.readiness import report
    root = Path(__file__).resolve().parents[1]
    folder = root / 'docs/research/2026-10-20'
    copied = tmp_path / 'docs/research/2026-10-20'
    shutil.copytree(folder, copied)
    (copied / 'availability.json').write_text('{}', encoding='utf8')
    with pytest.raises(ValueError, match='özeti'):
        report(tmp_path)


@pytest.mark.skipif(not (Path(__file__).resolve().parents[1] / 'outputs' / core.VERSION / 'manifest.json').exists(), reason='Local FinRCA data/model artifacts not redistributed')
def test_frozen_cases_and_native_explanation_reproduce_counts():
    root = Path(__file__).resolve().parents[1]
    report = pipeline.verify(root)
    for split in ['test', 'challenge_test']:
        run = next(r for r in report['runs'] if r['split'] == split and r['method'] == 'catboost' and r['seed'] == 11)
        for key in ['fp', 'fn']:
            cases = service.cases(root, split, key)
            assert cases['total'] == run['metrics'][key]
        first = service.cases(root, split, 'flagged')['rows'][0]
        result = service.explanation(root, split, first['case_id'])
        assert len(result['features']) == 147 and result['additivity_error'] < 1e-7
        assert result['predicted'] == first['predicted']
        for outcome in ['fp', 'fn']:
            queue = service.cases(root, split, outcome)
            if queue['total']:
                result = service.explanation(root, split, queue['rows'][0]['case_id'])
                assert (result['predicted'] == core.NORMAL) is (outcome == 'fn')
                assert len(result['features']) == 147 and result['additivity_error'] < 1e-7
    with pytest.raises(LookupError):
        service.explanation(root, 'test', 'missing')


@pytest.mark.skipif(not (Path(__file__).resolve().parents[1] / 'outputs' / core.VERSION / 'manifest.json').exists(), reason='Local FinRCA data/model artifacts not redistributed')
def test_real_bundle_api_cases_and_explanation():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from general_benchmark.service import router
    root = Path(__file__).resolve().parents[1]
    app = FastAPI()
    app.include_router(router(root))
    with TestClient(app) as client:
        assert client.get('/api/research/finrca').status_code == 200
        ready = client.get('/api/research/dataset-readiness')
        assert ready.status_code == 200 and ready.json()['european_cartels']['model_trained'] is False
        queue = client.get('/api/research/finrca/cases?split=challenge_test').json()
        identity = queue['rows'][0]['case_id']
        result = client.get('/api/research/finrca/explanation/challenge_test/' + identity)
        assert result.status_code == 200 and len(result.json()['features']) == 147
        assert client.get('/api/research/finrca/explanation/test/missing').status_code == 404
