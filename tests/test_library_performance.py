from copy import deepcopy
from threading import Lock
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from procurement_desktop.dataset_library import api, analysis, performance, registry


def evaluation(tp=2, fp=1, tn=6, fn=1):
    return {'tp': tp, 'fp': fp, 'tn': tn, 'fn': fn,
            'labeled_scored_cases': tp + fp + tn + fn, 'average_precision': None}


def test_high_accuracy_can_hide_all_missed_positives():
    r = performance.rates(evaluation(0, 0, 990, 10))
    assert r['accuracy'] == r['no_alarm_accuracy'] == .99
    assert r['balanced_accuracy'] == .5 and r['recall'] == r['f1'] == 0
    assert r['precision'] is None and r['false_negative_rate'] == 1
    assert r['target_precision_recall_80_met'] is False


def test_rates_match_confusion_counts_and_undefined_denominators():
    r = performance.rates(evaluation())
    assert r['accuracy'] == .8 and r['precision'] == r['recall'] == pytest.approx(2 / 3)
    assert r['balanced_accuracy'] == pytest.approx((2 / 3 + 6 / 7) / 2)
    empty = performance.rates(evaluation(0, 0, 0, 0))
    assert all(empty[k] is None for k in ('accuracy', 'balanced_accuracy', 'precision', 'recall', 'f1'))
    one_class = performance.rates(evaluation(8, 0, 0, 2))
    assert one_class['accuracy'] == .8 and one_class['specificity'] is one_class['balanced_accuracy'] is None
    assert performance.rates(evaluation(8, 2, 8, 2))['target_precision_recall_80_met'] is False
    assert performance.rates(evaluation(16, 4, 16, 4))['target_precision_recall_80_met'] is True


@pytest.mark.parametrize('change', [{'tp': True}, {'fn': -1}, {'tn': 1.5}, {'labeled_scored_cases': 999}, {'average_precision': 'nan'}])
def test_inconsistent_counts_or_ranking_scores_never_become_percentages(change):
    with pytest.raises(ValueError): performance.rates({**evaluation(), **change})


def report():
    rows = []
    labels = {}
    for i, (truth, predicted, scored) in enumerate([(True, True, True), (True, False, True),
            (False, True, True), (False, False, True), (None, True, True), (True, True, False)]):
        rows.append({'case_id': str(i), 'model_scored': scored,
                     'findings': [{'origin': 'machine_learning'}] if predicted else [{'origin': 'rule'}]})
        labels[str(i)] = truth
    return {'dataset_id': 'test', 'analysis_sha256': 'a' * 64, 'input_sha256': 'b' * 64,
            'rows': rows, 'evaluation': evaluation(1, 1, 1, 1), 'model': {'state': 'trained', 'method': 'ExtraTrees'},
            'coverage': {}, 'counts': {'cases': 6}}, labels


def test_inspection_uses_only_labeled_scored_ML_decisions_and_does_not_mutate():
    r, labels = report(); before = deepcopy((r, labels))
    for outcome, expected in [('tp', '0'), ('fn', '1'), ('fp', '2'), ('tn', '3')]:
        response = performance.outcome_cases(r, labels, outcome)
        assert response['total'] == 1 and response['rows'][0]['case_id'] == expected
        assert response['labels_used_to_change_predictions'] is False
    assert performance.outcome_cases(r, labels, 'fn', offset=1)['rows'] == []
    assert (r, labels) == before
    labels['0'] = False
    with pytest.raises(ValueError, match='differ'): performance.outcome_cases(r, labels, 'tp')


def test_partial_runs_have_no_metrics_and_unmeasured_sources_have_reasons():
    r, _ = report()
    source = {'id': 'test', 'available': True, 'labels_available': True}
    catalog = {'datasets': [source, {'id': 'absent', 'available': False}, {'id': 'full', 'available': True, 'route': '/full'}]}
    job = {'status': 'running', 'run_id': str(uuid4()), 'datasets': [r]}
    result = performance.snapshot(catalog, job)
    assert all(d['metrics'] is None for d in result['datasets'])
    result = performance.snapshot(catalog, {**job, 'status': 'completed'})
    assert result['datasets'][0]['metrics']['accuracy'] == .5
    assert [d['measurement_state'] for d in result['datasets'][1:]] == ['unavailable', 'separate_scan']
    assert result['semantic_accuracy'] is result['legal_accuracy'] is None


def test_live_read_only_endpoints_preserve_reports_and_reject_stale_engine(monkeypatch):
    r, labels = report(); original = deepcopy(r); identity = str(uuid4())
    label_map = labels
    runs = api.Runs(); runs.reports = {'test': r}
    runs.job = {'run_id': identity, 'status': 'completed', 'dataset_ids': ['test'], 'datasets': [r], 'engine_sha256': analysis.identity()}
    source = {'id': 'test', 'available': True, 'labels_available': True}
    monkeypatch.setattr(api, 'Runs', lambda storage: runs)
    monkeypatch.setattr(registry, 'catalog', lambda: {'datasets': [source]})
    monkeypatch.setattr(registry, 'spec', lambda dataset: source if dataset == 'test' else None)
    monkeypatch.setattr(registry, 'load', lambda entry, labels=False: label_map if labels else {})
    def never_call(*args): raise AssertionError('Read-only performance must not invoke a model')
    app = FastAPI(); api.register(app, Lock(), never_call)
    with TestClient(app) as client:
        assert client.get('/api/operator/dataset-library/performance').json()['datasets'][0]['metrics']['accuracy'] == '0.5'
        p = f'/api/operator/dataset-library/performance/cases?run_id={identity}&dataset=test&outcome=fn'
        assert client.get(p).json()['rows'][0]['case_id'] == '1'
        assert client.get(p.replace('outcome=fn', 'outcome=no')).status_code == 422
        assert r == original
        monkeypatch.setattr(analysis, 'identity', lambda: 'changed')
        assert client.get('/api/operator/dataset-library/performance').status_code == 409
        assert client.get(p).status_code == 409


def test_llm_execution_counts_never_become_semantic_accuracy():
    r, _ = report(); before = deepcopy(r)
    source = {'id': 'test', 'available': True, 'labels_available': True}
    job = {'status': 'completed', 'run_id': 'one', 'datasets': [r]}
    receipts = {'test': [{'case_id': '0', 'attempt_count': 1, 'state': 'accepted', 'request': {'model': 'local'}},
                         {'case_id': '0', 'attempt_count': 1, 'state': 'failed', 'request': {'model': 'local'}}]}
    view = performance.snapshot({'datasets': [source]}, job, receipts)['datasets'][0]
    assert view['llm'] == {'calls': 2, 'accepted': 1, 'cases': 1, 'models': ['local'], 'semantic_accuracy': None, 'legal_accuracy': None}
    assert view['coverage']['llm']['state'] == 'executed_for_selected_case'
    assert r == before


def test_baseline_needs_same_partition_and_support_and_cannot_hide_valid_result():
    r, _ = report(); source = {'id': 'test', 'available': True, 'labels_available': True}
    r['model']['baseline'] = {'evaluation': evaluation(1, 1, 1, 1)}
    def view(): return performance.snapshot({'datasets': [source]}, {'status': 'completed', 'run_id': 'one', 'datasets': [r]})['datasets'][0]
    assert view()['baseline'] is None
    r['model']['split_ids_sha256'] = r['model']['baseline']['split_ids_sha256'] = 'same'
    assert view()['baseline']['accuracy'] == .5
    r['model']['baseline']['evaluation']['tp'] = -1
    assert view()['metrics']['accuracy'] == .5 and view()['baseline'] is None
