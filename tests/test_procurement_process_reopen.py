from fastapi.testclient import TestClient

from procurement_desktop.app import create_app


def test_reopen_carries_process_inputs_without_old_model_outputs(tmp_path):
    with TestClient(create_app(folder=tmp_path)) as c:
        data=c.get('/api/operator/process-example').json()
        base=c.post('/api/procurement-legal/review',json=data['target']).json()
        result=c.post('/api/operator/process-review',json=data['options']|{'session_id':base['review_session_id'],
            'expected_analysis_sha256':base['analysis_sha256']}).json()
        saved=c.post('/api/operator/cases',json={'session_id':result['review_session_id'],'expected_analysis_sha256':result['analysis_sha256'],
            'expected_process_sha256':result['process_review']['review_sha256'],'title':'SYNTHETIC reanalysis inputs'}).json()['case']
        reopened=c.get('/api/operator/cases/'+saved['id']+'/input').json()
        assert reopened['process_input']==result['process_review']['input']
        assert 'process_review' not in reopened and 'process_rag_rationales' not in reopened
        before=c.get('/api/operator/cases/'+saved['id']).json()['snapshot']
        fresh=c.post('/api/procurement-legal/review',json=reopened['input']).json()
        assert 'process_review' not in fresh and 'process_rag_rationales' not in fresh
        recalculated=c.post('/api/operator/process-review',json=reopened['process_input']|{'session_id':fresh['review_session_id'],
            'expected_analysis_sha256':fresh['analysis_sha256']})
        assert recalculated.status_code==200,recalculated.text
        assert recalculated.json()['process_review']==result['process_review']
        assert c.get('/api/operator/cases/'+saved['id']).json()['snapshot']==before
