"""Injection on a tiny BPI-schema frame: labels land on real records, natural alerts are left alone."""
import random

from erp_audit import ingest_bpi
from erp_audit.detect import Matcher, flagged_units, scan
from research_tools.bpi_injection import inject, wilson
from tests.test_erp_audit_bpi import frames


def test_inject_labels_are_found_and_natural_alerts_untouched():
    (ledger, _), = list(ingest_bpi.convert(*frames(), netting=True))
    base = scan(ledger, Matcher())
    out, counts = inject(ledger, base['alerts'], random.Random(1), 5)
    natural = {r for a in base['alerts'] for r in a['invoices']}
    labelled = {d['invoice'] for d in out['labels']['overpayment_invoices']}
    assert labelled and not labelled & natural
    after = flagged_units(scan(out, Matcher())['alerts'])
    assert labelled <= after['overpayment']
    early = {d['payment'] for d in out['labels']['early_payments']}
    assert early <= after['payment_before_acceptance']
    assert len(ledger['payments']) + counts['overpayment'] == len(out['payments'])


def test_wilson_interval():
    assert wilson(0, 0) is None
    lo, hi = wilson(50, 50)
    assert hi == 1.0 and 0.92 < lo < 0.94
