"""BPI 2019 import: mapping on a tiny frame in the normalised-log schema (the real log is not in the repo)."""
import json

import pandas as pd

from erp_audit import ingest_bpi
from erp_audit.service import parse_ledger


def frames():
    cases = pd.DataFrame([
        {'case_id': 'A_1', 'purchase_document': 'PO1', 'company': 'C1', 'vendor': 'V1', 'goods_receipt_required': True},
        {'case_id': 'A_2', 'purchase_document': 'PO1', 'company': 'C1', 'vendor': 'V1', 'goods_receipt_required': True},
        {'case_id': 'B_1', 'purchase_document': 'PO2', 'company': 'C1', 'vendor': 'V 2/x', 'goods_receipt_required': True},
        {'case_id': 'Z_1', 'purchase_document': 'PO3', 'company': 'C1', 'vendor': 'V3', 'goods_receipt_required': True},
    ])
    ev = []

    def add(case, *steps):
        for n, (activity, day, net) in enumerate(steps):
            ev.append({'event_id': f'{case}:{n}', 'case_id': case, 'activity': activity,
                       'timestamp': pd.Timestamp(day, tz='UTC'), 'cumulative_net': net, 'source_order': n})
    add('A_1', ('Create Purchase Order Item', '2018-01-02', 100.0), ('Record Goods Receipt', '2018-01-05', 100.0),
        ('Record Invoice Receipt', '2018-01-06', 100.0), ('Clear Invoice', '2018-01-20', 100.0))
    # paid before any goods receipt, then cleared twice
    add('A_2', ('Create Purchase Order Item', '2018-01-02', 50.0), ('Record Invoice Receipt', '2018-01-03', 50.0),
        ('Clear Invoice', '2018-01-04', 50.0), ('Clear Invoice', '2018-01-09', 50.0),
        ('Record Goods Receipt', '2018-01-10', 50.0))
    add('B_1', ('Create Purchase Order Item', '2018-02-01', 70.0), ('Record Invoice Receipt', '2018-02-02', 70.0),
        ('Cancel Invoice Receipt', '2018-02-03', 70.0), ('Record Invoice Receipt', '2018-02-04', 70.0),
        ('Record Goods Receipt', '2018-02-05', 70.0), ('Clear Invoice', '2018-02-20', 70.0))
    add('Z_1', ('Create Purchase Order Item', '2018-03-01', 0.0))  # no amount: skipped
    return cases, pd.DataFrame(ev)


def test_mapping_is_valid_upload_and_keeps_assumptions():
    (ledger, stats), = list(ingest_bpi.convert(*frames()))
    parse_ledger(json.dumps(ledger).encode())
    assert ledger['context']['country'] == 'foreign' and 'etiket yok' in ledger['context']['scope_reference']
    assert len(ledger['orders']) == 3 and stats['skipped_items_no_amount'] == 1
    assert {o['need_id'] for o in ledger['orders']} == {'PO1', 'PO2'}
    assert all(i.get('invoice_no') is None for i in ledger['invoices'])
    assert [i['status'] for i in ledger['invoices'] if i['order_id'] == 'O:B_1'] == ['cancelled', 'issued']
    assert stats['repeat_clearings'] == 1 and stats['cancelled_invoices'] == 1
    assert next(o for o in ledger['orders'] if o['id'] == 'O:B_1')['supplier_id'] == 'V_2_x'


def test_unlabelled_run_finds_rule_alerts_without_turkish_law():
    report = ingest_bpi.run(*frames())
    assert report['labelled'] is False and report['precision_claim'] is False
    row, = report['ledgers']
    assert row['by_type']['overpayment'] == 1 and row['by_type']['payment_before_acceptance'] >= 1
    assert row['by_type']['duplicate_invoice'] == 0  # no invoice numbers in BPI
    assert row['legal_ready_alerts'] == 0


def test_chunks_respect_invoice_limit_on_whole_purchase_documents():
    chunks = list(ingest_bpi.convert(*frames(), max_invoices=2))
    assert len(chunks) == 2
    assert [len(c[0]['invoices']) for c in chunks] == [2, 2]
    assert {o['need_id'] for o in chunks[0][0]['orders']} == {'PO1'}


def test_chunks_respect_every_upload_row_limit(monkeypatch):
    # Real BPI 2019: a 60,000-invoice chunk carried >80,000 receipts and failed the upload check.
    from erp_audit import service
    monkeypatch.setitem(service.MAX_ROWS, 'receipts', 2)
    chunks = list(ingest_bpi.convert(*frames()))
    assert len(chunks) == 2 and all(len(c[0]['receipts']) <= 2 for c in chunks)
    for ledger, _ in chunks:
        parse_ledger(json.dumps(ledger).encode())


def netting_frames():
    cases, events = frames()
    cases = pd.concat([cases, pd.DataFrame([{'case_id': 'N_1', 'purchase_document': 'PO4', 'company': 'C1',
                                             'vendor': 'V4', 'goods_receipt_required': True}])])
    steps = [('Create Purchase Order Item', '2018-04-01', 90.0), ('Record Goods Receipt', '2018-04-02', 90.0),
             ('Record Invoice Receipt', '2018-04-03', 90.0), ('Cancel Invoice Receipt', '2018-04-04', 90.0),
             ('Record Invoice Receipt', '2018-04-05', 90.0), ('Clear Invoice', '2018-04-20', 90.0),
             ('Clear Invoice', '2018-04-20', 90.0)]
    rows = [{'event_id': f'N_1:{n}', 'case_id': 'N_1', 'activity': a, 'timestamp': pd.Timestamp(d, tz='UTC'),
             'cumulative_net': v, 'source_order': n} for n, (a, d, v) in enumerate(steps)]
    return cases, pd.concat([events, pd.DataFrame(rows)], ignore_index=True)


def test_netting_v2_counts_sap_offsets_not_as_payments():
    # SAP clears a cancelled invoice against its reversal; v1 counted that clearing as a second payment.
    (v1, s1), = list(ingest_bpi.convert(*netting_frames()))
    (v2, s2), = list(ingest_bpi.convert(*netting_frames(), netting=True))
    paid = lambda ledger: [p for p in ledger['payments'] if p['invoice_id'].startswith('I:N_1')]
    assert len(paid(v1)) == 2 and len(paid(v2)) == 1 and s2['netting_clearings'] == 1
    # A repeat clearing with no cancellation, debit memo or subsequent invoice stays a second payment (A_2).
    assert len([p for p in v2['payments'] if p['invoice_id'].startswith('I:A_2')]) == 2
    parse_ledger(json.dumps(v2).encode())
