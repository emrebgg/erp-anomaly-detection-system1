"""Predeclare a bounded local-model smoke run; retain every result and failure."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time

from fastapi.testclient import TestClient
from payables_system2.protocol import digest
from procurement_desktop.app import create_app
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_rag.rationales import MODEL, policy_hash


CASES = [('approval_sequence', 'approval_research_sequence'), ('medical_22f_review', 'medical_22f_basis'),
         ('public_signals', 'invoice_repeat'), ('public_signals', 'payment_repeat'),
         ('incomplete', 'payment_repeat'), ('line_signals', 'line_price')]


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def run(folder):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    scenarios = {e['id']: e['payload'] for e in examples()['items']}
    plan = {'created_at': datetime.now(timezone.utc).isoformat(), 'cases': CASES, 'model': MODEL,
            'policy_sha256': policy_hash(), 'attempts_per_case': 1, 'automatic_retry': False,
            'scope': 'Seen synthetic development examples; transport, citations and persistence smoke, not legal/semantic accuracy.',
            'legal_validation': False, 'semantic_validation': False}
    frozen = folder/'policy'; frozen.mkdir()
    for name in ('rationales.py', 'retrieval.py', '__init__.py'):
        (frozen/name).write_bytes((Path(__file__).resolve().parents[1]/'procurement_rag'/name).read_bytes())
    (frozen/'live_probe.py').write_bytes(Path(__file__).read_bytes())
    plan['frozen_files'] = {p.name: sha256(p.read_bytes()).hexdigest() for p in frozen.iterdir()}
    plan['plan_sha256'] = digest(plan)
    write(folder/'plan.json', plan)
    rows = []
    with TestClient(create_app(folder=folder/'source-store')) as client:
        for index, (name, control) in enumerate(CASES, 1):
            body = ReviewRequest.model_validate(scenarios[name]).model_dump(mode='json')
            response = client.post('/api/procurement-legal/review', json=body)
            response.raise_for_status()
            initial = response.json()
            finding = next(f for f in initial['findings'] if f['control'] == control)
            request = {'session_id': initial['review_session_id'], 'expected_analysis_sha256': initial['analysis_sha256'], 'finding_id': finding['id']}
            started = time.monotonic()
            response = client.post('/api/operator/rag-rationales', json=request)
            elapsed = round(time.monotonic()-started, 4)
            record = {'case': name, 'control': control, 'request': request, 'http_status': response.status_code,
                      'response': response.json(), 'elapsed_seconds': elapsed}
            write(folder/f'{index:02d}-receipt.json', record)
            response.raise_for_status()
            current = response.json(); bundle = current['rag_rationales']; attempt = bundle['attempts'][-1]
            save = {'session_id': current['review_session_id'], 'expected_analysis_sha256': current['analysis_sha256'],
                    'expected_rag_rationales_sha256': bundle['bundle_sha256'], 'title': f'SYNTHETIC RAG {index} {name}'}
            saved = client.post('/api/operator/cases', json=save); saved.raise_for_status()
            cid = saved.json()['case']['id']
            opened = client.get('/api/operator/cases/'+cid); opened.raise_for_status()
            if opened.json()['snapshot']['result']['rag_rationales'] != bundle:
                raise ValueError('saved_rag_changed')
            report = client.get('/api/operator/cases/'+cid+'/report'); report.raise_for_status()
            (folder/f'{index:02d}-report.html').write_text(report.text, encoding='utf8')
            row = {'case': name, 'control': control, 'status': attempt['status'], 'failure_code': attempt['failure_code'],
                   'model_calls': attempt['attempts'], 'source_ids': [s['source_id'] for s in attempt['packet'].get('sources',[])],
                   'case_id': cid, 'saved_and_reported': True, 'seconds': elapsed}
            rows.append(row); print(json.dumps(row, ensure_ascii=False), flush=True)
        backup = client.get('/api/operator/backup'); backup.raise_for_status()
        (folder/'backup.json.gz').write_bytes(backup.content)
    with TestClient(create_app(folder=folder/'restored-store')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file': ('backup.json.gz', backup.content, 'application/gzip')})
        preview.raise_for_status()
        restored = client.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']}); restored.raise_for_status()
        for row in rows:
            opened = client.get('/api/operator/cases/'+row['case_id']); opened.raise_for_status()
            expected = next(x for x in rows if x['case_id'] == row['case_id'])
            if opened.json()['snapshot']['result']['rag_rationales']['attempts'][-1]['status'] != expected['status']:
                raise ValueError('restored_rag_changed')
    summary = {'plan_sha256': plan['plan_sha256'], 'policy_sha256': policy_hash(), 'cases': rows,
               'backup_restore_passed': True, 'legal_validation': False, 'semantic_validation': False}
    write(folder/'summary.json', summary)
    manifest = {p.relative_to(folder).as_posix(): sha256(p.read_bytes()).hexdigest()
                for p in [*[p for p in folder.iterdir() if p.is_file()], *frozen.iterdir()]}
    write(folder/'manifest.json', manifest)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('folder', type=Path)
    print(json.dumps(run(parser.parse_args().folder), ensure_ascii=False))
