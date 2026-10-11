"""Offline regressions for audit isolation, durable records and bounded jobs."""
import hashlib
import asyncio
import json
import threading
import time
from dataclasses import replace
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ledger_api.analysis_storage import AnalysisStorage
from ledger_api.history import scoped_bundle, visible_evidence
from ledger_api.inputs import read_lines
from ledger_api.main import UploadByteLimit, create_app
from ledger_api.store import Dataset, Workspace, summarize
from ledger_api import reviews
from ledger_benchmark.context import fit_context


def lines(entry_id='source', ref='target', entered='2024-01-01'):
    return pd.DataFrame({'posting_id': [entry_id] * 2, 'ref_id': [ref] * 2,
                         'entered_date': [entered] * 2, 'document_date': ['2023-12-31'] * 2,
                         'posting_date': ['2023-12-31'] * 2, 'gl_account': ['100', '200'],
                         'amount': [10.10, 10.10], 'cd_flag': ['D', 'C'], 'user': ['u1', 'u1'],
                         'tax_rate': [0, 0], 'text': ['payment', 'payment']})


def test_external_scope_removes_only_historical_documents_not_learned_norms():
    reference = fit_context(lines('target'))
    bundle = {'context_reference': reference}
    scoped = scoped_bundle(bundle, 'isolated', 'external')
    assert not scoped['context_reference'].train_documents
    assert scoped['context_reference'].account_amount_median == reference.account_amount_median
    assert reference.train_documents and scoped['context_reference'] is not reference
    with pytest.raises(ValueError, match='ledger2026'):
        scoped_bundle(bundle, 'published', 'other-company')


def test_evidence_uses_eligible_model_snapshot_not_arbitrary_matching_id():
    source = lines()
    old = lines('target', '', '2024-01-02')
    future = lines('target', '', '2024-12-01')
    reference = fit_context(old)
    bundle = {'context_reference': reference}
    cutoff = pd.Timestamp('2024-06-30')
    rendered = visible_evidence(source, future, bundle, cutoff)
    assert set(rendered.posting_id) == {'source'}  # future row cannot stand in for known older snapshot
    rendered = visible_evidence(source, old, bundle, cutoff)
    assert set(rendered.posting_id) == {'source', 'target'}
    isolated = scoped_bundle(bundle, 'isolated', 'external')
    assert set(visible_evidence(source, old, isolated, cutoff).posting_id) == {'source'}


def test_multi_reference_and_user_summary_is_order_invariant_and_keeps_every_link():
    source = lines()
    source.loc[1, ['ref_id', 'user', 'text']] = ['second-target', 'u2', 'second note']
    frame = pd.concat([source, lines('target', ''), lines('second-target', '')], ignore_index=True)
    one = summarize(frame)
    two = summarize(frame.sample(frac=1, random_state=4))
    pd.testing.assert_frame_equal(one.sort_index(), two.sort_index())
    assert one.loc['source', 'refs'] == ('second-target', 'target')
    assert one.loc['source', 'users'] == ('u1', 'u2')
    scores = pd.DataFrame({'score': [.8], 'detector': ['test']}, index=['source'])
    dataset = Dataset('test', 'test', scores, frame, one, '2024-12-31', False)
    assert dataset.inbound('target') == ['source'] and dataset.inbound('second-target') == ['source']


def test_csv_parser_enforces_company_and_cent_precision_and_discards_outcomes():
    frame = lines()
    frame['company_id'] = 'company-a'
    frame['label'], frame['marking'] = 1, 8
    content = frame.to_csv(index=False, sep=';').encode()
    parsed = read_lines(content, 'company-a')
    assert 'label' not in parsed and 'marking' not in parsed
    with pytest.raises(ValueError, match='şirket'):
        read_lines(content, 'company-b')
    frame.loc[0, 'amount'] = 1.005
    with pytest.raises(ValueError, match='cent precision'):
        read_lines(frame.to_csv(index=False, sep=';').encode(), 'company-a')


@pytest.mark.parametrize('column,value', [('posting_id', ''), ('user', ''), ('gl_account', ''),
                                          ('entered_date', ''), ('cd_flag', 'unknown')])
def test_csv_parser_rejects_missing_essential_business_fields(column, value):
    frame = lines()
    frame.loc[0, column] = value
    with pytest.raises(ValueError, match=column):
        read_lines(frame.to_csv(index=False, sep=';').encode(), 'declared-company')


def test_persisted_analysis_rejects_tampered_scope_or_data(tmp_path):
    frame = lines()
    content = frame.to_csv(index=False, sep=';').encode()
    provenance = {'input_sha256': hashlib.sha256(content).hexdigest(), 'company_id': 'a', 'audit_as_of': '2024-06-30'}
    key = 'u-' + hashlib.sha256(json.dumps(provenance, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    provenance['analysis_id'] = key
    dataset = Dataset(key, 'test', pd.DataFrame({'score': [.5], 'detector': ['test']}, index=['source']),
                      frame, summarize(frame), '2024-06-30', False, provenance=provenance)
    storage = AnalysisStorage(tmp_path)
    storage.save(dataset, content)
    manifest, restored, _, scores = storage.load(key)
    pd.testing.assert_frame_equal(restored, frame)
    assert manifest['key'] == key and scores.iloc[0].score == .5
    path = storage.path(key) / 'manifest.json'
    changed = json.loads(path.read_text(encoding='utf-8'))
    changed['provenance']['company_id'] = 'other'
    path.write_text(json.dumps(changed), encoding='utf-8')
    with pytest.raises(ValueError, match='kapsamı'):
        storage.load(key)
    path.write_text(json.dumps(manifest), encoding='utf-8')
    (storage.path(key) / 'input.csv').write_bytes(b'tampered')
    with pytest.raises(ValueError, match='bütünlük'):
        storage.load(key)


def test_review_history_preserves_changes_deletion_and_scope(tmp_path):
    path = tmp_path / 'review.sqlite'
    reviews.save(path, 'analysis-a', 'entry', 'uncertain', 'first', 'one')
    reviews.save(path, 'analysis-a', 'entry', 'normal', 'second', 'two')
    reviews.delete(path, 'analysis-a', 'entry', 'three')
    assert reviews.for_dataset(path, 'analysis-a') == {}
    assert reviews.history(path, 'analysis-b', 'entry') == []
    events = reviews.history(path, 'analysis-a', 'entry')
    assert [event['action'] for event in events] == ['create', 'update', 'delete']
    assert events[1]['previous']['note'] == 'first' and events[2]['reviewer'] == 'three'


def test_analysis_quota_rejects_without_deleting_or_leaving_partial_files(tmp_path, monkeypatch):
    from ledger_api import analysis_storage
    frame = lines()
    content = frame.to_csv(index=False, sep=';').encode()
    provenance = {'input_sha256': hashlib.sha256(content).hexdigest(), 'company_id': 'a', 'audit_as_of': '2024-06-30'}
    key = 'u-' + hashlib.sha256(json.dumps(provenance, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    provenance['analysis_id'] = key
    dataset = Dataset(key, 'test', pd.DataFrame({'score': [.5], 'detector': ['test']}, index=['source']),
                      frame, summarize(frame), '2024-06-30', False, provenance=provenance)
    storage = AnalysisStorage(tmp_path)
    monkeypatch.setattr(analysis_storage, 'MAX_PERSISTED_ANALYSES', 0)
    with pytest.raises(ValueError, match='kota'):
        storage.save(dataset, content)
    assert not list(tmp_path.iterdir())


def test_background_scoring_is_bounded_and_does_not_block_health(tmp_path, monkeypatch):
    app = create_app(tmp_path)
    gate = threading.Event()
    started = threading.Event()
    def slow_score(*args, **kwargs):
        started.set()
        assert gate.wait(10)
        return SimpleNamespace(key='u-test', name='test', audit_as_of='2024-01-01', warnings=[], provenance={})
    monkeypatch.setattr(app.state.workspace, 'add_upload', slow_score)
    monkeypatch.setattr(app.state.workspace, 'table', lambda dataset: pd.DataFrame({'tier': ['none']}))
    with TestClient(app) as client:
        try:
            jobs = [client.post('/api/upload-jobs', files={'file': ('test.csv', b'fixture')}).json() for _ in range(2)]
            assert started.wait(2)
            assert client.post('/api/upload-jobs', files={'file': ('test.csv', b'fixture')}).status_code == 429
            before = time.monotonic()
            assert client.get('/api/health').status_code == 200
            assert time.monotonic() - before < 2
        finally:
            gate.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            states = [client.get('/api/upload-jobs/' + job['id']).json() for job in jobs]
            if all(item['status'] == 'completed' for item in states):
                break
            time.sleep(.02)
        assert all(item['status'] == 'completed' and item['progress'] == 100 for item in states)


def test_busy_upload_is_rejected_before_receiving_or_parsing_body(tmp_path):
    app = create_app(tmp_path)
    jobs = app.state.upload_jobs
    reserved = [jobs.reserve(), jobs.reserve()]
    received = False
    messages = []
    async def receive():
        nonlocal received
        received = True
        raise AssertionError('Busy request body must not be received')
    async def send(message):
        messages.append(message)
    async def unreachable(*args):
        raise AssertionError('Busy request must not reach multipart parser')
    try:
        middleware = UploadByteLimit(unreachable, jobs)
        asyncio.run(middleware({'type': 'http', 'method': 'POST', 'path': '/api/upload-jobs', 'headers': []}, receive, send))
        assert messages[0]['status'] == 429 and not received
    finally:
        for reservation in reserved:
            reservation.release()
        jobs.close()


def test_invalid_multipart_releases_admission_slots(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        for _ in range(4):
            assert client.post('/api/upload-jobs', data={'company_id': 'a'}).status_code == 422


def test_streamed_upload_without_content_length_has_a_body_limit(tmp_path, monkeypatch):
    from ledger_api import main
    monkeypatch.setattr(main, 'MAX_UPLOAD_BYTES', 16)
    def chunks():
        yield b'--fixture\r\nContent-Disposition: form-data; name="file"; filename="test.csv"\r\n\r\n'
        yield b'x' * (1024 * 1024 + 100)
        yield b'\r\n--fixture--\r\n'
    with TestClient(create_app(tmp_path)) as client:
        response = client.post('/api/upload-jobs', content=chunks(), headers={'Content-Type': 'multipart/form-data; boundary=fixture'})
        assert response.status_code == 413
        assert client.get('/api/health').status_code == 200
        # Rejection must return its admission slot as well.
        reservations = [client.app.state.upload_jobs.reserve(), client.app.state.upload_jobs.reserve()]
        for reservation in reservations:
            reservation.release()


def test_linked_score_is_not_attached_to_a_different_visible_version(tmp_path):
    source = lines('target', '', '2024-01-01')
    later = lines('target', '', '2024-03-01')
    later.loc[:, 'amount'] = 20.20
    scores = pd.DataFrame({'score': [.8], 'detector': ['test']}, index=['target'])
    dataset = Dataset('test', 'test', scores, source, summarize(source), '2024-06-30', False,
                      thresholds={'medium': .5}, evidence_lines=later)
    workspace = Workspace(tmp_path)
    linked = workspace._linked(dataset, 'target', 'outgoing')
    assert linked['available'] and linked['gross'] == 20.20
    assert linked['score'] is None and linked['tier'] is None


@pytest.mark.parametrize('scope', ['published', 'supplied'])
def test_supplied_and_published_history_use_one_scoring_and_evidence_scope(tmp_path, monkeypatch, scope):
    from ledger_api import store
    from ledger_benchmark.context import build_context_features
    source, target = lines(), lines('target', '', '2024-02-01')
    future = lines('future', '', '2024-12-01')
    workspace = Workspace(tmp_path)
    workspace.ensure = lambda: workspace
    workspace.bundle = {'context_reference': fit_context(lines('training', '')), 'model_name': 'test'}
    workspace.history = pd.concat([target, future], ignore_index=True)
    workspace.evaluation_set = SimpleNamespace(provenance={'input_sha256': 'published-source-sha'})
    workspace.thresholds = {'medium': .5}
    workspace.model_hashes = {'model_sha256': 'test-model', 'development_sha256': 'test-dev', 'policies_sha256': 'test-policy'}
    workspace.model_info = lambda: {'artifact': 'test'}
    observed = {}
    def score(raw, bundle, as_of, mode):
        features = build_context_features(raw, bundle['context_reference'], as_of=as_of)
        observed.update(features=features)
        return features.assign(score=.7, detector='test', entry_id=features.index)
    monkeypatch.setattr(store, 'score_batch', score)
    content = source.to_csv(index=False, sep=';').encode()
    supplied = workspace.history.to_csv(index=False, sep=';').encode() if scope == 'supplied' else None
    dataset = workspace.add_upload('test.csv', content, '2024-06-30', 'ledger2026', scope, history_content=supplied)
    assert observed['features'].iloc[0].context_ref_resolved_count == 1
    assert set(dataset.evidence_lines.posting_id) == {'source', 'target'}
    assert dataset.provenance['history_scope'] == scope
    if supplied:
        assert dataset.provenance['history_sha256'] == hashlib.sha256(supplied).hexdigest()
        assert (workspace.storage.path(dataset.key) / 'provided_history.csv').is_file()
