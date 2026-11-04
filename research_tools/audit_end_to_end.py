"""Live HTTP acceptance checks against an isolated local instance; synthetic only."""
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path
import httpx
from payables_system2.protocol import digest


def run(base, fixtures, output, source):
    output.mkdir(parents=True, exist_ok=False)
    checks = []
    def verify(name, ok, detail=None):
        checks.append({'name': name, 'passed': bool(ok), 'detail': detail})
        if not ok: raise AssertionError(name)
    def write(name, value):
        (output / (name + '.json')).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    write('plan', {'scope': 'Live HTTP workflow and source/evidence boundaries', 'synthetic_only': True,
                   'expert_legal_labels': False, 'independent_test_set': False,
                   'manual_arithmetic': {'quantity': '30 > 24', 'price': '17.10 > 15.25', 'normal_total': '24 * 15.25 = 366.00'}})
    try:
        with httpx.Client(base_url=base, trust_env=False, timeout=30) as c:
            def review(path, data, name):
                r = c.post(path, json=data); verify(name + ':http', r.status_code == 200, r.status_code)
                value = r.json(); write(name, value)
                verify(name + ':no_legal_verdict', value['legal_validation'] is False and value['confirmed_violation_count'] is None)
                return value
            def status(value, key, extension=None):
                rows = value[extension]['checks'] if extension else value['controls']
                return [r['status'] for r in rows if r.get('control', r.get('id')) == key]

            profile = c.get('/api/client-profile').json()
            verify('isolated_instance', profile['app_version'] == '1.4.2')
            fresh = json.loads((fixtures / 'fresh-line-anomalies.json').read_text(encoding='utf-8'))
            value = review('/api/procurement-legal/review', fresh, 'fresh_anomalies')
            verify('three_manual_anomalies', {f['control'] for f in value['findings']} == {'line_price', 'line_quantity', 'line_acceptance'})
            verify('no_forced_law_on_price_quantity', all(not f['legal_references'] for f in value['findings'] if f['control'] in ('line_price', 'line_quantity')))
            verify('fact_records_resolve', all(set(f['evidence_ids']) <= {r['id'] for r in value['evidence']} for f in value['facts']))
            normalized = json.loads((fixtures / 'fresh-line-consistent.json').read_text(encoding='utf-8'))
            normal = review('/api/procurement-legal/review', normalized, 'fresh_normal')
            verify('normal_counterexample', not normal['findings'])
            incomplete = deepcopy(fresh); incomplete.update(receipts=[], receipt_lines=[], receipts_complete=False, receipt_lines_complete=False)
            missing = review('/api/procurement-legal/review', incomplete, 'incomplete_receipts')
            verify('missing_receipts_abstain', status(missing, 'line_acceptance') == ['insufficient_evidence'])
            private = deepcopy(fresh); private['context'].update(institution_type='private_hospital', procurement_scope='exempt', budget_scope='exempt', acceptance_scope='exempt')
            scoped = review('/api/procurement-legal/review', private, 'private_scope')
            verify('private_scope_not_promoted', not any(e['state'] == 'conditional_concern' for e in scoped['legal_reasoning']['entries']))
            verify('5018_unverified', next(s for s in value['sources'] if s['id'] == 'TR-5018-33')['temporal_validation'] is False)

            items = c.get('/api/procurement-legal/examples').json()['items']
            approval = deepcopy(next(i['payload'] for i in items if i['id'] == 'approval_sequence'))
            r = review('/api/procurement-legal/review', approval, 'approval_order')
            verify('approval_has_permitted_norm', any(e['state'] == 'conditional_concern' for e in r['legal_reasoning']['entries']))
            medical = deepcopy(next(i['payload'] for i in items if i['id'] == 'medical_22f_review'))
            r = review('/api/procurement-legal/review', medical, 'medical_22f')
            verify('medical_basis_signal', status(r, 'medical_22f_basis') == ['review_candidate'])
            template = c.get('/api/procurement-legal/templates/example')
            uploaded = c.post('/api/procurement-legal/import-preview', files={'file': ('standard.xlsx', template.content, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')})
            verify('standard_excel_preview', uploaded.status_code == 200 and uploaded.json()['llm_called'] is False)
            for name in ('missing-states.json', 'invalid.json'):
                bad = c.post('/api/procurement-legal/import-preview', files={'file': (name, (fixtures / name).read_bytes(), 'application/json')})
                verify(name + ':rejected', bad.status_code == 422)
            verify('cross_origin_write_blocked', c.post('/api/procurement-legal/review', json=fresh, headers={'Origin': 'https://unrelated.example'}).status_code == 403)
            verify('wrong_expected_analysis_rejected', c.post('/api/operator/cases', json={'session_id': value['review_session_id'], 'expected_analysis_sha256': 'f' * 64, 'title': 'Do not save'}).status_code == 409)

            tender = c.get('/api/operator/tenders/example').json()
            r = review('/api/operator/tenders/review', tender, 'tender_early_signature')
            verify('tender_early_signature', status(r, 'standstill', 'tender_review') == ['review_candidate'])
            long = deepcopy(tender); long['tenders'][0]['contract_date'] = '2026-10-25'
            r = review('/api/operator/tenders/review', long, 'tender_long_interval')
            verify('tender_long_interval_counterexample', status(r, 'standstill', 'tender_review') == ['no_signal'])
            incomplete = deepcopy(tender); incomplete['tenders'][0]['notifications_complete'] = False
            r = review('/api/operator/tenders/review', incomplete, 'tender_incomplete')
            verify('tender_incomplete_abstains', status(r, 'standstill', 'tender_review') == ['insufficient_evidence'])
            contract = c.get('/api/operator/contracts/example').json()
            r = review('/api/operator/contracts/review', contract, 'contract_22_percent')
            verify('contract_cumulative_22_percent', status(r, 'increase_limit', 'contract_review') == ['review_candidate'])
            boundary = deepcopy(contract); boundary['contracts'][0]['increases'][1]['amount'] = '80000.00'
            r = review('/api/operator/contracts/review', boundary, 'contract_20_percent')
            verify('contract_exact_20_percent', status(r, 'increase_limit', 'contract_review') == ['no_signal'])
            excluded = deepcopy(contract); excluded['contracts'][0]['special_regime'] = 'present'
            r = review('/api/operator/contracts/review', excluded, 'contract_special_regime')
            verify('contract_special_regime_excluded', all(x['status'] == 'excluded' for x in r['contract_review']['checks']))
            for kind in ('balanced', 'overallocated', 'wrong_payee'):
                data = c.get('/api/operator/payments/example?kind=' + kind).json()
                r = review('/api/operator/payments/review', data, 'payment_' + kind)
                control = 'allocation_parties' if kind == 'wrong_payee' else 'allocation_amount'
                verify('payment_' + kind + ':expected', status(r, control, 'payment_review') == ['no_signal' if kind == 'balanced' else 'review_candidate'])
                verify('payment_' + kind + ':source_gap', r['payment_review']['source_promotion_allowed'] is False)
            if source:
                with httpx.Client(base_url=source, trust_env=False, timeout=30) as sc: raw = sc.get('/api/operator/backup').content
                original = json.loads(gzip.decompress(raw))
                for kind in ('input', 'fact', 'claim'):
                    changed = deepcopy(original); row = changed['cases'][0]['case']; snapshot = json.loads(row['snapshot'])
                    if kind == 'input': snapshot['input']['invoices'][0]['amount'] = '12345.67'
                    elif kind == 'fact': snapshot['result']['facts'][0]['value'] = '99'
                    else: snapshot['result']['explanation']['claims'][0]['statement'] = 'Kesin mevzuat ihlali doğrulandı.'
                    row['snapshot'] = json.dumps(snapshot); row['snapshot_sha256'] = digest(snapshot)
                    bad = c.post('/api/operator/backup/preview', files={'file': ('changed.gz', gzip.compress(json.dumps(changed).encode()), 'application/gzip')})
                    verify('tampered_' + kind + '_rejected', bad.status_code == 422)
    finally:
        write('report', {'passed': bool(checks) and all(x['passed'] for x in checks), 'checks': checks,
                         'synthetic_only': True, 'legal_validation': False, 'expert_legal_labels': False})
    print(json.dumps({'passed': True, 'checks': len(checks), 'output': str(output)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--base-url', required=True); parser.add_argument('--source-url')
    parser.add_argument('--fixtures', type=Path, required=True); parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(); run(args.base_url, args.fixtures, args.output, args.source_url)
