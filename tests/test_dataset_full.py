"""Integrity, cancellation and real event-derived controls for the live full scan."""
import gzip
import json
from hashlib import sha256
import threading
import time
from uuid import UUID
import xml.etree.ElementTree as ET

from fastapi.testclient import TestClient
import pytest

from procurement_desktop import dataset_full as full
from procurement_desktop.app import create_app
from procurement_desktop.dataset_library import bpi, explanations


@pytest.fixture
def source(tmp_path, monkeypatch):
    root = ET.Element('log')
    for i in range(32):
        trace = ET.SubElement(root, 'trace')
        attrs = {'concept:name': f'PO_{i}', 'Purchasing Document': f'PO{i}',
                 'Item Category': full.demo.AFTER, 'Vendor': 'V1', 'Spend area text': 'Test', 'Goods Receipt': 'true'}
        for key, value in attrs.items():
            ET.SubElement(trace, 'string', key=key, value=value)
        events = [(full.demo.PO, 1), (full.demo.GR, 2), (full.demo.IR, 3), (full.demo.CI, 4)]
        if i == 0:
            events = [(full.demo.PO, 1), (full.demo.CI, 2), (full.demo.GR, 3), (full.demo.IR, 4)]
        if i >= 16:
            events.append(('Change Price', 5))
        for activity, day in events:
            event = ET.SubElement(trace, 'event')
            ET.SubElement(event, 'string', key='concept:name', value=activity)
            ET.SubElement(event, 'date', key='time:timestamp', value=f'2018-01-{day:02d}T00:00:00Z')
    raw = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    path = tmp_path / 'source.xes'
    path.write_bytes(raw)
    monkeypatch.setattr(full, 'SOURCE_SHA256', sha256(raw).hexdigest())
    monkeypatch.setattr(full, 'SOURCE_COUNTS', {'cases': 32, 'events': 144, 'purchase_documents': 32})
    monkeypatch.setattr(full, 'SOURCE_PATHS', (path,))
    return path


def test_all_cases_are_counted_but_only_candidates_and_capped_examples_retained(source):
    result = full.scan(source, lambda _: None, threading.Event())
    assert result['counts'] == {'cases': 32, 'events': 144, 'purchase_documents': 32,
                               'candidates': 1, 'no_signal': 15, 'excluded': 16, 'findings': 2}
    assert result['displayed_counts'] == {'review_candidate': 1, 'no_signal': 12, 'excluded': 12}
    assert len(result['cases']) == len(result['rows']) == 25
    row = result['rows'][0]
    assert {f['control'] for f in row['findings']} == {'clear_before_receipt', 'clear_before_invoice'}
    assert row['findings'][0]['facts'][-1]['value'] == 1
    assert type(row['findings'][0]['facts'][-1]['value']) is int  # Browser JSON writes 1.0 as 1.
    assert row['findings'][0]['focus_event_ids'] == ['PO_0:1', 'PO_0:2']
    assert result['counts']['cases'] > len(result['rows'])
    assert result['controls'][1]['flagged'] == 1
    assert result['legal_violation_confirmed'] is result['fraud_confirmed'] is False


def test_gzip_and_plain_source_produce_identical_evidence_and_hashes(source):
    compressed = source.with_suffix('.xes.gz')
    compressed.write_bytes(gzip.compress(source.read_bytes(), mtime=0))
    first = full.scan(source, lambda _: None, threading.Event())
    second = full.scan(compressed, lambda _: None, threading.Event())
    assert first['analysis_sha256'] == second['analysis_sha256']
    assert first['input_sha256'] == second['input_sha256'] == full.SOURCE_SHA256
    assert first['cases'] == second['cases']
    assert full.demo.digest({k: v for k, v in first.items() if k not in first['analysis_hash_excludes']}) == first['analysis_sha256']


@pytest.mark.parametrize('kind', ['hash', 'counts'])
def test_bad_source_never_returns_partial_results(source, monkeypatch, kind):
    if kind == 'hash':
        source.write_bytes(source.read_bytes().replace(b'2018-01-02', b'2018-01-03'))
    else:
        monkeypatch.setattr(full, 'SOURCE_COUNTS', {**full.SOURCE_COUNTS, 'cases': 31})
    with pytest.raises(ValueError, match='(Özgün kaynak|Kaynak beklenen)'):
        full.scan(source, lambda _: None, threading.Event())


def test_engine_or_source_changed_during_scan_is_rejected(source):
    def progress(_):
        source.write_bytes(source.read_bytes() + b' ')
    with pytest.raises(ValueError, match='tarama sırasında'):
        full.scan(source, progress, threading.Event())


def test_cancellation_publishes_no_result(source):
    event = threading.Event()
    event.set()
    with pytest.raises(full.Cancelled):
        full.scan(source, lambda _: None, event)


def test_retained_event_limit_rejects_modified_or_excessive_sources(source, monkeypatch):
    monkeypatch.setattr(full, 'MAX_RETAINED_EVENTS', 1)
    with pytest.raises(ValueError, match='bellek sınırını'):
        full.scan(source, lambda _: None, threading.Event())


def wait(scanner, identity):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        job = scanner.get(identity)
        if job['status'] != 'running':
            return job
        time.sleep(.01)
    pytest.fail('Worker did not finish')


def test_completed_scan_remains_readable_while_optional_persistence_waits(source):
    scanner=full.Scanner();entered=threading.Event();release=threading.Event()
    def save(job):entered.set();release.wait(3)
    scanner.completed_callback=save
    identity=scanner.start()['job_id']
    try:
        assert entered.wait(2)
        started=time.monotonic();job=scanner.get(identity)
        assert time.monotonic()-started<.5
        assert job['status']=='completed' and job['result']['counts']['cases']==32
    finally:release.set()


def test_cache_callback_failure_never_downgrades_a_verified_scan(source):
    scanner=full.Scanner()
    def fail(job):raise RuntimeError('injected storage callback failure')
    scanner.completed_callback=fail;identity=scanner.start()['job_id']
    deadline=time.monotonic()+2
    while time.monotonic()<deadline and scanner.persistence['state']!='failed':time.sleep(.01)
    assert scanner.persistence['state']=='failed'
    assert scanner.get(identity)['status']=='completed'
    assert scanner.get(identity)['result']['counts']['candidates']==1


def test_full_source_model_uses_original_events_and_reopens_without_generation(source, tmp_path, monkeypatch):
    import procurement_desktop.app as app_module
    calls=[]
    class Fake:
        def __init__(self,*args):pass
        def verify_free(self):return {'model_digest':'test-only'}
        def close(self):pass
        def request(self,*args,**kwargs):
            packet=json.loads(kwargs['json']['messages'][1]['content']);calls.append(packet)
            f=packet['findings'][0]
            answer={'finding_id':f['id'],'evidence_ids':f['evidence_ids'][:1],'source_ids':[],
                'reasoning':'Özgün olay sırası belge ve muhasebe kayıtlarıyla incelenmelidir.',
                'legal_context':'Kurum ve uygulanacak hukuk doğrulanmadığı için hukuki dayanak kurulamadı.',
                'missing_information':'Özgün fatura, teslim ve kapatma belgeleri gereklidir.'}
            return {'done':True,'model':explanations.MODEL,'message':{'content':json.dumps({'drafts':[answer]})}}
    monkeypatch.setattr(app_module,'local_model_client',Fake)
    folder=tmp_path/'records'
    with TestClient(create_app(folder=folder)) as client:
        identity=client.post('/api/operator/dataset-full/analyze').json()['job_id']
        base='/api/operator/dataset-full/'+identity
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            job=client.get(base).json()
            if job['status']!='running':break
            time.sleep(.01)
        assert job['status']=='completed'
        result=job['result'];case,row=bpi.project(result,'PO_0')
        assert {r['id'] for r in case['records']}=={e['event_id'] for e in result['cases'][0]['events']}
        assert {e['id'] for e in case['events']}=={e for f in row['findings'] for e in f['evidence_ids']}
        assert 'item_category' not in case['values'] and all('explanation' not in f for f in row['findings'])
        assert explanations.legal_packet(case)['state']=='scope_abstention'
        assert client.post(base+'/explain',json={'case_id':'PO_1','analysis_sha256':result['analysis_sha256']}).status_code==422
        assert client.post(base+'/explain',json={'case_id':'PO_0','analysis_sha256':'0'*64}).status_code==409
        receipt=client.post(base+'/explain',json={'case_id':'PO_0','analysis_sha256':result['analysis_sha256']}).json()
        assert receipt['state']=='accepted' and len(calls)==1
        assert receipt['legal_scope']=='scope_abstention' and receipt['legal_sources']==[]
        assert receipt['legal_validation'] is receipt['semantic_validation'] is False
        assert client.get(base).json()['result']==result
        assert client.get(base+'/explanations').json()['persistence']['state']=='saved'
    with TestClient(create_app(folder=folder)) as reopened:
        info=reopened.get('/api/operator/dataset-full').json()
        assert info['current_job_id']==identity and info['persistence']['state']=='restored'
        assert reopened.get(base).json()['result']==result
        assert reopened.get(base+'/explanations').json()['attempts']==[receipt] and len(calls)==1
        assert reopened.get('/api/operator/cases').json()['total']==0
    source.write_bytes(source.read_bytes()+b'changed')
    with TestClient(create_app(folder=folder)) as changed:
        info=changed.get('/api/operator/dataset-full').json()
        assert info['current_job_id'] is None and info['persistence']['state']=='unavailable'


def test_one_active_scan_and_cancellation_does_not_cancel_next_job(source, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    actual = full.scan
    def paused(path, progress, cancelled):
        entered.set()
        assert release.wait(3)
        return actual(path, progress, cancelled)
    monkeypatch.setattr(full, 'scan', paused)
    scanner = full.Scanner()
    first = scanner.start()
    assert entered.wait(3)
    assert scanner.start()['job_id'] == first['job_id']
    scanner.cancel(UUID(first['job_id']))
    release.set()
    finished = wait(scanner, first['job_id'])
    assert finished['status'] == 'cancelled' and 'result' not in finished
    second = scanner.start()
    assert second['job_id'] != first['job_id']
    with pytest.raises(full.HTTPException):
        scanner.cancel(first['job_id'])
    assert wait(scanner, second['job_id'])['status'] == 'completed'


def test_api_reconnects_to_current_scan_and_creates_no_records(source, tmp_path):
    client = TestClient(create_app(folder=tmp_path / 'records'))
    info = client.get('/api/operator/dataset-full').json()
    assert info['available'] and info['current_job_id'] is None
    started = client.post('/api/operator/dataset-full/analyze')
    assert started.status_code == 202
    identity = started.json()['job_id']
    assert client.get('/api/operator/dataset-full').json()['current_job_id'] == identity
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        job = client.get(f'/api/operator/dataset-full/{identity}').json()
        if job['status'] != 'running':
            break
        time.sleep(.01)
    assert job['status'] == 'completed', job
    assert job['result']['run_id'] == identity
    assert client.get('/api/operator/cases').json()['total'] == 0


def test_missing_source_is_actionable_and_corrupt_source_failure_has_no_result(source):
    source.unlink()
    assert full.availability()['available'] is False
    with pytest.raises(full.HTTPException) as error:
        full.Scanner().start()
    assert error.value.status_code == 409
    source.write_bytes(b'not XML')
    scanner = full.Scanner()
    job = scanner.start()
    finished = wait(scanner, job['job_id'])
    assert finished['status'] == 'failed' and 'result' not in finished
    assert finished['error']


def test_full_source_release_is_lossless_attributed_and_verifiable(source, tmp_path):
    from research_tools.build_local_release import copy_full_source
    destination = tmp_path / 'release'
    record = copy_full_source(destination)
    compressed = destination / record['path']
    assert gzip.decompress(compressed.read_bytes()) == source.read_bytes()
    assert record['content_sha256'] == full.SOURCE_SHA256
    assert record['container_sha256'] == sha256(compressed.read_bytes()).hexdigest()
    assert record['license'] == 'CC BY 4.0' and record['source_url'].startswith('https://doi.org/')
    assert record['counts'] == full.SOURCE_COUNTS
