"""Capture current official bytes separately; never extend corpus dates implicitly."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlparse

import httpx
from procurement_legal.corpus import Corpus, MAX_BYTES

CURRENT_DOCUMENTS = ('kik-4734', 'kik-dt', 'kik-goods', 'gib-230', 'uyap-5018-2026', 'kik-limit-2026')
HOSTS = {'www.kik.gov.tr', 'dosyalar.kik.gov.tr', 'gib.gov.tr', 'www.gib.gov.tr', 'bedesten.adalet.gov.tr'}


def capture(identity, corpus, destination, client_factory=httpx.Client, transport_mode='httpx'):
    doc = deepcopy(corpus.data['documents'][identity]); transport = doc.get('transport', {})
    url = transport.get('url', doc['url']); method = transport.get('method', 'GET')
    started = datetime.now(timezone.utc).isoformat()
    receipt = {'document_id': identity, 'source_url': doc['url'], 'request_url': url, 'method': method,
        'started_at': started, 'old_sha256': doc['sha256'], 'transport': transport_mode, 'status': 'failed', 'error': None}
    try:
        if urlparse(url).scheme != 'https' or urlparse(url).hostname not in HOSTS: raise ValueError('untrusted_source_url')
        response_file = identity + '.response'
        if transport_mode == 'windows-curl':
            if os.name != 'nt': raise ValueError('windows_transport_requires_windows')
            command = ['curl.exe', '--proto', '=https', '--tlsv1.2', '--max-time', '25', '--max-filesize', str(MAX_BYTES),
                '--max-redirs', '0', '--silent', '--show-error', '--fail-with-body', '--user-agent', 'ProcurementEvidenceAudit/1.0',
                '--output', str(destination / response_file), '--write-out', '%{json}', '--request', method]
            body = None
            if method == 'POST':
                command += ['--header', 'Content-Type: application/json', '--data-binary', '@-']
                body = json.dumps(transport['body']).encode()
            process = subprocess.run(command + [url], input=body, capture_output=True, timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW)
            metadata = json.loads(process.stdout) if process.stdout else {}
            receipt.update(http_status=metadata.get('response_code'), content_type=metadata.get('content_type'),
                final_url=metadata.get('url_effective'), tls_verification=metadata.get('ssl_verify_result'))
            if process.returncode or metadata.get('response_code') != 200 or metadata.get('ssl_verify_result') != 0:
                raise ValueError('official_fetch_failed: ' + process.stderr.decode('utf8', errors='replace')[:300])
            raw = (destination / response_file).read_bytes()
            if len(raw) > MAX_BYTES: raise ValueError('official_response_too_large')
        elif transport_mode == 'httpx':
            with client_factory(timeout=25, follow_redirects=False, headers={'User-Agent': 'ProcurementEvidenceAudit/1.0'}) as client:
                options = {'json': transport['body']} if method == 'POST' else {}
                with client.stream(method, url, **options) as response:
                    receipt.update(http_status=response.status_code, content_type=response.headers.get('content-type'))
                    response.raise_for_status(); chunks = []; size = 0
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > MAX_BYTES: raise ValueError('official_response_too_large')
                        chunks.append(chunk)
                    raw = b''.join(chunks)
        else: raise ValueError('unsupported_transport')
        (destination / response_file).write_bytes(raw)
        receipt.update(response_file=response_file, response_sha256=sha256(raw).hexdigest(), response_bytes=len(raw))
        if identity == 'uyap-5018-2026':
            obj = json.loads(raw)
            if obj['metadata']['FMTY'] != 'SUCCESS' or obj['data']['mimeType'] != 'text/html' or type(obj['data']['version']) is not int:
                raise ValueError('unexpected_official_document_response')
            receipt['transport_version'] = obj['data']['version']
            raw = base64.b64decode(obj['data']['content'], validate=True)
            if len(raw) > MAX_BYTES: raise ValueError('official_document_too_large')
        filename = identity + '.document'; (destination / filename).write_bytes(raw)
        checksum = sha256(raw).hexdigest()
        probe = object.__new__(Corpus); probe.root = destination.resolve()
        runtime = probe._document(doc | {'file': filename, 'compression': None, 'sha256': checksum, 'bytes': len(raw)})
        if not runtime['verified']: raise ValueError('official_document_parse_failed: ' + str(runtime['error']))
        probe.documents = {identity: runtime}
        excerpts = [x for x in corpus.data['excerpts'].values() if x['document_id'] == identity]
        checked = [probe._excerpt(x) for x in excerpts]
        receipt.update(status='observed', file=filename, sha256=checksum, bytes=len(raw),
            byte_identical=checksum == doc['sha256'], selected_excerpts=len(checked),
            matched_excerpt_ids=[x['id'] for x in checked if x['verified']],
            unmatched_excerpt_ids=[x['id'] for x in checked if not x['verified']])
    except (httpx.HTTPError, ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as exc:
        receipt['error'] = str(exc)[:600]
    receipt['completed_at'] = datetime.now(timezone.utc).isoformat()
    return receipt


def observe(destination, identities=CURRENT_DOCUMENTS, client_factory=httpx.Client, transport_mode='httpx'):
    destination = destination.resolve()
    root = Path(__file__).resolve().parents[1]
    if not destination.is_relative_to(root / 'output'): raise ValueError('observation_destination_must_be_in_output')
    if len(set(identities)) != len(identities) or not identities or any(x not in CURRENT_DOCUMENTS for x in identities): raise ValueError('unsupported_document_selection')
    corpus = Corpus(); destination.mkdir(parents=True, exist_ok=False)
    with ThreadPoolExecutor(max_workers=3) as pool:
        receipts = list(pool.map(lambda identity: capture(identity, corpus, destination, client_factory, transport_mode), identities))
    report = {'format': 'procurement_source_observation_v1', 'previous_registry_sha256': corpus.registry_sha256,
        'created_at': datetime.now(timezone.utc).isoformat(), 'receipts': receipts,
        'corpus_modified': False, 'observation_dates_extended': False, 'legal_validation': False}
    (destination / 'observations.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('destination', type=Path); parser.add_argument('--document', action='append', choices=CURRENT_DOCUMENTS)
    parser.add_argument('--transport', choices=['httpx','windows-curl'], default='httpx')
    args = parser.parse_args(); report = observe(args.destination, args.document or CURRENT_DOCUMENTS, transport_mode=args.transport)
    print(json.dumps({'folder': str(args.destination), 'receipts': [{k: r.get(k) for k in ('document_id','status','byte_identical','unmatched_excerpt_ids','error')} for r in report['receipts']]}, ensure_ascii=False))
