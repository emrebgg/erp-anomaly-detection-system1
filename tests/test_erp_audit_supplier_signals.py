"""Supplier-level review signals (erp_audit.signals_supplier) and their injector."""
from copy import deepcopy
import json
import time

import pytest

from erp_audit import service, signals_supplier as ss
from erp_audit.legal_supplement import SupplementedCorpus
from erp_audit.synth import generate
from erp_audit.synth_supplier import inject

DEV = 501


@pytest.fixture(scope='module')
def corpus():
    return SupplementedCorpus()


@pytest.fixture(scope='module')
def ledger(corpus):
    return service.parse_ledger(json.dumps(inject(generate(DEV), DEV, corpus)).encode())


def test_clean_ledger_has_no_supplier_signal(corpus):
    assert ss.scan(generate(DEV), corpus)['signals'] == []


def test_injected_positives_found_and_look_alikes_left(ledger, corpus):
    result = ss.scan(ledger, corpus)
    assert {t: (v['tp'], v['fp'], v['fn']) for t, v in ss.score(ledger, result['signals']).items()} == {
        'near_limit_cluster': (4, 0, 0), 'supplier_concentration': (1, 0, 0), 'ghost_supplier': (4, 0, 0)}
    status = {s['type']: s['engine']['status'] for s in result['signals']}
    assert status == {'near_limit_cluster': 'no_engine_finding', 'supplier_concentration': 'no_engine_control',
                      'ghost_supplier': 'review_candidate'}
    assert all(s['id'].startswith('T') for s in result['signals'])


def test_rule_edges(corpus):
    base = generate(DEV)
    order = next(o for o in base['orders'] if o['method'] == 'direct_22d' and o['date'] >= '2025-03-01')
    limit = float(corpus.limit(__import__('datetime').date.fromisoformat(order['date']), order['limit_location'])['amount'])

    def near(*rows):
        ledger = deepcopy(base)
        extra = [{**order, 'id': f'X{k}', 'date': d, 'amount': f'{limit * r:.2f}', 'need_id': f'N{k}'}
                 for k, (d, r) in enumerate(rows)]
        ledger['orders'] = extra
        return [s['detail']['orders'] for s in ss._near_limit(ledger, corpus)]
    assert near(('2025-03-01', 0.95), ('2025-04-01', 0.99)) == [2]
    assert near(('2025-03-01', 0.95), ('2025-07-15', 0.99)) == []       # more than 90 days apart
    assert near(('2025-03-01', 0.89), ('2025-03-05', 0.99)) == []       # one below the 90 % band
    assert near(('2025-03-01', 0.95), ('2025-03-05', 1.01)) == []       # above the limit is a limit alert, not this
    assert near(('2025-03-01', 0.95)) == []


def test_ghost_needs_two_payments_and_no_receipt(ledger, corpus):
    found = {s['unit'] for s in ss._ghost(ledger)}
    labelled = {r['unit'] for r in ledger['signal_labels']['ghost_supplier']}
    assert found == labelled
    # the injected look-alikes (with receipts, or a single payment) exist but are not flagged
    ghosts = {o['supplier_id'] for o in ledger['orders'] if o['supplier_id'].startswith('TED-G')}
    assert len(ghosts) == 12 and len(found) == 4


def test_service_merges_supplier_signals(ledger):
    manager = service.Manager()
    run = manager.start(ledger, {'kind': 'upload', 'name': 't'})
    while run.snapshot()['state'] == 'running':
        time.sleep(0.2)
    block = service.status(run)['signals']
    assert set(ss.TYPES) <= set(block['types']) and block['by_type']['ghost_supplier'] == 4
    assert block['score']['supplier_concentration']['tp'] == 1
    assert 'Hiç kabul kaydı olmadan ödeme alan tedarikçi' in service.signals_csv(run)


def test_used_blind_ledgers_are_demo_samples():
    ledger = service.parse_ledger(json.dumps(service.sample(941)).encode())
    assert len(ledger['signal_labels']['ghost_supplier']) == 4
