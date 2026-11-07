"""Observe pinned official downloads without authorizing a legal date extension.

Run: python -m research_tools.observe_procurement_sources OUTPUT_FOLDER
The output is a review artifact; this tool never edits a runtime corpus.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import argparse
import base64
import json
import os
import re
import subprocess

import httpx

MAX_BYTES = 12_000_000
OFFICIAL_HOSTS = {'www.kik.gov.tr', 'dosyalar.kik.gov.tr', 'gib.gov.tr',
                  'mevzuat.adalet.gov.tr', 'bedesten.adalet.gov.tr'}


def official_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or parsed.hostname not in OFFICIAL_HOSTS
            or parsed.username or parsed.password or parsed.port not in (None, 443)):
        raise ValueError('unapproved_official_url')
    return url


def baseline():
    from procurement_legal.corpus import Corpus, CorpusError
    from procurement_contract.sources import verify as contract
    from procurement_budget.sources import verify as budget
    corpus = Corpus()
    if any(not doc['verified'] for doc in corpus.documents.values()):
        raise CorpusError('unverified_baseline_document')
    result = []
    for identity in ('kik-4734', 'kik-dt', 'kik-limit-2026', 'gib-230',
                     'kik-kgt-2026', 'kik-goods', 'uyap-5018-2026'):
        result.append({'id': identity, **corpus.data['documents'][identity]})
    for identity, source, key in (('contract-4735', contract(), 'kik-4735'),
                                  ('budget-62i', budget(), 'teblig')):
        result.append({'id': identity, **source['documents'][key]})
    return result


def native_download(source, request_url):
    """Windows Schannel fallback; certificate checking stays enabled."""
    with TemporaryDirectory(prefix='official-source-') as directory:
        target = Path(directory)/'response'
        command = ['curl.exe', '--disable', '--silent', '--show-error', '--fail',
                   '--proto', '=https', '--connect-timeout', '10', '--max-time', '40',
                   '--max-filesize', str(MAX_BYTES), '--output', str(target), '--write-out', '%{json}']
        transport = source.get('transport')
        if transport:
            command += ['-H', 'Content-Type: application/json', '--data', json.dumps(transport['body'])]
        command.append(request_url)
        run = subprocess.run(command, capture_output=True, timeout=45)
        if run.returncode:
            raise OSError('native_https_failed_'+str(run.returncode))
        metadata = json.loads(run.stdout)
        if metadata['http_code'] != 200 or metadata['ssl_verify_result'] != 0:
            raise ValueError('native_http_or_certificate_failed')
        official_url(metadata['url_effective'])
        if not target.is_file() or target.stat().st_size > MAX_BYTES:
            raise ValueError('response_size')
        return target.read_bytes(), {'transport': 'curl_schannel', 'http_status': 200,
                                    'certificate_verification': True, 'final_url': metadata['url_effective']}


def download(source):
    official_url(source['url'])
    transport = source.get('transport')
    request_url = official_url(transport['url'] if transport else source['url'])
    try:
        with httpx.Client(timeout=httpx.Timeout(35, connect=12), trust_env=False,
                          follow_redirects=False, headers={'User-Agent': 'ProcurementEvidenceAudit/1.0'}) as client:
            kwargs = {'json': transport['body']} if transport else {}
            with client.stream('POST' if transport else 'GET', request_url, **kwargs) as response:
                if response.status_code != 200:
                    raise ValueError('unexpected_http_status_'+str(response.status_code))
                chunks, size = [], 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ValueError('response_size')
                    chunks.append(chunk)
                return b''.join(chunks), {'transport': 'httpx', 'http_status': 200,
                    'certificate_verification': True, 'final_url': str(response.url)}
    except httpx.ConnectError:
        if os.name != 'nt':
            raise
        return native_download(source, request_url)


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_response_key')
        result[key] = value
    return result


def observe(source, fetcher=download):
    captured_response = None
    row = {'id': source['id'], 'url': source['url'], 'baseline_sha256': source['sha256'],
           'observed_at': datetime.now(timezone.utc).isoformat(), 'status': 'unavailable',
           'document_sha256': None, 'response_sha256': None, 'document_bytes_match': None,
           'legal_validation': False, 'temporal_extension_authorized': False}
    try:
        if not re.fullmatch('[a-z][a-z0-9-]{0,79}', source['id']):
            raise ValueError('source_id')
        official_url(source['url'])
        raw, metadata = fetcher(source)
        if metadata.get('http_status') != 200 or metadata.get('certificate_verification') is not True:
            raise ValueError('unverified_transport')
        official_url(metadata['final_url'])
        if type(raw) is not bytes or len(raw) > MAX_BYTES:
            raise ValueError('response_size')
        row.update(transport=metadata, response_sha256=sha256(raw).hexdigest())
        captured_response = raw
        document = raw
        if source.get('transport'):
            payload = json.loads(raw, object_pairs_hook=unique)
            if payload['metadata']['FMTY'] != 'SUCCESS' or payload['data']['mimeType'] != 'text/html':
                raise ValueError('unexpected_document_response')
            version = payload['data']['version']
            if type(version) is not int:
                raise ValueError('response_version')
            row['publisher_version'] = version
            document = base64.b64decode(payload['data']['content'], validate=True)
            if len(document) > MAX_BYTES:
                raise ValueError('document_size')
            if version != source['transport']['version']:
                row['status'] = 'publisher_version_changed'
        row.update(document_sha256=sha256(document).hexdigest(), bytes=len(document),
                   document_bytes_match=sha256(document).hexdigest() == source['sha256'])
        if row['status'] != 'publisher_version_changed':
            row['status'] = 'unchanged_bytes' if row['document_bytes_match'] else 'changed_bytes'
        return row, raw
    except (OSError, ValueError, KeyError, TypeError, httpx.HTTPError, subprocess.SubprocessError) as exc:
        row['error'] = type(exc).__name__+': '+str(exc)[:200]
        return row, captured_response


def report(rows):
    return {'format': 'procurement_source_observation_v1', 'observed_on': str(date.today()),
        'sources': rows, 'unchanged_documents': sum(r['status'] == 'unchanged_bytes' for r in rows),
        'legal_validation': False, 'source_origin_cryptographically_authenticated': False,
        'change_history_complete': False, 'temporal_extension_authorized': False,
        'runtime_corpus_modified': False,
        'review_requirement': 'Byte equality is an observation, not proof of legal continuity. Check official amendment/publication history and scope before preparing a new pinned corpus.'}


def run(folder, sources=None, fetcher=download):
    sources = baseline() if sources is None else sources
    identities = [source['id'] for source in sources]
    if (not identities or len(set(identities)) != len(identities)
            or any(not re.fullmatch('[a-z][a-z0-9-]{0,79}', identity) for identity in identities)):
        raise ValueError('source_id')
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    rows = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(observe, source, fetcher) for source in sources]):
            row, raw = future.result()
            if raw is not None:
                (folder/(row['id']+'.response')).write_bytes(raw)
            rows.append(row)
            (folder/'report.json').write_text(json.dumps(report(sorted(rows, key=lambda r: r['id'])),
                ensure_ascii=False, indent=2), encoding='utf-8')
    return report(sorted(rows, key=lambda r: r['id']))


def verify(folder, sources=None):
    """Recompute receipt consistency offline; does not authenticate the publisher."""
    folder = Path(folder).resolve()
    value = json.loads((folder/'report.json').read_bytes(), object_pairs_hook=unique)
    sources = baseline() if sources is None else sources
    expected = {source['id']: source for source in sources}
    rows = value.get('sources')
    if (type(rows) is not list or [row.get('id') for row in rows] != sorted(expected)
            or date.fromisoformat(value['observed_on']) > date.today()):
        raise ValueError('observation_sources_or_date')
    for row in rows:
        source = expected[row['id']]
        if row['url'] != source['url'] or row['baseline_sha256'] != source['sha256']:
            raise ValueError('observation_baseline')
        stamp = datetime.fromisoformat(row['observed_at'])
        if stamp.tzinfo is None or stamp > datetime.now(timezone.utc):
            raise ValueError('observation_timestamp')
        path = folder/(row['id']+'.response')
        if path.is_file():
            if path.stat().st_size > MAX_BYTES:
                raise ValueError('response_size')
            raw = path.read_bytes()
            computed, _ = observe(source, lambda ignored: (raw, row['transport']))
            if {k: v for k, v in computed.items() if k != 'observed_at'} != {k: v for k, v in row.items() if k != 'observed_at'}:
                raise ValueError('observation_response_changed')
        elif (row['status'] != 'unavailable' or row['response_sha256'] is not None
                or row['document_sha256'] is not None or row['document_bytes_match'] is not None
                or row['legal_validation'] is not False or row['temporal_extension_authorized'] is not False):
            raise ValueError('observation_response_missing')
    recomputed = report(rows)
    if {k: v for k, v in value.items() if k != 'observed_on'} != {k: v for k, v in recomputed.items() if k != 'observed_on'}:
        raise ValueError('observation_report_changed')
    return {'consistent': True, 'sources': len(rows), 'unchanged_documents': recomputed['unchanged_documents'],
            'legal_validation': False, 'temporal_extension_authorized': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--verify', action='store_true', help='Check an existing receipt offline; no source requests')
    args = parser.parse_args()
    if args.verify:
        result = verify(args.folder)
    else:
        value = run(args.folder)
        result = {'sources': len(value['sources']), 'unchanged_documents': value['unchanged_documents'],
                  'temporal_extension_authorized': False}
    print(json.dumps(result, ensure_ascii=False))
