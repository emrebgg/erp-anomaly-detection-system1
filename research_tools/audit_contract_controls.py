"""Developer-controlled acceptance cases; never an expert/legal accuracy benchmark."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from payables_system2.protocol import digest
from procurement_contract.core import assemble, validate_review
from procurement_contract.examples import example
from procurement_contract.sources import verify

OUT = Path(__file__).resolve().parents[1] / 'docs/research/2026-11-03/contract-controls-v1'


def cases():
    rows = []
    def add(name, data, control, expected):
        rows.append({'id': name, 'input': deepcopy(data), 'control': control, 'expected_status': expected})
    for amount, expected in [('0.01', 'no_signal'), ('1.00', 'no_signal'), ('79999.99', 'no_signal'),
                             ('80000.00', 'no_signal'), ('80000.01', 'review_candidate'), ('100000.00', 'review_candidate'),
                             ('200000.00', 'review_candidate')]:
        for complete in (True, False):
            d = example(); d['contracts'][0]['increases'][1]['amount'] = amount
            d['contracts'][0]['increases_complete'] = complete
            add(f'cumulative-{amount}-{complete}', d, 'increase_limit', expected if complete else 'insufficient_evidence')
    for pricing in ('lump_sum', 'mixed', 'unknown'):
        d = example(); d['contracts'][0]['pricing'] = pricing
        add('pricing-' + pricing, d, 'increase_limit', 'insufficient_evidence' if pricing == 'unknown' else 'excluded')
    for field, value in [('procurement_method', 'direct'), ('subject', 'construction'), ('special_regime', 'present'),
                         ('contract_scope', 'exempt')]:
        d = example(); d['contracts'][0][field] = value
        add('excluded-' + field, d, 'increase_limit', 'excluded')
    for field in ('reference', 'scope_reference'):
        d = example(); d['contracts'][0][field] = ''
        add('missing-' + field, d, 'increase_limit', 'insufficient_evidence')
    for field in ('unforeseen_necessity', 'within_original_project', 'inseparable', 'same_contractor'):
        for state in ('not_met', 'unknown'):
            d = example(); c = d['contracts'][0]; c['increases'] = c['increases'][:1]; c['increases'][0][field] = state
            add('condition-' + field + '-' + state, d, 'increase_conditions', 'review_candidate' if state == 'not_met' else 'insufficient_evidence')
    for day, expected in [('2026-08-31', 'insufficient_evidence'), ('2026-10-19', 'no_signal'),
                          ('2026-10-20', 'insufficient_evidence'), ('2026-10-21', 'review_candidate')]:
        d = example(); d['contracts'][0]['transfers'][0].update(written_permission='met', permission_date=day, permission_reference='IZIN-01')
        add('permission-date-' + day, d, 'transfer_conditions', expected)
    for field in ('compulsory_reason', 'initial_tender_qualifications', 'written_permission'):
        for state in ('unknown', 'not_met'):
            d = example(); d['contracts'][0]['transfers'][0][field] = state
            add('transfer-' + field + '-' + state, d, 'transfer_conditions', 'insufficient_evidence' if state == 'unknown' else 'review_candidate')
    for field, value in [('country', 'foreign'), ('institution_type', 'private_hospital'), ('institution_type', 'private_company'), ('procurement_scope', 'exempt')]:
        d = example(); d['context'][field] = value
        add('context-' + field + '-' + value, d, 'increase_limit', 'excluded')
    for name, change, expected in [('future-source', '2026-11-04', 'insufficient_evidence'), ('source-last-day', '2026-11-03', 'review_candidate')]:
        d = example(); d['context']['audit_date'] = '2027-01-01'; d['contracts'][0]['increases'][1]['decision_date'] = change
        add(name, d, 'increase_limit', expected)
    # Several questions can target the same input. Count distinct inputs separately.
    return rows


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def run():
    source = verify(); inputs = cases()
    OUT.mkdir(parents=True, exist_ok=False)
    save(OUT / 'plan.json', {'kind': 'developer_controlled_acceptance', 'legal_validation': False,
                           'independent_test': False, 'real_institution_data': False,
                           'scope': 'm.24 cumulative decimal boundary/conditions; m.16 permission, scope, evidence, dates',
                           'labels': 'Explicit developer expectations; not expert legal labels', 'case_count': len(inputs)})
    save(OUT / 'inputs-and-expectations.json', inputs)
    results = []
    for row in inputs:
        value = assemble(row['input'], 'a' * 64, source)
        validate_review(value, 'a' * 64)
        checks = [c for c in value['checks'] if c['control'] == row['control']]
        passed = bool(checks) and all(c['status'] == row['expected_status'] for c in checks)
        assert value['confirmed_violation_count'] is None and value['legal_validation'] is False
        results.append({'id': row['id'], 'passed': passed, 'expected': row['expected_status'], 'actual': [c['status'] for c in checks], 'result': value})
    save(OUT / 'results.json', results)
    report = {'passed': all(r['passed'] for r in results), 'checks': len(results),
              'distinct_inputs': len({digest(r['input']) for r in inputs}), 'legal_validation': False,
              'semantic_validation': False, 'independent_test': False, 'source': source,
              'failures': [r['id'] for r in results if not r['passed']]}
    save(OUT / 'report.json', report)
    save(OUT / 'manifest.json', {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.glob('*.json'))})
    print(json.dumps({k: report[k] for k in ('passed', 'checks', 'distinct_inputs', 'failures')}))
    if not report['passed']: raise ValueError('contract_acceptance_failed')


def check_integrity():
    expected = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
    assert all(sha256((OUT / name).read_bytes()).hexdigest() == h for name, h in expected.items())
    for row in json.loads((OUT / 'results.json').read_text(encoding='utf-8')):
        validate_review(row['result'], 'a' * 64)
    print('Contract acceptance files and saved results verified.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['run', 'verify'])
    if parser.parse_args().action == 'run': run()
    else: check_integrity()
