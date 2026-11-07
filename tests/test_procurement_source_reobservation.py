from copy import deepcopy
import base64
import gzip
import json

import pytest
from procurement_legal.corpus import Corpus
from research_tools.observe_procurement_sources import run
from research_tools.reobserve_procurement_sources import checks, observe


@pytest.fixture(scope='module')
def corpus(): return Corpus()


def source(corpus, identity): return dict(corpus.data['documents'][identity], id=identity)


def content(corpus, identity):
    doc=corpus.data['documents'][identity];raw=(corpus.root/doc['file']).read_bytes()
    return gzip.decompress(raw) if doc.get('compression')=='gzip' else raw


def transport(raw):
    return lambda s:(raw,{'http_status':200,'certificate_verification':True,'final_url':s.get('transport',{}).get('url',s['url'])})


def test_checks_original_selectors_without_changing_any_source_date(corpus,tmp_path):
    original=deepcopy(corpus.data);folder=tmp_path/'observed'
    run(folder,[source(corpus,'kik-4734')],transport(content(corpus,'kik-4734')))
    result=checks(folder,corpus);row=result['checks'][0]
    assert row['status']=='checked' and row['matched_excerpt_ids'] and not row['unmatched_excerpt_ids']
    assert result['runtime_corpus_modified'] is result['temporal_extension_authorized'] is result['change_history_complete'] is False
    assert corpus.data==original


def test_publisher_envelope_uses_decoded_content_and_exact_version(corpus,tmp_path):
    doc=source(corpus,'uyap-5018-2026');raw=content(corpus,doc['id'])
    payload={'metadata':{'FMTY':'SUCCESS'},'data':{'mimeType':'text/html','version':9,'content':base64.b64encode(raw).decode()}}
    folder=tmp_path/'same';run(folder,[doc],transport(json.dumps(payload).encode()))
    assert checks(folder,corpus)['checks'][0]['status']=='checked'
    payload['data']['version']=10;folder=tmp_path/'version-change';run(folder,[doc],transport(json.dumps(payload).encode()))
    assert checks(folder,corpus)['checks'][0]['status']=='not_checked'


def test_changed_but_parseable_text_is_explicitly_unmatched(corpus,tmp_path):
    obj=json.loads(content(corpus,'gib-230'));obj['resultContainer']['description']='Different official-looking text'
    folder=tmp_path/'changed';run(folder,[source(corpus,'gib-230')],transport(json.dumps(obj).encode()))
    row=checks(folder,corpus)['checks'][0]
    assert row['status']=='checked' and row['observation_status']=='changed_bytes' and row['unmatched_excerpt_ids']
    assert row['temporal_extension_authorized'] is False


def test_wrong_document_kind_fails_parsing(corpus,tmp_path):
    folder=tmp_path/'wrong';run(folder,[source(corpus,'kik-4734')],transport(b'<html>Access denied</html>'))
    assert checks(folder,corpus)['checks'][0]['status']=='failed'


@pytest.mark.parametrize('mutation',['response','temporal_promotion'])
def test_recomputation_rejects_tampering_before_excerpt_checks(corpus,tmp_path,mutation):
    folder=tmp_path/'data';run(folder,[source(corpus,'kik-4734')],transport(content(corpus,'kik-4734')))
    if mutation=='response': (folder/'kik-4734.response').write_bytes(b'changed')
    else:
        value=json.loads((folder/'report.json').read_bytes());value['temporal_extension_authorized']=True
        (folder/'report.json').write_text(json.dumps(value),encoding='utf8')
    with pytest.raises(ValueError): checks(folder,corpus)


def test_new_receipts_are_restricted_to_workspace_output(tmp_path,monkeypatch):
    import research_tools.reobserve_procurement_sources as observer
    # Keep the boundary independent of pytest's --basetemp location, which may
    # itself be inside the real workspace's allowed output directory.
    monkeypatch.setattr(observer,'__file__',str(tmp_path/'workspace/research_tools/reobserve_procurement_sources.py'))
    with pytest.raises(ValueError,match='destination'):observe(tmp_path)


def test_download_identifies_read_only_audit_without_changing_tls_guards(monkeypatch):
    import httpx
    import research_tools.observe_procurement_sources as observer
    actual=httpx.Client
    def client(**options):
        assert options['trust_env'] is False and options['follow_redirects'] is False
        assert options['headers']['User-Agent']=='ProcurementEvidenceAudit/1.0'
        assert 'verify' not in options
        return actual(transport=httpx.MockTransport(lambda request:httpx.Response(200,content=b'official')),**options)
    monkeypatch.setattr(observer.httpx,'Client',client)
    raw,metadata=observer.download({'url':'https://dosyalar.kik.gov.tr/document.docx'})
    assert raw==b'official' and metadata['certificate_verification'] is True
