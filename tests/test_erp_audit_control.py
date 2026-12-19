"""Internal-control review signals, audit-trail validation, BPI trail ingest and synthetic benchmark."""
import json
import shutil
from copy import deepcopy
from datetime import date

import pandas as pd
import pytest

from erp_audit import benchmark_control, control_sources, ingest_bpi, service, signals_control, trail
from erp_audit.synth import context, generate
from erp_audit.synth_control import add_trail
from procurement_legal.corpus import CorpusError

SMOKE_SEED = 7  # never use locked seeds (e.g. 1401) in tests


def _mini_ledger(trail_rows=None, *, order_status='active', receipt_accepted=True,
                 invoice_status='issued', payment_status='completed',
                 receipt_date='2025-05-10', invoice_date='2025-05-12', payment_date='2025-05-20'):
    ctx = context('user_supplied')
    ctx['audit_date'] = '2025-12-31'
    ledger = {
        'context': ctx,
        'receipts_complete': True,
        'payments_complete': True,
        'orders': [{
            'id': 'O1', 'buyer_id': 'B1', 'supplier_id': 'S1', 'date': '2025-05-01',
            'amount': '1000.00', 'currency': 'TRY', 'need_id': 'N1', 'method': 'open', 'status': order_status,
        }],
        'invoices': [{
            'id': 'I1', 'buyer_id': 'B1', 'supplier_id': 'S1', 'invoice_no': 'F-001',
            'date': invoice_date, 'amount': '1000.00', 'currency': 'TRY', 'order_id': 'O1', 'status': invoice_status,
        }],
        'receipts': [{
            'id': 'R1', 'order_id': 'O1', 'date': receipt_date, 'accepted': receipt_accepted,
        }],
        'payments': [{
            'id': 'P1', 'invoice_id': 'I1', 'date': payment_date, 'amount': '1000.00',
            'currency': 'TRY', 'bank_reference': 'BR1', 'status': payment_status, 'kind': 'settlement',
        }],
    }
    if trail_rows is not None:
        ledger['trail'] = trail_rows
    return ledger


def test_control_sources_loads_and_refuses_tamper(tmp_path, monkeypatch):
    control_sources.load.cache_clear()
    try:
        loaded = control_sources.load()
        prov = loaded['provisions']['TR-KIKS-9']
        assert prov['temporal_status'] == 'in_force_no_repeal_found'
        assert len(prov['excerpts']) == 3

        copied = tmp_path / 'control_sources'
        shutil.copytree(control_sources.FOLDER, copied)
        manifest = copied / 'sources.json'
        data = manifest.read_bytes()
        assert b'2026-12-19' in data
        manifest.write_bytes(data.replace(b'2026-12-19', b'2026-12-18', 1))

        monkeypatch.setattr(control_sources, 'FOLDER', copied)
        control_sources.load.cache_clear()
        with pytest.raises(CorpusError):
            control_sources.load()
    finally:
        control_sources.load.cache_clear()


def test_parse_ledger_without_trail_has_no_trail_key():
    base = generate(SMOKE_SEED)
    parsed = service.parse_ledger(json.dumps(base).encode('utf-8'))
    assert 'trail' not in parsed
    assert 'control_labels' not in parsed


def test_parse_ledger_validates_control_labels():
    base = generate(SMOKE_SEED)
    ok = deepcopy(base)
    ok['control_labels'] = {'sod_order_receipt': [{'unit': base['orders'][0]['id']}]}
    parsed = service.parse_ledger(json.dumps(ok).encode('utf-8'))
    assert parsed['control_labels'] == ok['control_labels']

    bad_type = deepcopy(base)
    bad_type['control_labels'] = {'invoice_before_order': [{'unit': 'X'}]}
    with pytest.raises(service.LedgerError):
        service.parse_ledger(json.dumps(bad_type).encode('utf-8'))

    bad_unit = deepcopy(base)
    bad_unit['control_labels'] = {'sod_order_receipt': [{}]}
    with pytest.raises(service.LedgerError):
        service.parse_ledger(json.dumps(bad_unit).encode('utf-8'))


def test_trail_validation_errors():
    base = _mini_ledger()
    valid = [{
        'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'created',
        'user': 'alice', 'date': '2025-05-01',
    }]
    parsed = service.parse_ledger(json.dumps({**base, 'trail': valid}).encode('utf-8'))
    assert parsed['trail'][0]['actor'] == 'person'

    bad_cases = [
        # unknown record_id
        [{'id': 'T1', 'table': 'orders', 'record_id': 'NOPE', 'action': 'created', 'user': 'u', 'date': '2025-05-01'}],
        # future date after audit_date
        [{'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'created', 'user': 'u', 'date': '2026-01-01'}],
        # price_changed on invoices
        [{'id': 'T1', 'table': 'invoices', 'record_id': 'I1', 'action': 'price_changed', 'user': 'u', 'date': '2025-05-12'}],
        # duplicate id
        [
            {'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'created', 'user': 'u1', 'date': '2025-05-01'},
            {'id': 'T1', 'table': 'invoices', 'record_id': 'I1', 'action': 'created', 'user': 'u2', 'date': '2025-05-12'},
        ],
        # extra field forbidden
        [{'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'created', 'user': 'u', 'date': '2025-05-01', 'x': 1}],
    ]
    for rows in bad_cases:
        with pytest.raises(service.LedgerError):
            service.parse_ledger(json.dumps({**base, 'trail': rows}).encode('utf-8'))
    with pytest.raises(trail.TrailError):
        trail.parse_trail(bad_cases[0], base, date(2025, 12, 31))


def test_sod_order_receipt_rule_and_source():
    pos = _mini_ledger([
        {'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'created', 'user': 'alice', 'actor': 'person', 'date': '2025-05-01'},
        {'id': 'T2', 'table': 'receipts', 'record_id': 'R1', 'action': 'created', 'user': 'alice', 'actor': 'person', 'date': '2025-05-10'},
    ])
    res = signals_control.scan(pos)
    assert res['by_type'] == {'sod_order_receipt': 1, 'sod_invoice_payment': 0, 'price_change_after_receipt': 0}
    sig = res['signals'][0]
    assert sig['id'].startswith('C') and sig['unit'] == 'O1' and sig['date'] == '2025-05-10'
    assert sig['detail'] == {'user': 'alice', 'order_created': '2025-05-01', 'receipt_ids': ['R1']}
    assert sig['engine']['status'] == 'control_standard'
    assert sig['engine']['note'] == signals_control.NOTE_SOD
    ref = sig['engine']['sources'][0]
    assert ref['source_id'] == 'TR-KIKS-9'
    assert ref['eligibility'] == 'review_basis'
    assert ref['temporal_status'] == 'in_force_no_repeal_found'
    assert len(ref['excerpts']) == 3

    # system actor ignored
    sys_ledger = _mini_ledger([
        {'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'created', 'user': 'alice', 'actor': 'person', 'date': '2025-05-01'},
        {'id': 'T2', 'table': 'receipts', 'record_id': 'R1', 'action': 'created', 'user': 'alice', 'actor': 'system', 'date': '2025-05-10'},
    ])
    assert signals_control.scan(sys_ledger)['signals'] == []

    # different users ignored
    diff_ledger = _mini_ledger([
        {'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'created', 'user': 'alice', 'actor': 'person', 'date': '2025-05-01'},
        {'id': 'T2', 'table': 'receipts', 'record_id': 'R1', 'action': 'created', 'user': 'bob', 'actor': 'person', 'date': '2025-05-10'},
    ])
    assert signals_control.scan(diff_ledger)['signals'] == []

    # cancelled order ignored
    assert signals_control.scan(_mini_ledger(pos['trail'], order_status='cancelled'))['signals'] == []
    # unaccepted receipt ignored
    assert signals_control.scan(_mini_ledger(pos['trail'], receipt_accepted=False))['signals'] == []


def test_sod_invoice_payment_rule_and_negatives():
    pos = _mini_ledger([
        {'id': 'T1', 'table': 'invoices', 'record_id': 'I1', 'action': 'created', 'user': 'carol', 'actor': 'person', 'date': '2025-05-12'},
        {'id': 'T2', 'table': 'payments', 'record_id': 'P1', 'action': 'created', 'user': 'carol', 'actor': 'person', 'date': '2025-05-20'},
    ])
    res = signals_control.scan(pos)
    assert res['by_type']['sod_invoice_payment'] == 1
    sig = res['signals'][0]
    assert sig['unit'] == 'P1' and sig['date'] == '2025-05-20'
    assert sig['detail'] == {'user': 'carol', 'invoice_recorded': '2025-05-12'}
    assert sig['engine']['sources'][0]['source_id'] == 'TR-KIKS-9'
    assert len(sig['engine']['sources'][0]['excerpts']) == 3

    sys_ledger = _mini_ledger([
        {'id': 'T1', 'table': 'invoices', 'record_id': 'I1', 'action': 'created', 'user': 'carol', 'actor': 'person', 'date': '2025-05-12'},
        {'id': 'T2', 'table': 'payments', 'record_id': 'P1', 'action': 'created', 'user': 'carol', 'actor': 'system', 'date': '2025-05-20'},
    ])
    assert signals_control.scan(sys_ledger)['signals'] == []

    diff_ledger = _mini_ledger([
        {'id': 'T1', 'table': 'invoices', 'record_id': 'I1', 'action': 'created', 'user': 'carol', 'actor': 'person', 'date': '2025-05-12'},
        {'id': 'T2', 'table': 'payments', 'record_id': 'P1', 'action': 'created', 'user': 'dave', 'actor': 'person', 'date': '2025-05-20'},
    ])
    assert signals_control.scan(diff_ledger)['signals'] == []

    assert signals_control.scan(_mini_ledger(pos['trail'], invoice_status='cancelled'))['signals'] == []
    assert signals_control.scan(_mini_ledger(pos['trail'], payment_status='reversed'))['signals'] == []


def test_price_change_after_receipt_rule_and_negatives():
    pos = _mini_ledger([
        {'id': 'T1', 'table': 'receipts', 'record_id': 'R1', 'action': 'created', 'user': 'bob', 'actor': 'person', 'date': '2025-05-10'},
        {'id': 'T2', 'table': 'orders', 'record_id': 'O1', 'action': 'price_changed', 'user': 'bob', 'actor': 'person', 'date': '2025-05-15'},
    ])
    res = signals_control.scan(pos)
    assert res['by_type']['price_change_after_receipt'] == 1
    sig = res['signals'][0]
    assert sig['unit'] == 'O1' and sig['date'] == '2025-05-15'
    assert sig['detail'] == {
        'changed_by': 'bob', 'change_date': '2025-05-15',
        'first_receipt': '2025-05-10', 'first_invoice': '2025-05-12',
        'same_user_as_receipt': True,
    }
    assert sig['engine'] == {'status': 'no_engine_control', 'sources': [], 'note': signals_control.NOTE_PRICE}

    # after first invoice even if before first receipt
    after_inv = _mini_ledger(
        [{'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'price_changed', 'user': 'eve', 'actor': 'person', 'date': '2025-05-08'}],
        receipt_date='2025-05-20', invoice_date='2025-05-05',
    )
    sig2 = signals_control.scan(after_inv)['signals'][0]
    assert sig2['detail']['same_user_as_receipt'] is False

    # negatives: system, before receipt & invoice, equal date, cancelled order
    assert signals_control.scan(_mini_ledger([
        {'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'price_changed', 'user': 'bob', 'actor': 'system', 'date': '2025-05-15'},
    ]))['signals'] == []
    assert signals_control.scan(_mini_ledger([
        {'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'price_changed', 'user': 'bob', 'actor': 'person', 'date': '2025-05-09'},
    ]))['signals'] == []
    assert signals_control.scan(_mini_ledger([
        {'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'price_changed', 'user': 'bob', 'actor': 'person', 'date': '2025-05-10'},
    ]))['signals'] == []
    assert signals_control.scan(_mini_ledger(pos['trail'], order_status='cancelled'))['signals'] == []


def test_sources_unavailable_still_emits_sod_signals(monkeypatch):
    def boom():
        raise CorpusError('down')
    monkeypatch.setattr(control_sources, 'load', boom)
    ledger = _mini_ledger([
        {'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'created', 'user': 'u1', 'actor': 'person', 'date': '2025-05-01'},
        {'id': 'T2', 'table': 'receipts', 'record_id': 'R1', 'action': 'created', 'user': 'u1', 'actor': 'person', 'date': '2025-05-10'},
        {'id': 'T3', 'table': 'invoices', 'record_id': 'I1', 'action': 'created', 'user': 'u2', 'actor': 'person', 'date': '2025-05-12'},
        {'id': 'T4', 'table': 'payments', 'record_id': 'P1', 'action': 'created', 'user': 'u2', 'actor': 'person', 'date': '2025-05-20'},
        {'id': 'T5', 'table': 'orders', 'record_id': 'O1', 'action': 'price_changed', 'user': 'u3', 'actor': 'person', 'date': '2025-05-25'},
    ])
    res = signals_control.scan(ledger)
    by = {s['type']: s['engine'] for s in res['signals']}
    assert by['sod_order_receipt'] == {'status': 'sources_unavailable', 'sources': []}
    assert by['sod_invoice_payment'] == {'status': 'sources_unavailable', 'sources': []}
    assert by['price_change_after_receipt']['status'] == 'no_engine_control'


def test_merge_keeps_versions_and_distinct_ids():
    base_block = {'version': 'erp_audit_signals_v1', 'signals': [], 'by_type': {'invoice_before_order': 0}}
    extra = signals_control.scan(_mini_ledger([
        {'id': 'T1', 'table': 'orders', 'record_id': 'O1', 'action': 'created', 'user': 'a', 'actor': 'person', 'date': '2025-05-01'},
        {'id': 'T2', 'table': 'receipts', 'record_id': 'R1', 'action': 'created', 'user': 'a', 'actor': 'person', 'date': '2025-05-10'},
    ]))
    merged = signals_control.merge(base_block, extra, {'sod_order_receipt': {'tp': 1, 'fp': 0, 'fn': 0}})
    assert merged['control_version'] == signals_control.VERSION
    assert merged['by_type']['sod_order_receipt'] == 1
    assert merged['score']['sod_order_receipt'] == {'tp': 1, 'fp': 0, 'fn': 0}


def _bpi_frames():
    cases = pd.DataFrame([
        {'case_id': 'C1', 'purchase_document': 'PO1', 'company': 'COMP1', 'vendor': 'V1', 'goods_receipt_required': True},
        {'case_id': 'C2', 'purchase_document': 'PO2', 'company': 'COMP1', 'vendor': 'V2', 'goods_receipt_required': True},
    ])
    events = pd.DataFrame([
        {'event_id': 'e1', 'case_id': 'C1', 'activity': 'Create Purchase Order Item', 'timestamp': '2018-01-10', 'resource': 'r', 'user': 'alice', 'cumulative_net': 100.0, 'source_order': 1},
        {'event_id': 'e2', 'case_id': 'C1', 'activity': 'Record Goods Receipt', 'timestamp': '2018-01-15', 'resource': 'r', 'user': 'alice', 'cumulative_net': 100.0, 'source_order': 2},
        {'event_id': 'e3', 'case_id': 'C1', 'activity': 'Record Goods Receipt', 'timestamp': '2018-01-16', 'resource': 'r', 'user': 'bob', 'cumulative_net': 100.0, 'source_order': 3},
        {'event_id': 'e4', 'case_id': 'C1', 'activity': 'Cancel Goods Receipt', 'timestamp': '2018-01-17', 'resource': 'r', 'user': 'bob', 'cumulative_net': 100.0, 'source_order': 4},
        {'event_id': 'e5', 'case_id': 'C1', 'activity': 'Record Invoice Receipt', 'timestamp': '2018-01-20', 'resource': 'r', 'user': 'batch01', 'cumulative_net': 100.0, 'source_order': 5},
        {'event_id': 'e6', 'case_id': 'C1', 'activity': 'Change Price', 'timestamp': '2018-01-25', 'resource': 'r', 'user': 'carol', 'cumulative_net': 120.0, 'source_order': 6},
        {'event_id': 'e7', 'case_id': 'C1', 'activity': 'Clear Invoice', 'timestamp': '2018-01-30', 'resource': 'r', 'user': 'batch01', 'cumulative_net': 100.0, 'source_order': 7},
        {'event_id': 'e8', 'case_id': 'C2', 'activity': 'Create Purchase Order Item', 'timestamp': '2018-02-01', 'resource': 'r', 'user': 'dave', 'cumulative_net': 50.0, 'source_order': 1},
        {'event_id': 'e9', 'case_id': 'C2', 'activity': 'Vendor creates invoice', 'timestamp': '2018-02-02', 'resource': 'r', 'user': 'NONE', 'cumulative_net': 50.0, 'source_order': 2},
        {'event_id': 'e10', 'case_id': 'C2', 'activity': 'Record Goods Receipt', 'timestamp': '2018-02-03', 'resource': 'r', 'user': '', 'cumulative_net': 50.0, 'source_order': 3},
        {'event_id': 'e11', 'case_id': 'C2', 'activity': 'Clear Invoice', 'timestamp': '2018-02-05', 'resource': 'r', 'user': 'dave', 'cumulative_net': 50.0, 'source_order': 4},
    ])
    return cases, events


def test_ingest_bpi_trail_false_and_true():
    cases, events = _bpi_frames()
    plain, _ = next(ingest_bpi.convert(cases, events, mapping=3, trail=False))
    default_plain, _ = next(ingest_bpi.convert(cases, events, mapping=3))
    assert 'trail' not in plain
    assert plain == default_plain

    with_trail, stats = next(ingest_bpi.convert(cases, events, mapping=3, trail=True))
    assert stats['cancelled_receipts'] == 1 and stats['unrecorded_invoice_clearings'] == 1
    assert 'trail' in with_trail
    # Without trail key, the rest of the ledger is identical.
    assert {k: v for k, v in with_trail.items() if k != 'trail'} == plain

    parsed = service.parse_ledger(json.dumps(with_trail).encode('utf-8'))
    rows = {r['id']: r for r in parsed['trail']}
    # Cancelled receipt (index 2 on C1) has no trail row.
    assert 'T:C1:2' not in rows
    # Unrecorded invoice I:C2:3:u gets no invoice trail row; index 3 on C2 is payment P:C2:3.
    assert not any(r['table'] == 'invoices' and r['record_id'].endswith(':u') for r in parsed['trail'])
    assert rows['T:C2:3']['table'] == 'payments' and rows['T:C2:3']['record_id'] == 'P:C2:3'
    # Actors classified correctly.
    assert rows['T:C1:0']['actor'] == 'person' and rows['T:C1:0']['user'] == 'alice'
    assert rows['T:C1:4']['actor'] == 'system' and rows['T:C1:4']['user'] == 'batch01'
    assert rows['T:C1:5']['action'] == 'price_changed' and rows['T:C1:5']['table'] == 'orders'
    assert rows['T:C2:2']['actor'] == 'system'

    report = ingest_bpi.control_report(cases, events)
    assert report['version'] == signals_control.VERSION
    assert report['persons'] == 3
    assert report['by_type'] == {'sod_order_receipt': 1, 'sod_invoice_payment': 0, 'price_change_after_receipt': 1}
    assert report['examples']['sod_order_receipt'][0]['unit'] == 'O:C1'
    assert report['examples']['price_change_after_receipt'][0]['unit'] == 'O:C1'


def test_synth_control_and_benchmark_smoke_seed_7():
    base = generate(SMOKE_SEED)
    a = add_trail(base, SMOKE_SEED)
    b = add_trail(base, SMOKE_SEED)
    assert a == b and 'trail' not in base

    report = benchmark_control.run([SMOKE_SEED])
    assert report['seeds'] == [SMOKE_SEED]
    assert set(report['code_sha256']) == {'signals_control.py', 'synth_control.py', 'trail.py'}
    for t in signals_control.TYPES:
        assert report['per_type'][t]['tp'] == 12
        assert report['per_type'][t]['fp'] == 0
        assert report['per_type'][t]['fn'] == 0
        assert report['per_type'][t]['precision'] == 1.0
        assert report['per_type'][t]['recall'] == 1.0
    assert report['engine_status']['sod_order_receipt'] == {'control_standard': 12}
    assert report['engine_status']['sod_invoice_payment'] == {'control_standard': 12}
    assert report['engine_status']['price_change_after_receipt'] == {'no_engine_control': 12}
