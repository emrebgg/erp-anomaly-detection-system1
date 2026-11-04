from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from finrca_benchmark.core import write_once,sha
from research_upgrades import router,snapshot,phase2_summary,phase2_template


def fake_bundle(root):
    code=root/'dummy.py'; code.write_text('a=1',encoding='utf8')
    output=root/'outputs/research_phase2_v1/operations'
    output.mkdir(parents=True)
    (output/'review_template.csv').write_text('case_id,annotation\na,\n',encoding='utf8')
    write_once(output/'prediction_lock.json',{'artifacts':{'review_template.csv':sha(output/'review_template.csv')}})
    folder=root/'docs/benchmarks/research_phase2_v1'
    write_once(folder/'plan.json',{'code_sha256':{'dummy.py':sha(code)},'experiment_artifacts':{
        'operations/prediction_lock.json':sha(output/'prediction_lock.json')}})
    write_once(folder/'report.json',{'version':'research_phase2_v1','promoted':False,'experiments':{
        'operations':{'promoted':False,'results':[1,2],'annotation_status':'awaiting_independent_human_labels'}}})
    write_once(folder/'publication.json',{'version':'research_phase2_v1','metadata_sha256':{
        n:sha(folder/n) for n in ['plan.json','report.json']}})
    return output


def test_phase2_summary_does_not_expose_raw_results(tmp_path):
    fake_bundle(tmp_path)
    result=phase2_summary(tmp_path)
    assert 'results' not in result['experiments']['operations']
    assert result['experiments']['operations']['annotation_status']=='awaiting_independent_human_labels'


def test_template_tampering_is_rejected(tmp_path):
    output=fake_bundle(tmp_path)
    assert phase2_template(tmp_path)==output/'review_template.csv'
    (output/'review_template.csv').write_text('changed',encoding='utf8')
    with pytest.raises(ValueError,match='template differs'): phase2_template(tmp_path)


def test_unfinished_phase2_routes_return_503_and_never_train(tmp_path):
    app=FastAPI(); app.include_router(router(tmp_path),prefix='/api/research'); client=TestClient(app)
    for path in ['phase2','phase2/report','phase2/review-template']:
        assert client.get('/api/research/'+path).status_code==503
    assert not (tmp_path/'outputs').exists()


def test_completed_phase2_template_is_read_only_download(tmp_path):
    fake_bundle(tmp_path)
    app=FastAPI(); app.include_router(router(tmp_path),prefix='/api/research'); client=TestClient(app)
    response=client.get('/api/research/phase2/review-template')
    assert response.status_code==200 and 'annotation' in response.text
    assert 'attachment' in response.headers['content-disposition']
    assert client.post('/api/research/phase2').status_code==405
