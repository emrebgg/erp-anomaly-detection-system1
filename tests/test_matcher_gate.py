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
