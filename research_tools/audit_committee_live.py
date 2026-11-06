"""Two real local source-bound drafts in an isolated store; no user-store writes.

This is an integration receipt, not independent legal or anomaly accuracy.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from fastapi.testclient import TestClient

from procurement_desktop.app import create_app
from procurement_legal.examples import examples
from procurement_desktop.validation import validate_snapshot


def run(folder, *, appointment_before_notice=False, method='open'):
    if method not in ('open', 'restricted', 'negotiated'):
        raise ValueError('committee_audit_unknown_method')
    folder = Path(folder).resolve()
    if folder.exists():
        raise ValueError('committee_audit_requires_fresh_directory')
    folder.mkdir(parents=True)
    def write(name, value):
        (folder / name).write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode())
    payload = deepcopy(next(e['payload'] for e in examples()['items'] if e['id'] == 'committee_signals'))
    payload['orders'][0]['method'] = method
    if method != 'open':
        from procurement_legal.imports import ENUM_LABELS
        payload['context']['acceptance_scope_reference'] = 'DEMO: ' + ENUM_LABELS['method'][method] + ' sonucu mal alımı sözleşmesi'
    if appointment_before_notice:
        payload['receipts'][0]['committee_appointment_date'] = '2026-09-10'
    write('input.json', payload)
    summary = {'legal_accuracy_evaluated': False, 'real_institution_data': False,
               'user_store_written': False, 'attempts': [], 'mixed_backup_restored': False,
               'appointment_before_notice_requested': appointment_before_notice, 'method': method}
    with TestClient(create_app(folder=folder / 'source-store')) as client:
        review = client.post('/api/procurement-legal/review', json=payload)
        if review.status_code != 200:
            raise ValueError('committee_live_review_failed')
        result = review.json();write('review-before.json', result)
        entries = [e for e in result['legal_reasoning']['entries'] if e['control'].startswith('goods_committee_')]
        if len(entries) != 2 or any(e['state'] != 'conditional_concern' for e in entries):
            raise ValueError('committee_live_eligible_entries')
        for index, entry in enumerate(entries, 1):
            argument = next(a for a in entry['arguments'] if a['state'] == 'conditional_concern')
            request = {'session_id': result['review_session_id'], 'expected_analysis_sha256': result['analysis_sha256'],
                'expected_model_rationales_sha256': result.get('model_rationales', {}).get('bundle_sha256'),
                'section': 'main', 'finding_id': entry['finding_id'], 'argument_id': argument['id']}
            write(f'{index}-api-request.json', request)
            started = perf_counter(); response = client.post('/api/operator/model-rationales', json=request)
            elapsed = perf_counter() - started
            write(f'{index}-api-response.json', response.json())
            if response.status_code != 200:
                summary['attempts'].append({'control': entry['control'], 'http_status': response.status_code, 'seconds': elapsed})
                write('summary.json', summary)
                raise ValueError('committee_live_draft_api_failed')
            result = response.json();attempt = result['model_rationales']['attempts'][-1]
            write(f'{index}-draft-attempt.json', attempt)
            summary['attempts'].append({'control': entry['control'], 'source_id': argument['source_id'],
                'mode': attempt['mode'], 'failure_code': attempt.get('failure_code'), 'seconds': elapsed,
                'request_recorded': bool(attempt.get('request')), 'reply_recorded': bool(attempt.get('raw_reply')),
                'semantic_validation': False, 'legal_validation': False})
            write('summary.json', summary)
        save = client.post('/api/operator/cases', json={'session_id': result['review_session_id'],
            'expected_analysis_sha256': result['analysis_sha256'],
            'expected_model_rationales_sha256': result['model_rationales']['bundle_sha256'],
            'title': 'SYNTHETIC real local committee draft integration'})
        if save.status_code != 200:
            raise ValueError('committee_live_save_failed')
        case = save.json()['case'];write('saved-case.json', case);validate_snapshot(case['snapshot'])
        report = client.get('/api/operator/cases/' + case['id'] + '/report')
        if report.status_code != 200:
            raise ValueError('committee_live_report_failed')
        (folder / 'report.html').write_bytes(report.content)
        backup = client.get('/api/operator/backup').content;(folder / 'backup.gz').write_bytes(backup)
    with TestClient(create_app(folder=folder / 'restore-store')) as client:
        response = client.post('/api/operator/backup/preview', files={'file': ('committee.gz', backup, 'application/gzip')})
        if response.status_code != 200:
            raise ValueError('committee_live_preview_failed')
        response = client.post('/api/operator/backup/restore', json={'preview_id': response.json()['preview_id']})
        if response.status_code != 200 or response.json()['added'] != 1:
            raise ValueError('committee_live_restore_failed')
        restored = client.get('/api/operator/cases/' + case['id']).json()
        if restored['snapshot'] != case['snapshot']:
            raise ValueError('committee_live_restored_snapshot_changed')
    summary.update(mixed_backup_restored=False, single_current_backup_restored=True,
        report_sha256=sha256(report.content).hexdigest(), snapshot_validated=True,
        both_drafts_accepted=all(a.get('mode') == 'llm_draft' for a in summary['attempts']))
    write('summary.json', summary)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser();parser.add_argument('folder', type=Path)
    parser.add_argument('--appointment-before-notice', action='store_true')
    parser.add_argument('--method', choices=('open', 'restricted', 'negotiated'), default='open')
    args = parser.parse_args()
    print(json.dumps(run(args.folder, appointment_before_notice=args.appointment_before_notice, method=args.method)))
