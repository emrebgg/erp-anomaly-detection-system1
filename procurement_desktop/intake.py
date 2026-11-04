"""Require explicit user record states before schema defaults become evidence.

Internal calculations and sealed historical snapshots keep their own schemas.
Only user-facing import and review boundaries call these checks.
"""
from fastapi import HTTPException
from pydantic import BaseModel


def _rows(value, table):
    rows = value.get(table, []) if isinstance(value, dict) else getattr(value, table, [])
    return rows if isinstance(rows, list) else []


def _require(rows, field, label):
    for index, row in enumerate(rows, 1):
        if isinstance(row, BaseModel):
            present = field in row.model_fields_set
            state = getattr(row, field, None)
        elif isinstance(row, dict):
            present = field in row
            state = row.get(field)
        else:
            continue  # The request schema rejects malformed records separately.
        if not present or state is None or isinstance(state, str) and not state.strip():
            raise HTTPException(422, f'{label} · satır {index}: durum veya olay türünü açıkça bildirin; eksik değer tahmin edilmez.')


def procurement_states(value):
    for table, field, label in [
        ('invoices', 'status', 'Faturalar'), ('payments', 'status', 'Ödemeler'),
        ('orders', 'status', 'Siparişler'), ('invoice_lines', 'kind', 'Fatura kalemleri'),
        ('receipt_lines', 'event', 'Kabul kalemleri'),
    ]:
        _require(_rows(value, table), field, label)


def payment_states(value):
    procurement_states(value)
    _require(_rows(value, 'bank_transactions'), 'status', 'Banka hareketleri')


def contract_states(value):
    for index, contract in enumerate(_rows(value, 'contracts'), 1):
        _require(_rows(contract, 'increases'), 'status', f'Sözleşme {index} / iş artışları')


def budget_states(value):
    for index, scope in enumerate(_rows(value, 'scopes'), 1):
        _require(_rows(scope, 'spending'), 'status', f'Bütçe grubu {index} / harcamalar')
        _require(_rows(scope, 'opinions'), 'status', f'Bütçe grubu {index} / Kurul görüşleri')
