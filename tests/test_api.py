import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ledger_api.main import create_app
from ledger_benchmark.artifacts import active_output

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = {'label', 'marking', 'promptly', 'weekend', 'nwh', 'top_n', 'high_cash', 'marking_name'}


def _keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from _keys(item)


@pytest.fixture(scope='module')
def client(tmp_path_factory):
    output = active_output(ROOT)
    if not all((output / name).exists() for name in ('benchmark.json', 'models.joblib', 'predictions.parquet')):
        pytest.skip('Released ledger artifacts are not available')
    return TestClient(create_app(ROOT, tmp_path_factory.mktemp('reviews') / 'reviews.sqlite'))


def test_missing_artifacts_answer_503_instead_of_failing(tmp_path):
    response = TestClient(create_app(tmp_path)).get('/api/meta')
    assert response.status_code == 503
    assert 'run_demo.ps1' in response.json()['detail']


def test_tiers_are_the_frozen_operating_thresholds_and_counts_match_the_benchmark(client):
    output = active_output(ROOT)
    report = json.loads((output / 'benchmark.json').read_text(encoding='utf-8'))
    meta = client.get('/api/meta').json()
    for tier in meta['tiers']:
        assert tier['threshold'] == report['operating_modes'][tier['mode']]['threshold']
    summary = client.get('/api/datasets/evaluation/summary').json()
    flagged = {mode: report['operating_modes'][mode]['test']['flagged'] for mode in ('precision', 'balanced', 'coverage')}
    assert summary['tiers']['high'] == flagged['precision']
    assert summary['alarms'] == flagged['balanced'] == summary['tiers']['high'] + summary['tiers']['medium']
    assert sum(summary['tiers'].values()) == flagged['coverage']
    assert sum(item['alarms'] for item in summary['by_channel']) == summary['alarms']
    assert sum(item['entries'] for item in summary['by_month']) == summary['total']


def test_operational_views_never_expose_publisher_labels(client):
    payloads = [client.get('/api/meta').json(), client.get('/api/datasets/evaluation/summary').json(),
                client.get('/api/datasets/evaluation/entries', params={'tier': 'all', 'page_size': 50}).json()]
    first = payloads[-1]['items'][0]['entry_id']
    payloads.append(client.get(f'/api/datasets/evaluation/entries/{first}').json())
    payloads.append(client.get(f'/api/datasets/evaluation/entries/{first}/evidence').json())
    for payload in payloads:
        assert not FORBIDDEN & set(_keys(payload))


def test_queue_filters_sorts_and_pages(client):
    listing = client.get('/api/datasets/evaluation/entries', params={'tier': 'high', 'page_size': 10}).json()
    assert len(listing['items']) == 10 and all(item['tier'] == 'high' for item in listing['items'])
    scores = [item['score'] for item in listing['items']]
    assert scores == sorted(scores, reverse=True)
    second = client.get('/api/datasets/evaluation/entries', params={'tier': 'high', 'page_size': 10, 'page': 2}).json()
    assert not {item['entry_id'] for item in listing['items']} & {item['entry_id'] for item in second['items']}
    user = listing['items'][0]['user']
    found = client.get('/api/datasets/evaluation/entries', params={'tier': 'all', 'q': user.lower(), 'page_size': 5}).json()
    assert found['total'] > 0 and all(item['user'] == user for item in found['items'])
    assert client.get('/api/datasets/nope/entries').status_code == 404


def test_entry_detail_explains_model_and_control_alarms(client):
    summary = client.get('/api/datasets/evaluation/summary').json()
    for channel in summary['by_channel']:
        listing = client.get('/api/datasets/evaluation/entries', params={'tier': 'alarm', 'page_size': 200}).json()
        entry_id = next(item['entry_id'] for item in listing['items'] if item['detector'] == channel['detector'])
        detail = client.get(f'/api/datasets/evaluation/entries/{entry_id}').json()
        assert detail['lines'] and detail['indicators'] and detail['explanation']['items']
        debit = sum(line['amount'] for line in detail['lines'] if line['cd_flag'] == 'D')
        assert detail['gross'] == pytest.approx(debit)
        expected = 'model' if channel['name'] == 'Öğrenilen model' else 'control'
        assert detail['explanation']['kind'] == expected
        if expected == 'model':
            assert all('contribution' in item for item in detail['explanation']['items'])
        for linked in detail['linked']:
            assert linked['relation'] in ('target', 'source')
    assert client.get('/api/datasets/evaluation/entries/missing-entry').status_code == 404


def test_evidence_packet_states_what_has_not_been_done(client):
    entry_id = client.get('/api/datasets/evaluation/summary').json()['top'][0]['entry_id']
    packet = client.get(f'/api/datasets/evaluation/entries/{entry_id}/evidence').json()
    assert packet['system2_status'] == 'not_implemented'
    assert packet['legal_violation_confirmed'] is False and packet['fraud_confirmed'] is False
    assert packet['decision'] == 'review_required' and packet['lines']


def test_review_round_trip_and_queue_filter(client):
    entry_id = client.get('/api/datasets/evaluation/summary').json()['top'][1]['entry_id']
    url = f'/api/datasets/evaluation/entries/{entry_id}/review'
    assert client.put(url, json={'verdict': 'guilty'}).status_code == 422
    saved = client.put(url, json={'verdict': 'uncertain', 'note': 'belge istendi', 'reviewer': 'test'}).json()
    assert saved['verdict'] == 'uncertain'
    detail = client.get(f'/api/datasets/evaluation/entries/{entry_id}').json()
    assert detail['review'] == 'uncertain' and detail['review_detail']['note'] == 'belge istendi'
    done = client.get('/api/datasets/evaluation/entries', params={'review': 'done'}).json()
    assert [item['entry_id'] for item in done['items']] == [entry_id]
    assert client.get('/api/datasets/evaluation/summary').json()['reviewed_alarms'] == 1
    assert client.delete(url).status_code == 204
    assert client.get('/api/datasets/evaluation/entries', params={'review': 'done'}).json()['total'] == 0


def test_upload_scores_the_example_without_labels_and_rejects_bad_files(client):
    example = client.get('/api/files/example.csv')
    assert example.status_code == 200
    response = client.post('/api/uploads', files={'file': ('ornek.csv', example.content, 'text/csv')})
    assert response.status_code == 200, response.text
    uploaded = response.json()
    assert uploaded['key'].startswith('u-') and uploaded['entries'] > 0
    assert any(item['key'] == uploaded['key'] for item in client.get('/api/meta').json()['datasets'])
    listing = client.get(f"/api/datasets/{uploaded['key']}/entries", params={'tier': 'all'}).json()
    assert listing['total'] == uploaded['entries']
    detail = client.get(f"/api/datasets/{uploaded['key']}/entries/{listing['items'][0]['entry_id']}").json()
    assert detail['lines'] and not FORBIDDEN & set(_keys(detail))
    bad = client.post('/api/uploads', files={'file': ('bad.csv', b'posting_id;amount\n1;2\n', 'text/csv')})
    assert bad.status_code == 400 and 'Eksik alanlar' in bad.json()['detail']


def test_evaluation_report_matches_the_benchmark_and_lists_errors(client):
    report = json.loads((active_output(ROOT) / 'benchmark.json').read_text(encoding='utf-8'))
    evaluation = client.get('/api/evaluation').json()
    balanced = report['operating_modes']['balanced']['test']
    assert len(evaluation['missed']) == balanced['false_negative']
    assert len(evaluation['false_alarms']) == balanced['false_positive']
    diagnostic = evaluation['structure_diagnostic']
    assert diagnostic['is_proven_recall_bound'] is False
    assert 'best_possible_true_positive' not in diagnostic and 'ceiling' not in evaluation
    assert sum(1 for item in evaluation['missed'] if item['same_user_unilateral']) <= diagnostic['same_user_unilateral_count']
    assert evaluation['history'][-1]['released'] and evaluation['history'][-1]['true_positive'] == balanced['true_positive']
    high = client.get('/api/evaluation', params={'tier': 'high'}).json()
    assert len(high['missed']) == report['operating_modes']['precision']['test']['false_negative']
    assert client.get('/api/evaluation', params={'tier': 'none'}).status_code == 400


def _probe(client, target):
    history = client.app.state.workspace.ensure().history
    counts = history.posting_id.value_counts()
    source_id = counts.index[counts.eq(2)][0]
    from ledger_benchmark.explain import FIELDS
    lines = history.loc[history.posting_id.eq(source_id), [*FIELDS, 'text']].copy()
    lines['posting_id'], lines['ref_id'] = 'integrity_probe', target
    lines['document_date'], lines['posting_date'] = '2024-05-30', '2024-05-30'
    lines['entered_date'] = '2024-06-01 10:00:00'
    return lines.to_csv(index=False, sep=';').encode('utf-8')


def _upload(client, content, **fields):
    response = client.post('/api/uploads', files={'file': ('probe.csv', content, 'text/csv')}, data=fields)
    assert response.status_code == 200, response.text
    return response.json()


def test_api_evidence_never_displays_future_or_unscored_history(client):
    workspace = client.app.state.workspace.ensure()
    history = workspace.history
    target = history.loc[pd_to_datetime(history.entered_date).gt('2024-07-01'), 'posting_id'].iloc[0]
    upload = _upload(client, _probe(client, target), as_of='2024-06-30 23:59:59',
                     company_id='ledger2026', history_scope='published')
    packet = client.get(f"/api/datasets/{upload['key']}/entries/integrity_probe/evidence").json()
    linked = next(item for item in packet['linked'] if item['entry_id'] == target)
    assert linked['available'] is False and linked['lines'] == [] and linked['entered'] is None
    assert packet['provenance']['history_scope'] == 'published'


def pd_to_datetime(values):
    import pandas as pd
    return pd.to_datetime(values)


def test_external_reference_ids_cannot_match_training_company(client):
    workspace = client.app.state.workspace.ensure()
    target = next(iter(workspace.bundle['context_reference'].train_documents))
    content = _probe(client, target)
    isolated = _upload(client, content, as_of='2024-06-30 23:59:59', company_id='a')
    published = _upload(client, content, as_of='2024-06-30 23:59:59', company_id='ledger2026', history_scope='published')
    def detail(upload):
        return client.get(f"/api/datasets/{upload['key']}/entries/integrity_probe").json()
    assert detail(isolated)['linked'][0]['available'] is False
    assert detail(published)['linked'][0]['available'] is True
    # Profile/history limits must travel with individual evidence, not only the dashboard.
    assert isolated['warnings']
    assert detail(isolated)['warnings'] == isolated['warnings']
    packet = client.get(f"/api/datasets/{isolated['key']}/entries/integrity_probe/evidence").json()
    assert packet['warnings'] == isolated['warnings']
    rejected = client.post('/api/uploads', files={'file': ('probe.csv', content)},
                           data={'company_id': 'another_company', 'history_scope': 'published'})
    assert rejected.status_code == 400


def test_analysis_identity_separates_cutoff_and_company_and_preserves_reviews(client):
    content = _probe(client, 'unknown-target')
    early = _upload(client, content, as_of='2024-06-30 23:59:59', company_id='identity-company')
    url = f"/api/datasets/{early['key']}/entries/integrity_probe"
    assert client.put(url + '/review', json={'verdict': 'uncertain', 'reviewer': 'expert'}).status_code == 200
    late = _upload(client, content, as_of='2024-12-31 23:59:59', company_id='identity-company')
    another = _upload(client, content, as_of='2024-06-30 23:59:59', company_id='another-company')
    assert len({early['key'], late['key'], another['key']}) == 3
    assert client.get(url).json()['audit_as_of'] == '2024-06-30 23:59:59'
    assert client.get(url).json()['review'] == 'uncertain'
    assert client.get(f"/api/datasets/{late['key']}/entries/integrity_probe").json()['review'] is None
    repeated = _upload(client, content, as_of='2024-06-30 23:59:59', company_id='identity-company')
    assert repeated['key'] == early['key']


def test_cold_analysis_restore_preserves_scores_and_provenance(client):
    content = _probe(client, 'missing')
    uploaded = _upload(client, content, as_of='2024-06-30 23:59:59', company_id='restore-company')
    url = f"/api/datasets/{uploaded['key']}/entries/integrity_probe/evidence"
    before = client.get(url).json()
    workspace = client.app.state.workspace
    from ledger_api.store import Workspace
    restored = Workspace(ROOT, workspace.reviews_path).ensure()
    after = restored.evidence(uploaded['key'], 'integrity_probe')
    assert after == before


def test_review_changes_and_delete_leave_an_audit_history(client):
    entry_id = client.get('/api/datasets/evaluation/summary').json()['top'][2]['entry_id']
    url = f'/api/datasets/evaluation/entries/{entry_id}'
    for verdict in ('uncertain', 'normal'):
        assert client.put(url + '/review', json={'verdict': verdict, 'note': verdict, 'reviewer': 'expert'}).status_code == 200
    assert client.delete(url + '/review', params={'reviewer': 'expert'}).status_code == 204
    events = client.get(url + '/review-history').json()['items']
    assert [item['action'] for item in events] == ['create', 'update', 'delete']
    assert events[1]['previous']['verdict'] == 'uncertain'
    assert events[2]['previous']['verdict'] == 'normal'
    assert client.get(url).json()['review'] is None


def test_export_uses_the_same_search_review_and_sort_as_queue(client):
    import io
    import pandas as pd
    params = {'tier': 'all', 'q': 'no-such-record-123', 'review': 'open', 'sort': 'gross'}
    listing = client.get('/api/datasets/evaluation/entries', params=params).json()
    exported = client.get('/api/datasets/evaluation/export.csv', params=params)
    assert len(pd.read_csv(io.BytesIO(exported.content), sep=';')) == listing['total'] == 0


def test_background_upload_finishes_with_immutable_analysis(client):
    import time
    content = _probe(client, 'missing')
    response = client.post('/api/upload-jobs', files={'file': ('job.csv', content)},
                           data={'as_of': '2024-06-30 23:59:59', 'company_id': 'job-company'})
    assert response.status_code == 202
    job = response.json()
    deadline = time.monotonic() + 40
    while job['status'] in ('queued', 'running') and time.monotonic() < deadline:
        assert client.get('/api/health').status_code == 200
        time.sleep(.05)
        job = client.get('/api/upload-jobs/' + job['id']).json()
    assert job['status'] == 'completed', job
    assert job['progress'] == 100 and job['result']['entries'] == 1
    assert client.get('/api/datasets/' + job['result']['key'] + '/summary').status_code == 200


def test_oversized_multipart_rejected_before_parse(client):
    from ledger_api.store import MAX_UPLOAD_BYTES
    response = client.post('/api/uploads', content=b'x', headers={'content-length': str(2 * MAX_UPLOAD_BYTES + 2 * 1024 * 1024)})
    assert response.status_code == 413
