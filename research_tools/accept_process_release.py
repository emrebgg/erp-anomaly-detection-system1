"""Run with the release's own Python; no model calls or user-store writes."""
import argparse
import json
from pathlib import Path
import tempfile


def verify_rebound_process(current,recorded,analysis_sha256):
    from payables_system2.protocol import digest
    for value in (current,recorded):
        if digest({k:v for k,v in value.items() if k!='review_sha256'})!=value['review_sha256']:
            raise ValueError('process_digest_changed')
    if current['analysis_sha256']!=analysis_sha256:raise ValueError('current_analysis_binding_changed')
    def calculations(value):return {k:v for k,v in value.items() if k not in ('analysis_sha256','review_sha256')}
    if calculations(current)!=calculations(recorded):raise ValueError('recorded_process_calculations_changed')


def check(release,receipt_folder,old_receipt,output):
    from fastapi.testclient import TestClient
    import procurement_desktop.app as app
    from procurement_desktop import VERSION
    release=release.resolve();receipt_folder=receipt_folder.resolve();old_receipt=old_receipt.resolve();output=output.resolve()
    if not Path(app.__file__).resolve().is_relative_to(release): raise ValueError('not_running_packaged_application')
    calls=[]
    def never_call(settings):
        calls.append(settings);raise AssertionError('Release acceptance must not call a model')
    app.local_model_client=never_call
    saved=json.loads((receipt_folder/'saved-case.json').read_text(encoding='utf8'))
    original=saved['snapshot']['result'];backup=(receipt_folder/'backup.json.gz').read_bytes()
    old=json.loads(old_receipt.read_text(encoding='utf8'))
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='package-process-',dir=output.parent) as folder:
        with TestClient(app.create_app(root=release,folder=Path(folder))) as c:
            initial=c.post('/api/procurement-legal/review',json=saved['snapshot']['input'])
            assert initial.status_code==200,initial.text
            before=initial.json()
            response=c.post('/api/operator/process-review',json=original['process_review']['input']|{
                'session_id':before['review_session_id'],'expected_analysis_sha256':before['analysis_sha256']})
            assert response.status_code==200,response.text
            verify_rebound_process(response.json()['process_review'],original['process_review'],before['analysis_sha256'])
            preview=c.post('/api/operator/backup/preview',files={'file':('backup.json.gz',backup,'application/gzip')})
            assert preview.status_code==200,preview.text
            restore=c.post('/api/operator/backup/restore',json={'preview_id':preview.json()['preview_id']})
            assert restore.status_code==200,restore.text
            reopened=c.get('/api/operator/cases/'+saved['id'])
            assert reopened.status_code==200,reopened.text
            assert reopened.json()['snapshot']==saved['snapshot']
            report=c.get('/api/operator/cases/'+saved['id']+'/report')
            assert report.status_code==200 and 'Süreç bulgusunun LLM açıklaması' in report.text
            # Earlier 1.17 snapshots have no process explanation. Keep every
            # original analysis field while saving/reopening with this runtime.
            token=c.app.state.sessions.put(old['snapshot'])
            old_result=old['snapshot']['result']
            resaved=c.post('/api/operator/cases',json={'session_id':token,'expected_analysis_sha256':old_result['analysis_sha256'],
                'expected_process_sha256':old_result['process_review']['review_sha256'],'title':'SYNTHETIC older process snapshot'})
            assert resaved.status_code==200,resaved.text
            again=c.get('/api/operator/cases/'+resaved.json()['case']['id'])
            assert again.status_code==200 and again.json()['snapshot']==old['snapshot']
            assert c.get('/api/operator/cases/'+again.json()['id']+'/report').status_code==200
            assert c.get('/satin-alma-inceleme').status_code==200
            assert not calls
    summary={'passed':True,'version':VERSION,'packaged_import':True,'fresh_model_matches_recorded_model':True,
        'restored_snapshot_unchanged':True,'previous_1_17_snapshot_unchanged':True,'reports':2,'model_calls':len(calls),
        'uses_user_store':False}
    output.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('release',type=Path);parser.add_argument('receipt_folder',type=Path)
    parser.add_argument('old_receipt',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args();print(json.dumps(check(args.release,args.receipt_folder,args.old_receipt,args.output),ensure_ascii=False))
