"""Fulton mapping F1 and injection on a tiny frame (the real CSV is not in the repo)."""
import json
import random

import pandas as pd

from erp_audit.detect import Matcher, flagged_units, scan
from erp_audit.service import parse_ledger
from research_tools.fulton_duplicates import convert, inject, review, typo


def frame():
    rows = [
        # one invoice split over two fund lines in one disbursement
        ('2023', 'V1', 'INV-1001', 'D1', 100.0, 'Paid', '2023-01-10', '2023-01-02'),
        ('2023', 'V1', 'INV-1001', 'D1', 50.0, 'Paid', '2023-01-10', '2023-01-02'),
        # cancelled check, then reissued
        ('2023', 'V2', '7788', 'D2', 80.0, 'Cancelled', '2023-02-01', '2023-01-20'),
        ('2023', 'V2', '7788', 'D3', 80.0, 'Paid', '2023-02-08', '2023-01-20'),
        ('2023', 'V3', None, 'D4', 10.0, 'Paid', '2023-03-01', None),
        ('2023', 'V3', 'CR-1', 'D5', -5.0, 'Paid', '2023-03-02', '2023-03-01'),
    ] + [('2023', 'V4', f'A{n:04d}', f'E{n}', 200.0 + 37 * n, 'Paid', f'2023-04-{n + 1:02d}', f'2023-04-{n + 1:02d}') for n in range(20)]
    return pd.DataFrame(rows, columns=['fiscal_year', 'vendor_code', 'vendor_invoice_no', 'dis_doc_id', 'amount',
                                       'check_status', 'disb_date', 'vendor_invoice_date'])


def test_mapping_groups_lines_and_marks_cancelled_checks():
    (year, ledger, stats), = list(convert(frame()))
    parse_ledger(json.dumps(ledger).encode())
    assert year == '2023' and stats['skipped_no_number'] == 1 and stats['skipped_non_positive'] == 1
    one = next(i for i in ledger['invoices'] if i['invoice_no'] == 'INV-1001')
    assert one['amount'] == 150.0
    assert sorted(i['status'] for i in ledger['invoices'] if i['invoice_no'] == '7788') == ['cancelled', 'issued']


def test_typo_changes_number_or_reports_exact():
    rng = random.Random(3)
    for _ in range(200):
        out, kind = typo('INV-004512', rng)
        assert (out == 'INV-004512') == (kind == 'exact')


def test_injected_duplicates_are_scored_and_reviewed():
    (_, ledger, _), = list(convert(frame()))
    base = scan(ledger, Matcher())
    out, pool = inject(ledger, base['alerts'], random.Random(1), 3)
    assert len(out['labels']['duplicate_pairs']) == 3 and pool >= 3
    parse_ledger(json.dumps({k: v for k, v in out.items() if k != 'labels'}).encode())
    flagged = flagged_units(scan(out, Matcher())['alerts'])['duplicate_invoice']
    assert all(len(u.split('|')) == 2 for u in flagged)
    inv = {i['id']: i for i in ledger['invoices']}
    pays = {i: [p for p in ledger['payments'] if p['invoice_id'] == i] for i in inv}
    c = [i for i in inv if inv[i]['invoice_no'] == '7788']
    assert review({'invoices': c}, inv, pays, {}) == 'iptal_yeniden_odeme'
