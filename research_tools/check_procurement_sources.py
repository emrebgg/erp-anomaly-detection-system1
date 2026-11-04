"""Fetch pinned official URLs into staging and report changes; never adopt them.

Run: python -m research_tools.check_procurement_sources [--download]
Offline mode checks the packaged corpus. --download rechecks the remote bytes,
using Windows curl/Schannel where available. Changed or failed sources require
inspection; no registry, legal version or application code is overwritten.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import base64
import hashlib
import json
import shutil
import subprocess
import urllib.request

from procurement_legal.corpus import Corpus, MAX_BYTES


def fetch(doc, folder):
    target = folder/(doc['id']+'.bin')
    curl = shutil.which('curl.exe') or shutil.which('curl')
    try:
        transport = doc.get('transport')
        url = doc['url']
        body = None
        if transport:
            if (doc['id'] != 'uyap-5018-2026' or transport['method'] != 'POST'
                    or transport['url'] != 'https://bedesten.adalet.gov.tr/mevzuat/getDocumentContent'):
                raise ValueError('unsupported_source_transport')
            url = transport['url']
            body = json.dumps(transport['body'], ensure_ascii=True).encode('ascii')
        if curl:
            headers = ['-H', 'Content-Type: application/json'] if doc['kind'] == 'json' or body else []
            post = ['--request', 'POST', '--data-binary', body.decode('ascii')] if body else []
            completed = subprocess.run([curl, '--fail', '--location', '--max-time', '25', '--max-filesize', str(MAX_BYTES),
                '--proto', '=https', '--proto-redir', '=https', '--silent', '--show-error', '--output', str(target), *headers, *post, url],
                capture_output=True, timeout=30)
            if completed.returncode:
                return {'id': doc['id'], 'status': 'fetch_failed', 'curl_exit': completed.returncode}
            data = target.read_bytes()
        else:
            request = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json'} if doc['kind'] == 'json' or body else {})
            with urllib.request.urlopen(request, timeout=25) as response:
                data = response.read(MAX_BYTES+1)
            target.write_bytes(data)
        if len(data) > MAX_BYTES:
            return {'id': doc['id'], 'status': 'size_exceeded'}
        observed_transport = {}
        if transport:
            envelope = json.loads(data)
            if envelope['metadata']['FMTY'] != 'SUCCESS' or envelope['data']['mimeType'] != 'text/html':
                raise ValueError('unexpected_source_envelope')
            observed_transport = {'transport_response_sha256': hashlib.sha256(data).hexdigest(),
                                  'observed_transport_version': envelope['data']['version']}
            data = base64.b64decode(envelope['data']['content'], validate=True)
            data.decode('utf-8', errors='strict')
            if len(data) > MAX_BYTES: raise ValueError('decoded_source_size')
            # Preserve the response envelope as fetched and the decoded official
            # document separately; compare the latter to the document pin.
            (folder/(doc['id']+'.decoded.html')).write_bytes(data)
        actual = hashlib.sha256(data).hexdigest()
        unchanged = actual == doc['sha256'] and (not transport or observed_transport['observed_transport_version'] == transport['version'])
        return {'id': doc['id'], 'url': doc['url'], 'status': 'unchanged' if unchanged else 'changed',
                'expected_sha256': doc['sha256'], 'observed_sha256': actual, 'bytes': len(data), **observed_transport}
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return {'id': doc['id'], 'status': 'fetch_failed'}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--download', action='store_true')
    parser.add_argument('--output', type=Path, help='Separate staging directory; never changes the corpus')
    args = parser.parse_args()
    corpus = Corpus(); result = {'packaged': corpus.summary(), 'adopted_changes': False}
    if args.download:
        folder = args.output or Path(__file__).resolve().parents[1]/'output/legal-research/recheck'
        folder.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            result['remote'] = list(pool.map(lambda d: fetch(d, folder), corpus.data['documents'].values()))
        (folder/'report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(any(not d['verified'] for d in result['packaged']['documents']) or
               any(d['status'] != 'unchanged' for d in result.get('remote', [])))


if __name__ == '__main__':
    raise SystemExit(main())
