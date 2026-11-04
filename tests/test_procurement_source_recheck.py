import base64
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json

import pytest

from research_tools import check_procurement_sources as recheck


@pytest.fixture
def source(monkeypatch):
    text = 'Resmî seçili Türkçe metin'.encode('utf-8')
    doc = {'id': 'uyap-5018-2026', 'url': 'https://mevzuat.adalet.gov.tr/mevzuat/102938',
           'kind': 'html', 'sha256': sha256(text).hexdigest(),
           'transport': {'url': 'https://bedesten.adalet.gov.tr/mevzuat/getDocumentContent',
                         'method': 'POST', 'body': {'data': {'documentType': 'MEVZUAT', 'id': '102938'}}, 'version': 9}}
    envelope = {'metadata': {'FMTY': 'SUCCESS'}, 'data': {'mimeType': 'text/html', 'version': 9,
                'content': base64.b64encode(text).decode('ascii')}}
    monkeypatch.setattr(recheck.shutil, 'which', lambda _: None)
    requests = []
    def response(request, **kwargs):
        requests.append(request)
        return BytesIO(json.dumps(envelope).encode())
    monkeypatch.setattr(recheck.urllib.request, 'urlopen', response)
    return doc, envelope, text, requests


def test_api_document_is_compared_after_strict_decode_not_to_public_app_shell(source, tmp_path):
    doc, envelope, text, requests = source
    answer = recheck.fetch(doc, tmp_path)
    assert answer['status'] == 'unchanged' and answer['observed_sha256'] == doc['sha256']
    assert answer['observed_transport_version'] == 9
    assert requests[0].get_method() == 'POST'
    assert requests[0].full_url == doc['transport']['url']
    assert json.loads(requests[0].data) == doc['transport']['body']
    assert (tmp_path/'uyap-5018-2026.decoded.html').read_bytes() == text
    assert json.loads((tmp_path/'uyap-5018-2026.bin').read_bytes()) == envelope


@pytest.mark.parametrize('change', ['content', 'version'])
def test_document_or_transport_version_change_requires_inspection(source, tmp_path, change):
    doc, envelope, _, _ = source
    if change == 'version': envelope['data']['version'] = 10
    else: envelope['data']['content'] = base64.b64encode(b'changed').decode()
    assert recheck.fetch(doc, tmp_path)['status'] == 'changed'


@pytest.mark.parametrize('failure', ['base64', 'mime', 'status', 'missing_data', 'bad_utf8'])
def test_malformed_official_envelope_never_reports_unchanged(source, tmp_path, failure):
    doc, envelope, _, _ = source
    if failure == 'base64': envelope['data']['content'] = '!'
    elif failure == 'mime': envelope['data']['mimeType'] = 'text/plain'
    elif failure == 'status': envelope['metadata']['FMTY'] = 'ERROR'
    elif failure == 'missing_data': envelope.pop('data')
    else: envelope['data']['content'] = base64.b64encode(b'\xff').decode()
    assert recheck.fetch(doc, tmp_path)['status'] == 'fetch_failed'


def test_unsupported_transport_is_not_requested(source, tmp_path):
    doc, _, _, requests = source
    changed = deepcopy(doc); changed['transport']['url'] = 'https://unrelated.example/'
    assert recheck.fetch(changed, tmp_path)['status'] == 'fetch_failed'
    assert requests == []
