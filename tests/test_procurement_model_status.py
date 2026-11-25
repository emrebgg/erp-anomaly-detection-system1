from fastapi.testclient import TestClient
import pytest

from payables_system2.client import ProviderError, Settings
from procurement_desktop.app import create_app, local_model_client
from procurement_desktop.model_status import inspect
from procurement_legal.explanation import MODEL


class MetadataClient:
    failure=None
    digest='a'*64
    calls=[]
    closed=False
    def __init__(self,settings):
        assert settings.provider=='ollama' and settings.model==MODEL and settings.timeout==3
    def verify_free(self):
        self.calls.append('metadata')
        if self.failure:raise ProviderError(self.failure)
        return {'provider':'ollama','model':MODEL,'model_digest':self.digest}
    def request(self,*args,**kwargs):raise AssertionError('Status inspection must not generate text')
    def close(self):type(self).closed=True


@pytest.fixture(autouse=True)
def reset():
    MetadataClient.failure=None;MetadataClient.digest='a'*64;MetadataClient.calls=[];MetadataClient.closed=False


@pytest.mark.parametrize(('failure','state'),[(None,'available'),('ConnectError','service_unavailable'),
    ('Requested local model is not installed','model_missing'),('HTTP_500','not_verified')])
def test_setup_states_are_actionable_without_generation(failure,state):
    MetadataClient.failure=failure;value=inspect(MetadataClient)
    assert value['state']==state and value['calls_llm'] is False
    assert value['verification_scope']=='installed_model_metadata'
    assert MetadataClient.calls==['metadata'] and MetadataClient.closed
    assert value['model_digest']==('a'*64 if state=='available' else None)


def test_model_name_with_unverifiable_digest_is_not_ready():
    MetadataClient.digest='not-a-digest'
    assert inspect(MetadataClient)['state']=='not_verified'


def test_alternate_ollama_port_stays_on_loopback(monkeypatch):
    monkeypatch.setenv('PROCUREMENT_LOCAL_OLLAMA_PORT', '11435')
    monkeypatch.setenv('HTTP_PROXY', 'http://example.test:8080')
    client = local_model_client(Settings('ollama', MODEL))
    try:
        assert str(client.http.base_url) == 'http://127.0.0.1:11435'
        assert client.http.trust_env is False
        assert client.http.follow_redirects is False
    finally:
        client.close()


@pytest.mark.parametrize('port', ['0', '65536', 'https://example.test'])
def test_invalid_ollama_port_is_rejected(monkeypatch, port):
    monkeypatch.setenv('PROCUREMENT_LOCAL_OLLAMA_PORT', port)
    with pytest.raises(ValueError):
        local_model_client(Settings('ollama', MODEL))


def test_local_status_route_does_not_create_a_review_or_call_llm(tmp_path,monkeypatch):
    monkeypatch.setattr('procurement_desktop.app.local_model_client',MetadataClient)
    with TestClient(create_app(folder=tmp_path)) as client:
        response=client.get('/api/operator/model-status')
        assert response.status_code==200 and response.json()['state']=='available'
        assert response.json()['calls_llm'] is False
        assert client.get('/api/operator/cases').json()['total']==0
        assert MetadataClient.calls==['metadata']
