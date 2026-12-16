"""Run statute-case tests when the official audit PDF is not in the checkout.

``research_tools.procurement_statute_cases.source_receipt`` re-hashes the
official audit report PDF under the ignored ``output/`` folder. That file is
not redistributed, so it is missing in CI and fresh clones. Tests that only
check plan freezing/tampering use :func:`pin_receipt_without_report`: when the
PDF is absent, the receipt is built from the committed admission record (with
the PDF hash it pins) instead of re-reading the PDF. With the PDF present the
real check runs unchanged.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json

from research_tools import procurement_statute_cases as cases


def pin_receipt_without_report(monkeypatch) -> bool:
    """Return True when the real PDF is present and the real receipt is used."""
    if cases.REPORT.is_file():
        return True
    raw = cases.ADMISSION.read_bytes()
    admission = json.loads(raw)

    def receipt():
        return {'report': deepcopy(admission['source']), 'admission_sha256': sha256(raw).hexdigest(),
                'corpus_registry_sha256': sha256((cases.ROOT / 'procurement_legal/corpus_v6/registry.json').read_bytes()).hexdigest(),
                'budget_registry_sha256': sha256((cases.ROOT / 'procurement_budget/source_registry.json').read_bytes()).hexdigest(),
                'official_report_bytes_in_request': False, 'auditor_conclusion_in_request': False,
                'original_erp_rows_reconstructed': False}

    monkeypatch.setattr(cases, 'source_receipt', receipt)
    return False
