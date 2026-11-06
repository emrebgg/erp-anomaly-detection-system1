import gzip
import json
from copy import deepcopy

from fastapi.testclient import TestClient

from procurement_desktop.app import create_app
from procurement_desktop.store import digest
from procurement_process.examples import demo


def initial(client):
    target=client.get('/api/operator/process-example').json()['target']
    response=client.post('/api/procurement-legal/review',json=target)
    assert response.status_code==200,response.text
    return response.json()


def test_process_model_save_report_backup_and_restore(tmp_path):
    with TestClient(create_app(folder=tmp_path/'source')) as c:
        before=initial(c)
        options=c.get('/api/operator/process-example').json()['options']
        request=options|{'session_id':before['review_session_id'],'expected_analysis_sha256':before['analysis_sha256']}
        response=c.post('/api/operator/process-review',json=request)
        assert response.status_code==200,response.text
        current=response.json();process=current['process_review']
        assert current['findings']==before['findings'] and current['analysis_sha256']==before['analysis_sha256']
        assert process['learning']['models'][0]['state']=='fitted'
        assert {'machine_learning','process_mining','workflow_rule'}<={f['origin'] for f in process['findings']}
        save={'session_id':current['review_session_id'],'expected_analysis_sha256':current['analysis_sha256'],'title':'SYNTHETIC process model'}
        assert c.post('/api/operator/cases',json=save).status_code==409
        save['expected_process_sha256']=process['review_sha256']
        saved=c.post('/api/operator/cases',json=save)
        assert saved.status_code==200,saved.text
        cid=saved.json()['case']['id']
        opened=c.get('/api/operator/cases/'+cid)
        assert opened.status_code==200,opened.text
        assert opened.json()['snapshot']['result']['process_review']==process
        report=c.get('/api/operator/cases/'+cid+'/report')
        assert report.status_code==200 and 'Süreç madenciliği ve ML' in report.text
        backup=c.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'restored')) as c:
        preview=c.post('/api/operator/backup/preview',files={'file':('backup.json.gz',backup,'application/gzip')})
        assert preview.status_code==200,preview.text
        restored=c.post('/api/operator/backup/restore',json={'preview_id':preview.json()['preview_id']})
        assert restored.status_code==200,restored.text
        assert c.get('/api/operator/cases/'+cid).json()['snapshot']['result']['process_review']==process


def test_missing_reference_record_state_rejected_before_defaults_become_evidence(tmp_path):
    with TestClient(create_app(folder=tmp_path/'source')) as c:
        before=initial(c);options=demo()['options']
        del options['reference']['payments'][0]['status']
        response=c.post('/api/operator/process-review',json=options|{'session_id':before['review_session_id'],'expected_analysis_sha256':before['analysis_sha256']})
        assert response.status_code==422
        assert c.get('/api/operator/cases').json()['total']==0


def test_rehashed_model_score_tampering_rejected_on_backup_preview(tmp_path):
    with TestClient(create_app(folder=tmp_path/'source')) as c:
        before=initial(c);options=c.get('/api/operator/process-example').json()['options']
        current=c.post('/api/operator/process-review',json=options|{'session_id':before['review_session_id'],'expected_analysis_sha256':before['analysis_sha256']}).json()
        saved=c.post('/api/operator/cases',json={'session_id':current['review_session_id'],'expected_analysis_sha256':current['analysis_sha256'],'expected_process_sha256':current['process_review']['review_sha256'],'title':'SYNTHETIC tamper gate'})
        assert saved.status_code==200,saved.text
        archive=json.loads(gzip.decompress(c.get('/api/operator/backup').content))
        item=archive['cases'][0]['case'];snapshot=json.loads(item['snapshot'])
        value=snapshot['result']['process_review'];value['learning']['scores'][0]['score']=.9999
        value['review_sha256']=digest({k:v for k,v in value.items() if k!='review_sha256'})
        item['snapshot']=json.dumps(snapshot,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        item['snapshot_sha256']=digest(snapshot)
        raw=gzip.compress(json.dumps(archive).encode())
        assert c.post('/api/operator/backup/preview',files={'file':('changed.json.gz',raw,'application/gzip')}).status_code==422
