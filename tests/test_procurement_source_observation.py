import base64
from copy import deepcopy
import gzip
import json

import httpx
import pytest

from procurement_legal.corpus import Corpus
from research_tools.reobserve_procurement_sources import capture, observe


@pytest.fixture(scope='module')
def corpus(): return Corpus()


def factory(handler):
    return lambda **options: httpx.Client(transport=httpx.MockTransport(handler), **options)


def source_bytes(corpus, identity):
    d=corpus.data['documents'][identity];raw=(corpus.root/d['file']).read_bytes()
    return gzip.decompress(raw) if d.get('compression')=='gzip' else raw


def test_observation_checks_original_bytes_and_leaves_all_dates_unchanged(corpus,tmp_path):
    original=deepcopy(corpus.data);raw=source_bytes(corpus,'kik-4734')
    result=capture('kik-4734',corpus,tmp_path,factory(lambda request:httpx.Response(200,content=raw)))
    assert result['status']=='observed' and result['byte_identical'] and not result['unmatched_excerpt_ids']
    assert result['sha256']==corpus.data['documents']['kik-4734']['sha256']
    assert (tmp_path/result['file']).read_bytes()==raw
    assert corpus.data==original


def test_read_only_official_post_unwraps_and_validates_document(corpus,tmp_path):
    raw=source_bytes(corpus,'uyap-5018-2026')
    def handler(request):
        assert request.method=='POST' and request.url.host=='bedesten.adalet.gov.tr'
        assert json.loads(request.content)['data']['id']=='102938'
        return httpx.Response(200,json={'metadata':{'FMTY':'SUCCESS'},'data':{'mimeType':'text/html','version':9,'content':base64.b64encode(raw).decode()}})
    result=capture('uyap-5018-2026',corpus,tmp_path,factory(handler))
    assert result['status']=='observed' and result['byte_identical'] and result['transport_version']==9
    assert result['response_sha256']!=result['sha256']


@pytest.mark.parametrize('status',[302,404,503])
def test_http_failure_or_redirect_does_not_become_an_observation(corpus,tmp_path,status):
    result=capture('kik-4734',corpus,tmp_path,factory(lambda r:httpx.Response(status,headers={'location':'https://example.com'},content=b'bad')))
    assert result['status']=='failed' and result['http_status']==status and result['error']


def test_wrong_document_and_changed_excerpt_are_not_promoted(corpus,tmp_path):
    result=capture('kik-4734',corpus,tmp_path,factory(lambda r:httpx.Response(200,content=b'<html>not a Word file</html>')))
    assert result['status']=='failed'
    raw=source_bytes(corpus,'gib-230');obj=json.loads(raw);obj['resultContainer']['description']='Different official-looking text'
    result=capture('gib-230',corpus,tmp_path,factory(lambda r:httpx.Response(200,json=obj)))
    assert result['status']=='observed' and not result['byte_identical'] and result['unmatched_excerpt_ids']


def test_source_allowlist_rejects_before_any_request(corpus,tmp_path):
    changed=deepcopy(corpus);changed.data['documents']['kik-4734']['url']='http://127.0.0.1/private'
    def never(**options): raise AssertionError('request must not be made')
    result=capture('kik-4734',changed,tmp_path,never)
    assert result['status']=='failed' and result['error']=='untrusted_source_url'


def test_oversized_response_fails_closed(corpus,tmp_path,monkeypatch):
    monkeypatch.setattr('research_tools.reobserve_procurement_sources.MAX_BYTES',3)
    result=capture('kik-4734',corpus,tmp_path,factory(lambda r:httpx.Response(200,content=b'1234')))
    assert result['status']=='failed' and result['error']=='official_response_too_large'


def test_destination_and_selection_must_be_explicit_and_bounded(tmp_path):
    with pytest.raises(ValueError,match='destination'): observe(tmp_path)
