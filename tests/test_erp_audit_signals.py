"""Review signals: separate from frozen alerts, engine-attested where a control exists, never invented law."""
import json
from pathlib import Path

from erp_audit import benchmark_signals, signals
from erp_audit.legal_supplement import SupplementedCorpus
from erp_audit.synth import generate
from erp_audit.synth_signals import generate_with_signals, inject

DEV = 501


def test_injection_keeps_frozen_labels_and_is_deterministic():
    base = generate(DEV)
    a, b = inject(base, DEV), inject(base, DEV)
    assert a == b and a['labels'] == base['labels'] and 'signal_labels' not in base
    assert all(len(v) >= 8 for v in a['signal_labels'].values())


def test_rules_find_every_injected_unit_and_attach_engine_status():
    ledger = generate_with_signals(DEV)
    result = signals.scan(ledger, SupplementedCorpus())
    score = signals.score(ledger, result['signals'])
    assert all(v['fn'] == 0 for v in score.values())
    by = {}
    for s in result['signals']:
        by.setdefault(s['type'], set()).add(s['engine']['status'])
    assert by['invoice_before_order'] == {'no_engine_control'}
    assert by['payment_without_order'] == {'insufficient_evidence'}
    assert by['shared_bank_reference'] == {'insufficient_evidence'}
    for s in result['signals']:
        if s['type'] == 'invoice_before_order':
            assert s['engine']['sources'] == []  # no control, no packet, nothing invented
        else:
            assert 'TR-5018-33' in {r['source_id'] for r in s['engine']['sources']}
            assert s['engine']['legal_verdict'] == 'not_determined'


def test_base_generator_look_alikes_are_counted_not_tuned_away():
    report = json.loads((benchmark_signals.REPORT / 'signals_dev.json').read_text(encoding='utf-8'))
    again = benchmark_signals.evaluate(benchmark_signals.DEV)
    assert again['per_type'] == report['per_type']
    assert report['per_type']['invoice_before_order']['fp'] > 0  # 1 Jan service invoices of 2 Jan framework orders
    assert not set(report['seeds']) & set(benchmark_signals.FRESH)


def test_signals_do_not_change_frozen_alert_code():
    fresh = json.loads((Path(benchmark_signals.REPORT) / 'fresh_blind_test.json').read_text(encoding='utf-8'))
    from erp_audit import benchmark
    for name in ('synth.py', 'duplicates.py', 'detect.py'):
        assert fresh['code_sha256'][name] == benchmark.code_identity()[name]


def test_fresh_blind_run_matches_preregistered_hashes_when_present():
    out = benchmark_signals.FRESH_OUT
    if not out.exists():
        return
    report = json.loads(out.read_text(encoding='utf-8'))
    protocol = (benchmark_signals.REPORT / 'signals_blind_protocol.md').read_text(encoding='utf-8')
    assert report['seeds'] == list(benchmark_signals.FRESH) and report['frozen_commit']
    for name, digest in report['code_sha256'].items():
        if name != 'benchmark_signals.py':
            assert digest in protocol and digest == benchmark_signals.code_identity()[name]
    again = benchmark_signals.evaluate(benchmark_signals.FRESH)
    assert again['per_type'] == report['per_type']


def test_signal_sample_upload_roundtrip_csv_and_print():
    import csv
    import io
    import threading
    import time
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from erp_audit import api, service
    app = FastAPI()
    api.register(app, threading.Lock(), None)
    client = TestClient(app)
    raw = client.get('/api/erp-audit/sample.json', params={'seed': 921}).content
    assert 'signal_labels' in service.parse_ledger(raw)
    bad = json.loads(raw)
    bad['signal_labels'] = {'nope': []}
    try:
        service.parse_ledger(json.dumps(bad).encode())
        raise AssertionError('unknown signal type accepted')
    except service.LedgerError:
        pass
    run = client.post('/api/erp-audit/runs/upload', files={'file': ('d.json', raw, 'application/json')}).json()
    for _ in range(300):
        run = client.get(f"/api/erp-audit/runs/{run['id']}").json()
        if run['state'] != 'running':
            break
        time.sleep(0.1)
    block = run['signals']
    assert block['score'] and all(v['fn'] == 0 for v in block['score'].values())
    text = client.get(f"/api/erp-audit/runs/{run['id']}/signals.csv").content.decode('utf-8-sig')
    rows = list(csv.reader(io.StringIO(text), delimiter=';'))
    assert rows[0] == service.SIGNAL_COLUMNS and len(rows) - 1 == len(block['items'])
    assert all(r[-1] == 'Belirlenmedi (inceleme işareti)' for r in rows[1:])
    page = client.post(f"/api/erp-audit/runs/{run['id']}/report.html", json={'ids': []}).text
    assert 'İnceleme işaretleri (' in page
