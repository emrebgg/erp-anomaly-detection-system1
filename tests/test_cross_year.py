"""Cross-year exact-number duplicates (docs/benchmarks/cross_year_v1/protocol.md)."""
import copy

import pytest

from erp_audit.detect import Matcher, candidates, confirm
from erp_audit.legal_supplement import SupplementedCorpus
from erp_audit.synth import generate


@pytest.fixture(scope='module')
def corpus():
    return SupplementedCorpus()


def _twin(ledger, amount_delta=0.0):
    """Copy a December invoice to 20 days later (next calendar year), same number."""
    led = copy.deepcopy(ledger)
    x = next(i for i in led['invoices'] if i['date'].startswith('2025-12') and i.get('status', 'issued') == 'issued'
             and not any(j['invoice_no'] == i['invoice_no'] and j['id'] != i['id'] for j in led['invoices']))
    y = {**x, 'id': 'XY-TWIN', 'date': '2026-01-15',
         'amount': round(float(x['amount']) + amount_delta, 2)}
    led['invoices'].append(y)
    led['invoices'].sort(key=lambda r: (r['date'], r['id']))
    return led, '|'.join(sorted((x['id'], y['id'])))


def _dup(led, matcher, corpus):
    return {c['unit']: c for c in candidates(led, matcher, corpus) if c['type'] == 'duplicate_invoice'}


def test_same_amount_across_year_end_is_an_exact_alert(corpus):
    led, unit = _twin(generate(501))
    new, old = Matcher(), Matcher()
    old.cross_year = False
    found = _dup(led, new, corpus)
    assert found[unit]['method'] == 'exact_number_cross_year'
    status, result, fid = confirm(led, found[unit], corpus)
    assert status['status'] == 'confirmed' and status['confirmed_by'] == 'rule'
    finding = next(f for f in result['findings'] if f['id'] == fid)
    assert finding['origin'] == 'rule_candidate' and finding['legal_verdict'] == 'not_determined'
    assert 'birebir aynı belge numarasını ve aynı tutarı' in finding['observation']
    assert unit not in _dup(led, old, corpus) or _dup(led, old, corpus)[unit]['method'] == 'near_duplicate_model'


def test_different_amount_across_year_end_is_not_exact(corpus):
    led, unit = _twin(generate(501), amount_delta=37.0)
    found = _dup(led, Matcher(), corpus)
    assert unit not in found or found[unit]['method'] == 'near_duplicate_model'


def test_old_rule_unchanged_on_a_plain_ledger(corpus):
    led = generate(502)
    old = Matcher()
    old.cross_year = False
    pick = lambda m: {u: c['method'] for u, c in _dup(led, m, corpus).items()}
    new = pick(Matcher())
    assert {u: m for u, m in new.items() if m != 'exact_number_cross_year'} == pick(old)
