from copy import deepcopy
import gzip
import json
import sqlite3
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from procurement_desktop.app import create_app
from procurement_desktop.store import CaseUpdate, Conflict, MemoryVault, Expired, Store, validate_backup, digest
from procurement_grounding.study_data import case


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(folder=tmp_path/'records'))


def review(client):
    r=client.post('/api/procurement-legal/review',json=case('approval_missing',6)[0])
    assert r.status_code==200,r.text
    return r.json()


def save(client,r,title='Onay dosyası'):
    response=client.post('/api/operator/cases',json={'session_id':r['review_session_id'],'expected_analysis_sha256':r['analysis_sha256'],'title':title})
    assert response.status_code==200,response.text
    return response.json()['case']


def test_no_research_artifacts_required_and_real_cases_not_preselected(client):
    assert client.get('/api/client-profile').json()['mode']=='local'
    assert client.get('/api/operator/health').json()['sources']['ready']
    assert client.get('/api/procurement-legal/examples').json()['items'][0]['id']=='local-empty'
    for path in ('/api/repeat-specialist/summary','/api/procurement-grounding/study','/api/procurement-legal/model-transfer/x/y','/api/meta','/api/docs'):
        assert client.get(path).status_code==404
    assert client.get('/api/operator/cases').json()['total']==0


def test_default_data_folder_is_stable_across_desktop_host_environments(monkeypatch,tmp_path):
    import os
    from pathlib import Path
    from procurement_desktop.app import data_folder
    monkeypatch.delenv('PROCUREMENT_LOCAL_DATA_DIR',raising=False)
    expected=data_folder()
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path/'host-specific-cache'))
    assert data_folder()==expected
    if os.name=='nt': assert expected==Path.home()/'SatinalmaInceleme'
    monkeypatch.setenv('PROCUREMENT_LOCAL_DATA_DIR',str(tmp_path/'explicit'))
    assert data_folder()==tmp_path/'explicit'


def test_default_storage_is_shared_by_the_durable_modules(monkeypatch,tmp_path):
    monkeypatch.setenv('PROCUREMENT_LOCAL_DATA_DIR',str(tmp_path/'default-store'))
    app=create_app()
    assert app.state.invoice_pipeline is not None
    assert app.state.invoice_pipeline.store.folder==app.state.store.folder/'live-invoices'


def test_stop_is_bound_to_instance_and_explicitly_managed_server(tmp_path):
    calls=[]
    c=TestClient(create_app(folder=tmp_path/'stop',stop_callback=lambda: calls.append('stopped')))
    profile=c.get('/api/client-profile').json()
    assert len(profile['installation_id'])==64 and len(profile['build_id'])==64
    assert c.post('/api/operator/stop',json={'preview_id':str(uuid4())}).status_code==403
    assert calls==[]
    assert c.post('/api/operator/stop',json={'preview_id':profile['instance_id']}).status_code==200
    assert calls==['stopped']
    unmanaged=TestClient(create_app(folder=tmp_path/'unmanaged'))
    token=unmanaged.get('/api/client-profile').json()['instance_id']
    assert unmanaged.post('/api/operator/stop',json={'preview_id':token}).status_code==403


def test_optional_model_cannot_use_external_provider_or_environment_proxy(monkeypatch):
    from procurement_desktop.app import local_model_client
    from payables_system2.client import Settings
    monkeypatch.setenv('HTTP_PROXY','http://127.0.0.1:1')
    monkeypatch.setenv('ALL_PROXY','http://127.0.0.1:1')
    monkeypatch.setenv('NO_PROXY','')
    client=local_model_client(Settings('ollama','explicit-local-model'))
    try:
        assert str(client.http.base_url)=='http://127.0.0.1:11434'
        assert client.http.trust_env is False
    finally: client.close()
    with pytest.raises(ValueError): local_model_client(Settings('evren','external-model'))


def test_legacy_saved_case_opens_without_fabricating_new_reasoning(client):
    result=review(client)
    snapshot=client.app.state.sessions.get(result['review_session_id'])
    snapshot['result'].pop('legal_reasoning')
    snapshot['result']['explanation']['mode']='llm_draft'
    saved,_=client.app.state.store.save(str(uuid4()),snapshot,'Eski kayıt')
    response=client.get('/api/operator/cases/'+saved['id'])
    assert response.status_code==200 and 'legal_reasoning' not in response.json()['snapshot']['result']
    report=client.get('/api/operator/cases/'+saved['id']+'/report')
    assert report.status_code==200 and 'önceki gerekçe sürümündendir' in report.text
    assert 'Yerel model dayanak ve belge önceliği seçti.' not in report.text


def test_damaged_saved_snapshot_fails_with_friendly_integrity_error(client):
    saved=save(client,review(client))
    with client.app.state.store.connection() as db:
        db.execute('UPDATE cases SET snapshot=? WHERE id=?',('{"damaged":true}',saved['id']))
    response=client.get('/api/operator/cases/'+saved['id'])
    assert response.status_code==503 and 'bütünlüğü' in response.json()['detail']


@pytest.mark.parametrize('details', ['{broken', '[]', '['*2000+'0'+']'*2000],
                         ids=['invalid_json','non_object','deeply_nested'])
def test_damaged_saved_history_fails_without_breaking_other_cases(client,details):
    saved=save(client,review(client))
    healthy=save(client,review(client),'Sağlam kayıt')
    with client.app.state.store.connection() as db:
        db.execute('UPDATE events SET details=? WHERE case_id=?',(details,saved['id']))
    response=client.get('/api/operator/cases/'+saved['id'])
    assert response.status_code==503 and 'bütünlüğü' in response.json()['detail']
    assert client.get('/api/operator/cases/'+healthy['id']).status_code==200
    with client.app.state.store.connection() as db:
        assert db.execute('SELECT details FROM events WHERE case_id=?',(saved['id'],)).fetchone()[0]==details


def test_missing_saved_history_is_reported_as_corruption(client):
    saved=save(client,review(client))
    with client.app.state.store.connection() as db:
        db.execute('DELETE FROM events WHERE case_id=?',(saved['id'],))
    response=client.get('/api/operator/cases/'+saved['id'])
    assert response.status_code==503 and 'bütünlüğü' in response.json()['detail']


def test_backup_missing_facts_rejected_even_if_checksum_recomputed(client):
    save(client,review(client))
    data=json.loads(gzip.decompress(client.get('/api/operator/backup').content))
    row=data['cases'][0]['case']; snapshot=json.loads(row['snapshot'])
    snapshot['result']['facts']=[]
    row['snapshot']=json.dumps(snapshot); row['snapshot_sha256']=digest(snapshot)
    raw=gzip.compress(json.dumps(data).encode())
    with pytest.raises(ValueError): validate_backup(raw)


def test_only_bounded_explanation_and_explicit_idempotent_save(client):
    r=review(client)
    assert r['explanation']['generation_method']=='bounded_evidence'
    assert r['explanation']['attempts']==0
    assert 'piyasa araştırması referansı mevcut' in r['explanation']['claims'][0]['statement']
    assert client.get('/api/operator/cases').json()['total']==0
    a=save(client,r); b=save(client,r)
    assert a['id']==b['id'] and client.get('/api/operator/cases').json()['total']==1
    assert a['snapshot']['result']['analysis_sha256']==r['analysis_sha256']
    assert len(a['history'])==1


def test_cannot_save_client_authored_results_or_expired_session(client):
    fake={'session_id':str(uuid4()),'expected_analysis_sha256':'a'*64,'title':'Fake'}
    assert client.post('/api/operator/cases',json=fake).status_code==410
    r=review(client); fake['session_id']=r['review_session_id']
    assert client.post('/api/operator/cases',json=fake).status_code==409
    fake['result']={'legal_validation':True}
    assert client.post('/api/operator/cases',json=fake).status_code==422


def test_durable_history_and_revision_conflict_preserve_current_notes(client,tmp_path):
    saved=save(client,review(client)); identity=saved['id']
    change={'title':'Yeni başlık','status':'awaiting_documents','notes':'Asıl onay belgesi istendi.','actor':'Test kullanıcısı','expected_revision':1}
    response=client.patch('/api/operator/cases/'+identity,json=change)
    assert response.status_code==200 and response.json()['revision']==2
    assert client.patch('/api/operator/cases/'+identity,json={**change,'notes':'Eski sekme'}).status_code==409
    restarted=TestClient(create_app(folder=tmp_path/'records'))
    row=restarted.get('/api/operator/cases/'+identity).json()
    assert row['notes']==change['notes'] and row['status']=='awaiting_documents'
    assert len(row['history'])==2 and row['snapshot_sha256']==saved['snapshot_sha256']
    assert row['current_compatible'] is True


def test_backup_preview_restore_is_merge_only_and_never_overwrites(client,tmp_path):
    a=save(client,review(client))
    exported=client.get('/api/operator/backup')
    assert exported.status_code==200
    raw=exported.content
    other=TestClient(create_app(folder=tmp_path/'other'))
    preview=other.post('/api/operator/backup/preview',files={'file':('backup.json.gz',raw,'application/gzip')})
    assert preview.status_code==200 and preview.json()['new']==1
    assert other.get('/api/operator/cases').json()['total']==0
    restored=other.post('/api/operator/backup/restore',json={'preview_id':preview.json()['preview_id']})
    assert restored.json()=={'added':1,'skipped':0,'overwritten':0}
    row=other.get('/api/operator/cases/'+a['id']).json()
    assert row['origin']=='backup' and row['snapshot_sha256']==a['snapshot_sha256'] and row['revision']==2
    change={'title':'Güncel dosya','status':'in_review','notes':'Yeni çalışma','actor':'Yerel kullanıcı','expected_revision':2}
    assert other.patch('/api/operator/cases/'+a['id'],json=change).status_code==200
    again=other.post('/api/operator/backup/preview',files={'file':('backup.json.gz',raw,'application/gzip')}).json()
    assert again['conflicts']==1
    assert other.post('/api/operator/backup/restore',json={'preview_id':again['preview_id']}).json()['overwritten']==0
    assert other.get('/api/operator/cases/'+a['id']).json()['notes']=='Yeni çalışma'


def test_altered_backup_and_truncated_gzip_rejected_before_restore(client):
    save(client,review(client))
    raw=client.get('/api/operator/backup').content
    data=json.loads(gzip.decompress(raw))
    snapshot=json.loads(data['cases'][0]['case']['snapshot'])
    snapshot['result']['legal_validation']=True
    data['cases'][0]['case']['snapshot']=json.dumps(snapshot)
    data['cases'][0]['case']['snapshot_sha256']=digest(snapshot)
    altered=gzip.compress(json.dumps(data).encode())
    for packed in (altered,raw[:10],b'not gzip'):
        response=client.post('/api/operator/backup/preview',files={'file':('bad.gz',packed,'application/gzip')})
        assert response.status_code==422
    assert client.get('/api/operator/cases').json()['total']==1


def test_deeply_nested_import_and_backup_are_rejected_without_losing_saved_cases(client):
    saved=save(client,review(client))
    nested=b'['*2000+b'0'+b']'*2000
    for url,name,raw in [('/api/procurement-legal/import-preview','bad.json',nested),
                         ('/api/operator/backup/preview','bad.gz',gzip.compress(nested))]:
        response=client.post(url,files={'file':(name,raw)})
        assert response.status_code==422
    assert client.get('/api/operator/cases/'+saved['id']).status_code==200


def test_backup_preview_detects_changed_metadata_and_session_collisions(client,tmp_path):
    saved=save(client,review(client))
    data=json.loads(gzip.decompress(client.get('/api/operator/backup').content))
    data['cases'][0]['case']['title']='Başka başlık'
    packed=gzip.compress(json.dumps(data).encode())
    assert client.app.state.store.preview_restore(packed)['summary']['conflicts']==1
    other=Store(tmp_path/'session-collision')
    copy,_=other.save(data['cases'][0]['case']['session_id'],saved['snapshot'],'Ayrı kayıt')
    assert copy['id']!=saved['id']
    summary=other.preview_restore(packed)['summary']
    assert summary=={'new':0,'existing':0,'conflicts':1,'total':1}
    assert other.restore(data)=={'added':0,'skipped':1,'overwritten':0}


def test_backup_preview_treats_same_id_with_different_session_as_conflict(client):
    saved=save(client,review(client))
    data=json.loads(gzip.decompress(client.get('/api/operator/backup').content))
    data['cases'][0]['case']['session_id']=str(uuid4())
    packed=gzip.compress(json.dumps(data).encode())
    assert client.app.state.store.preview_restore(packed)['summary']=={'new':0,'existing':0,'conflicts':1,'total':1}
    assert client.app.state.store.restore(data)=={'added':0,'skipped':1,'overwritten':0}
    assert client.get('/api/operator/cases/'+saved['id']).json()['snapshot_sha256']==saved['snapshot_sha256']


def test_file_import_validation_does_not_block_health_requests(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    import procurement_desktop.app as module
    entered,release=Event(),Event()
    def slow_preview(raw,filename):
        entered.set()
        assert release.wait(10)
        return {'ok':True}
    monkeypatch.setattr(module,'preview',slow_preview)
    with TestClient(create_app(folder=tmp_path/'responsive-import')) as c, ThreadPoolExecutor(max_workers=2) as pool:
        pending=pool.submit(c.post,'/api/procurement-legal/import-preview',files={'file':('fixture.json',b'{}')})
        try:
            assert entered.wait(5)
            assert pool.submit(c.get,'/api/client-profile').result(timeout=3).status_code==200
            assert not pending.done()
        finally:
            release.set()
        assert pending.result(timeout=5).status_code==200


def test_print_report_escapes_record_titles_notes_and_has_no_remote_resources(client):
    row=save(client,review(client),'<script>alert(1)</script>')
    client.patch('/api/operator/cases/'+row['id'],json={'title':'<script>alert(1)</script>','status':'open','notes':'<img src=x onerror=alert(1)>','actor':'Yerel kullanıcı','expected_revision':1})
    report=client.get('/api/operator/cases/'+row['id']+'/report')
    assert report.status_code==200
    assert '<script>alert(1)</script>' not in report.text and '<img src=x' not in report.text
    assert '&lt;script&gt;' in report.text and 'window.print()' in report.text
    assert "default-src 'none'" in report.headers['content-security-policy']


def test_cross_origin_and_wrong_host_writes_blocked(client):
    assert client.post('/api/procurement-legal/review',json=case('price',6)[0],headers={'Origin':'https://unrelated.example'}).status_code==403
    assert client.get('/api/client-profile',headers={'Host':'unrelated.example'}).status_code==400
    assert client.post('/api/procurement-legal/review',json=case('price',6)[0],headers={'Origin':'http://testserver'}).status_code==200


def test_empty_requests_and_large_json_cannot_be_successful_reviews(client):
    empty=client.get('/api/procurement-legal/examples').json()['items'][0]['payload']
    assert client.post('/api/procurement-legal/review',json=empty).status_code==422
    response=client.post('/api/procurement-legal/review',content=b' '*(512*1024+1),headers={'Content-Type':'application/json'})
    assert response.status_code==413


def test_delete_requires_current_revision_and_removes_case_events(client):
    row=save(client,review(client)); url='/api/operator/cases/'+row['id']
    assert client.delete(url+'?expected_revision=2').status_code==409
    assert client.delete(url+'?expected_revision=1').status_code==204
    assert client.get(url).status_code==404
    with client.app.state.store.connection() as db: assert db.execute('SELECT count(*) FROM events').fetchone()[0]==0


def test_memory_sessions_expire_and_future_storage_version_is_not_downgraded(tmp_path):
    vault=MemoryVault(ttl=-1); key=vault.put({'private':'data'})
    with pytest.raises(Expired): vault.get(key)
    folder=tmp_path/'future'; folder.mkdir()
    with sqlite3.connect(folder/'incelemeler.sqlite3') as db: db.execute('PRAGMA user_version=99')
    with pytest.raises(ValueError,match='storage_version_unsupported'): Store(folder)
    with sqlite3.connect(folder/'incelemeler.sqlite3') as db: assert db.execute('PRAGMA user_version').fetchone()[0]==99


def test_backup_validation_keeps_other_requests_responsive(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    app=create_app(folder=tmp_path/'responsive-backup')
    entered, release=Event(), Event()
    def slow_validation(raw):
        assert raw==b'fixture'
        entered.set()
        assert release.wait(10)
        return {'data':{'cases':[]},'summary':{'new':0,'existing':0,'conflicts':0,'total':0}}
    monkeypatch.setattr(app.state.store,'preview_restore',slow_validation)
    with TestClient(app) as c, ThreadPoolExecutor(max_workers=2) as pool:
        pending=pool.submit(c.post,'/api/operator/backup/preview',files={'file':('fixture.gz',b'fixture')})
        try:
            assert entered.wait(5)
            profile=pool.submit(c.get,'/api/client-profile')
            assert profile.result(timeout=3).status_code==200
            assert not pending.done()
        finally:
            release.set()
        assert pending.result(timeout=5).status_code==200
