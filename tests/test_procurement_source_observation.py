"""An identical official download must never activate a new legal date range."""
from hashlib import sha256
import base64
import json

import pytest
from research_tools.observe_procurement_sources import observe, report, run, verify


DATA = b'public official text'
SOURCE = {'id': 'official-test', 'url': 'https://dosyalar.kik.gov.tr/test.docx',
          'sha256': sha256(DATA).hexdigest()}


def transport(raw=DATA, status=200, certificate=True, final_url=SOURCE['url']):
    return lambda source: (raw, {'http_status': status, 'certificate_verification': certificate,
                                 'final_url': final_url})


def test_identical_download_is_not_a_temporal_or_legal_approval(tmp_path):
    row, raw = observe(SOURCE, transport())
    assert row['status'] == 'unchanged_bytes' and raw == DATA
    value = run(tmp_path/'new', [SOURCE], transport())
    assert value['unchanged_documents'] == 1
    assert value['temporal_extension_authorized'] is value['change_history_complete'] is False
    assert value['runtime_corpus_modified'] is value['legal_validation'] is False
    assert (tmp_path/'new/official-test.response').read_bytes() == DATA


@pytest.mark.parametrize('raw', [b'<html>Access denied</html>', b'a changed regulation'])
def test_200_error_page_or_changed_bytes_are_not_unchanged_norms(raw):
    row, _ = observe(SOURCE, transport(raw))
    assert row['status'] == 'changed_bytes' and row['document_bytes_match'] is False
    assert report([row])['temporal_extension_authorized'] is False


@pytest.mark.parametrize('kwargs', [{'status': 403}, {'certificate': False},
    {'final_url': 'https://example.invalid/document'}, {'final_url': 'http://dosyalar.kik.gov.tr/document'}])
def test_unverified_response_does_not_receive_a_content_match(kwargs):
    row, raw = observe(SOURCE, transport(**kwargs))
    assert row['status'] == 'unavailable' and row['document_bytes_match'] is None and raw is None


def uyap(version=9, status='SUCCESS'):
    source = {**SOURCE, 'transport': {'version': 9}}
    reply = {'metadata': {'FMTY': status}, 'data': {'mimeType': 'text/html',
        'version': version, 'content': base64.b64encode(DATA).decode()}}
    return source, json.dumps(reply).encode()


def test_uyap_envelope_hash_is_not_the_decoded_document_hash():
    source, raw = uyap()
    row, response = observe(source, transport(raw))
    assert response == raw and row['status'] == 'unchanged_bytes'
    assert row['response_sha256'] != row['document_sha256'] == SOURCE['sha256']


def test_new_publisher_version_requires_review_even_with_identical_text():
    source, raw = uyap(version=10)
    row, _ = observe(source, transport(raw))
    assert row['status'] == 'publisher_version_changed' and row['document_bytes_match']
    assert report([row])['unchanged_documents'] == 0


def test_duplicate_uyap_keys_are_not_interpreted_as_an_official_success():
    source, raw = uyap()
    raw = raw.replace(b'"version": 9', b'"version": 10, "version": 9')
    row, response = observe(source, transport(raw))
    assert row['status'] == 'unavailable' and response == raw


def test_failed_publisher_envelope_is_not_unchanged_text():
    source, raw = uyap(status='ERROR')
    row, _ = observe(source, transport(raw))
    assert row['status'] == 'unavailable'


def test_audit_never_overwrites_prior_evidence(tmp_path):
    target = tmp_path/'prior'
    target.mkdir()
    (target/'report.json').write_text('original', encoding='utf-8')
    with pytest.raises(FileExistsError): run(target, [SOURCE], transport())
    assert (target/'report.json').read_text(encoding='utf-8') == 'original'


@pytest.mark.parametrize('identities', [['../escape'], ['same', 'same']])
def test_unsafe_or_duplicate_source_names_do_not_create_an_audit_folder(tmp_path, identities):
    sources = [{**SOURCE, 'id': identity} for identity in identities]
    with pytest.raises(ValueError, match='source_id'): run(tmp_path/'new', sources, transport())
    assert not (tmp_path/'new').exists()


@pytest.mark.parametrize('mutation', ['response', 'legal_promotion', 'baseline'])
def test_offline_receipt_recomputation_rejects_changed_content_and_legal_claims(tmp_path, mutation):
    target = tmp_path/'new'
    run(target, [SOURCE], transport())
    assert verify(target, [SOURCE])['consistent']
    path = target/'report.json'
    value = json.loads(path.read_bytes())
    if mutation == 'response': (target/'official-test.response').write_bytes(b'a later different document')
    elif mutation == 'legal_promotion': value['temporal_extension_authorized'] = True
    elif mutation == 'baseline': value['sources'][0]['baseline_sha256'] = '0'*64
    path.write_text(json.dumps(value), encoding='utf-8')
    with pytest.raises(ValueError): verify(target, [SOURCE])
