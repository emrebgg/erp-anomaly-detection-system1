"""Matcher v2 gate: a model match needs related invoice numbers (docs/benchmarks/matcher_v2/protocol.md)."""
import pytest

from erp_audit.duplicates import numbers_related


@pytest.mark.parametrize('a,b', [
    ('INV-004512', 'inv-004512'),          # case
    ('INV-004512', 'INV 004512'),          # separator
    ('INV-0O4512', 'INV-004512'),          # OCR O/0
    ('INV-004512', 'INV-4512'),            # leading zeros
    ('2000216741', 'INV2000216741'),       # prefix
    ('FC1025', 'FC1025B'),                 # suffix
    ('874589', '874598'),                  # adjacent transposition
])
def test_related(a, b):
    assert numbers_related(a, b) and numbers_related(b, a)


@pytest.mark.parametrize('a,b', [
    ('48627', '48628'),                    # sequential neighbours
    ('05-2025', '05-2026'),                # period numbers
    ('009998', '084120'),                  # unrelated
    ('1KQ7HX', '1KR7CR'),
    ('SF HON 25', 'SF SOTA 25'),
    ('12', '123'),                         # too short for prefix
])
def test_unrelated(a, b):
    assert not numbers_related(a, b)


def test_gate_filters_model_matches_only():
    from erp_audit.detect import Matcher, candidates
    from erp_audit.legal_supplement import SupplementedCorpus
    from erp_audit.synth import generate
    ledger = generate(501)
    on, off = Matcher(), Matcher()
    off.gate = False
    corpus = SupplementedCorpus()
    pick = lambda m: [c for c in candidates(ledger, m, corpus) if c['type'] == 'duplicate_invoice']
    gated, plain = pick(on), pick(off)
    assert {c['unit'] for c in gated if c['method'] == 'exact_number'} == {c['unit'] for c in plain if c['method'] == 'exact_number'}
    numbers = {i['id']: i['invoice_no'] for i in ledger['invoices']}
    model = [c for c in gated if c['method'] == 'near_duplicate_model']
    assert model and all(numbers_related(*(numbers[i] for i in c['invoices'])) for c in model)
    assert any(not numbers_related(*(numbers[i] for i in c['invoices'])) for c in plain if c['method'] == 'near_duplicate_model')


# -- v3 (docs/benchmarks/matcher_v3/protocol.md) ------------------------------------------------------------
from erp_audit.duplicates import LedgerIndex, numbers_related_v3


@pytest.mark.parametrize('a,b', [
    ('CHARLES-2022', 'FRANKS-2022'),                 # same digits, unrelated letters
    ('50005930800MAR24', '50005930800APR24'),        # month labels
    ('012026-TA', '12026-MH'),
    ('48627', '48628'), ('05-2025', '05-2026'), ('009998', '084120'),
])
def test_v3_unrelated(a, b):
    assert not numbers_related_v3(a, b)


@pytest.mark.parametrize('a,b', [
    ('INV-004512', 'inv-004512'), ('INV-004512', 'INV-4512'), ('2000216741', 'INV2000216741'),
    ('BOD-121825', 'BOD-121825A'), ('WO-11312962', 'WO-11312962-1'), ('874589', '874598'),
    ('404 M88-7948 948-0524', '404M88-7948 948-0524'), ('INV-004512', 'V-004512'),
])
def test_v3_related(a, b):
    assert numbers_related_v3(a, b) and numbers_related_v3(b, a)


def test_v3_transposition_blocked_only_in_dense_series():
    assert numbers_related_v3('874589', '874598', dense=lambda: False)
    assert not numbers_related_v3('874589', '874598', dense=lambda: True)
    assert numbers_related_v3('BOD-121825', 'BOD-121825A', dense=lambda: True)  # suffix rule, not transposition

    def inv(i, no, day='2025-03-17', sup='S1'):
        return {'id': i, 'invoice_no': no, 'supplier_id': sup, 'date': day, 'amount': 503.0, 'status': 'issued'}
    x, y = inv('x', 'HHS|1-373599061'), inv('y', 'HHS|1-373599601')
    batch = [inv(f'b{k}', f'HHS|1-3735990{k:02d}') for k in range(70, 73)]
    ledger = {'invoices': [x, y, *batch], 'orders': [], 'receipts': []}
    assert LedgerIndex(ledger).dense(x, y)
    far = [inv(f'f{k}', f'HHS|1-3735990{k:02d}', day='2025-04-30') for k in range(70, 73)]
    assert not LedgerIndex({'invoices': [x, y, *far], 'orders': [], 'receipts': []}).dense(x, y)
    other = [inv(f'o{k}', f'HHS|1-3735990{k:02d}', sup='S2') for k in range(70, 73)]
    assert not LedgerIndex({'invoices': [x, y, *other], 'orders': [], 'receipts': []}).dense(x, y)
