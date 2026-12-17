"""Direct-procurement file alerts (erp_audit.procedure) and their injector."""
import json
import time

import pytest

from erp_audit import procedure, service
from erp_audit.legal_supplement import SupplementedCorpus
from erp_audit.synth import generate
from erp_audit.synth_procedure import generate_with_procedure

DEV = 501


@pytest.fixture(scope='module')
def corpus():
    return SupplementedCorpus()


@pytest.fixture(scope='module')
def ledger():
    return service.parse_ledger(json.dumps(generate_with_procedure(DEV)).encode())


def test_uninjected_ledger_has_no_candidate(corpus):
    assert procedure.scan(generate(DEV), corpus)['candidates'] == 0


def test_injected_positives_are_confirmed_and_look_alikes_held_back(ledger, corpus):
    result = procedure.scan(ledger, corpus)
    assert procedure.score(ledger, result['alerts']) == {'approval_sequence': {'tp': 6, 'fp': 0, 'fn': 0}}
    assert all(a['id'].startswith('D') and a['engine']['legal_ready'] for a in result['alerts'])
    assert {r['source_id'] for a in result['alerts'] for r in a['engine']['legal_references']} == {'TR-DT-4'}
    held = {(u['type'], tuple(u['engine']['engine_statuses'])) for u in result['unconfirmed']}
    # Same-day dates: insufficient evidence, never a guess.
    assert held == {('approval_sequence', ('insufficient_evidence',))}


def test_rule_edges(corpus):
    base = generate(DEV)
    order = next(o for o in base['orders'] if o['method'] == 'direct_22d')
    def run(**change):
        ledger = {**base, 'orders': [{**order, **change}]}
        return [(a['type'], a['engine']['status']) for a in
                [{**c, 'engine': procedure.confirm(ledger, c, corpus)[0]} for c in procedure.candidates(ledger)]]
    assert run() == []
    assert run(market_research_reference='') == []  # the frozen pipeline's missing_documents type since v4
    assert run(approval_date='2025-01-02', market_research_date='2025-01-03') == []
    assert run(approval_date='2025-01-03', market_research_date='2025-01-02', date='2025-01-05') == \
        [('approval_sequence', 'confirmed')]
    assert run(method='open', approval_reference='') == []
    assert run(status='cancelled', approval_reference='') == []


def test_service_merges_scores_and_explains(ledger, monkeypatch):
    manager = service.Manager()
    run = manager.start(ledger, {'kind': 'upload', 'name': 't'})
    while run.snapshot()['state'] == 'running':
        time.sleep(0.2)
    body = service.status(run)
    assert body['state'] == 'done'
    assert body['by_type']['approval_sequence']['alerts'] == 6
    # Injected missing documents are scored by the frozen pipeline's own type, look-alikes stay out.
    docs = body['score']['per_type']['missing_documents']
    assert docs['fp'] == 0 and docs['fn'] == 0 and docs['tp'] >= 6
    assert body['score']['per_type']['approval_sequence']['precision'] == 1.0
    alert = next(a for a in run.snapshot()['result']['alerts'] if a['type'] == 'approval_sequence')
    detail = service.detail(manager, run, alert)
    assert [s['source_id'] for s in detail['legal']['sources']] == ['TR-DT-4']
    assert detail['legal']['abstention_reason'] is None
    assert 'Onaydan önce fiyat araştırması' in service.report_csv(run)


def test_frozen_samples_are_unchanged():
    """901-906 carry no procedure anomalies: the frozen blind/locked summaries keep their meaning."""
    for seed in service.SAMPLE_SEEDS[:2]:
        assert procedure.candidates(service.sample(seed)) == []


def test_used_blind_ledgers_are_demo_samples():
    ledger = service.parse_ledger(json.dumps(service.sample(931)).encode())
    assert len(ledger['labels']['sequence_orders']) == 6 and len(ledger['labels']['missing_documents']) >= 6


def test_blind_run_used_the_preregistered_code():
    import hashlib
    import subprocess
    from pathlib import Path
    from erp_audit import benchmark_procedure
    report = json.loads(benchmark_procedure.FRESH_OUT.read_text(encoding='utf-8'))
    protocol = (benchmark_procedure.REPORT / 'procedure_blind_protocol.md').read_text(encoding='utf-8')
    root = Path(__file__).resolve().parents[1]
    for name, digest in report['code_sha256'].items():
        if name == 'benchmark_procedure.py':
            continue
        try:
            blob = subprocess.run(['git', 'show', f"{report['frozen_commit']}:erp_audit/{name}"], cwd=root,
                                  capture_output=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            pytest.skip('git history with the frozen commit not available')
        assert digest in protocol and digest == hashlib.sha256(blob).hexdigest()
    # The published numbers stay as run; generator v2 changed the ledgers, so they are not re-derived here.
    assert report['per_type']['approval_sequence']['tp'] == 36 and report['per_type']['approval_sequence']['fp'] == 0
