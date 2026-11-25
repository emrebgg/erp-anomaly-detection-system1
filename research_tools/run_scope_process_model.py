"""Actual isolated process finding -> scoped RAG -> local model -> saved receipt."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse

import requests


def run(base, storage, saved_case, output, resume=None):
    address = urlparse(base)
    if address.hostname not in ('127.0.0.1', 'localhost') or address.port not in (8788, 8791):
        raise ValueError('Use the explicitly isolated local application')
    session = requests.Session(); session.trust_env = False
    def get(path):
        response = session.get(base + path, timeout=60); response.raise_for_status()
        return response.json()
    def post(path, body):
        response = session.post(base + path, json=body, headers={'Origin': base}, timeout=300)
        response.raise_for_status(); return response.json()
    assert Path(get('/api/operator/health')['storage_path']).resolve() == storage.resolve()
    output.mkdir(parents=True, exist_ok=resume is not None)
    original = json.loads(saved_case.read_text(encoding='utf-8'))['snapshot']
    if resume is not None:
        result = json.loads(resume.read_text(encoding='utf-8'))
        assert result['process_review']['input'] == original['result']['process_review']['input']
    else:
        result = post('/api/procurement-legal/review', original['input'])
        result = post('/api/operator/process-review', {**original['result']['process_review']['input'],
            'session_id': result['review_session_id'], 'expected_analysis_sha256': result['analysis_sha256']})
    process_before = result['process_review']; findings_before = result['findings']
    checks = []
    for finding in process_before['findings']:
        current = result.get('process_rag_rationales')
        attempt = next((a for a in (current or {}).get('attempts', []) if a['finding_id'] == finding['id']), None)
        if attempt is None:
            result = post('/api/operator/process-rag-rationales', {
                'session_id': result['review_session_id'], 'expected_analysis_sha256': result['analysis_sha256'],
                'expected_process_sha256': process_before['review_sha256'],
                'expected_process_rag_sha256': current['bundle_sha256'] if current else None,
                'finding_id': finding['id'], 'profile': 'standard'})
            attempt = result['process_rag_rationales']['attempts'][-1]
            (output / (finding['origin'] + '-result.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        assert attempt['status'] == 'llm_draft', attempt.get('failure_code')
        assert attempt['attempts'] == 1 and attempt['response']['done'] is True
        assert sha256(attempt['raw_reply'].encode()).hexdigest() == attempt['reply_sha256']
        assert result['process_review'] == process_before and result['findings'] == findings_before
        checks.append({'finding_id': finding['id'], 'origin': finding['origin'],
                       'reasoning_mode': attempt['packet']['reasoning_mode'],
                       'retrieved_sources': len(attempt['packet']['sources']),
                       'status': attempt['status'], 'attempts': attempt['attempts']})
        print(finding['origin'], attempt['status'], flush=True)
    saved = post('/api/operator/cases', {'session_id': result['review_session_id'],
        'expected_analysis_sha256': result['analysis_sha256'], 'expected_process_sha256': process_before['review_sha256'],
        'expected_process_rag_sha256': result['process_rag_rationales']['bundle_sha256'],
        'title': 'SYNTHETIC current scope process explanations'})['case']
    reopened = get('/api/operator/cases/' + saved['id'])
    assert reopened['snapshot']['result']['process_rag_rationales'] == result['process_rag_rationales']
    (output / 'saved-case.json').write_text(json.dumps(reopened, ensure_ascii=False, indent=2), encoding='utf-8')
    summary = {'checks': checks, 'saved_case_id': saved['id'], 'process_and_main_findings_unchanged': True,
               'saved_entire_receipts_identical': True, 'independent_semantic_validation': False, 'legal_validation': False}
    (output / 'acceptance.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', required=True); parser.add_argument('--storage', type=Path, required=True)
    parser.add_argument('--saved-case', type=Path, required=True); parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--resume', type=Path)
    args = parser.parse_args(); print(json.dumps(run(args.base.rstrip('/'), args.storage, args.saved_case, args.output, args.resume)))
