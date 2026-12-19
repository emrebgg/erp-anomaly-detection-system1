"""Optional ERP audit-trail table validation for ``erp_audit`` ledgers.

A trail records who created a record (order, invoice, receipt or payment) or
changed an order's price, and whether that actor was a person or a system job.
Ledgers without ``trail`` are unchanged; when present, every row is strictly
validated against the ledger's own record ids and audit date.
"""
import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

MAX_ROWS = 400_000
TABLES = ('orders', 'invoices', 'receipts', 'payments')


class TrailError(ValueError):
    pass


class TrailRow(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=120)
    table: Literal['orders', 'invoices', 'receipts', 'payments']
    record_id: str = Field(min_length=1, max_length=120)
    action: Literal['created', 'price_changed']
    user: str = Field(min_length=1, max_length=120)
    actor: Literal['person', 'system'] = 'person'
    date: datetime.date


def parse_trail(rows, ledger, audit_date):
    """Validate optional ``trail`` rows against ``ledger`` and ``audit_date``."""
    if type(rows) is not list or len(rows) > MAX_ROWS:
        raise TrailError(f'trail: liste olmalı ve en fazla {MAX_ROWS} kayıt içermeli.')
    audit = datetime.date.fromisoformat(audit_date) if isinstance(audit_date, str) else audit_date
    ids = {t: {r['id'] for r in ledger[t]} for t in TABLES}
    seen = set()
    out = []
    for n, row in enumerate(rows, 1):
        try:
            item = TrailRow.model_validate(row)
        except ValidationError as exc:
            raise TrailError(f'trail {n}. kayıt: ' + exc.errors()[0]['msg'][:200]) from None
        if item.action == 'price_changed' and item.table != 'orders':
            raise TrailError(f'trail {n}. kayıt: price_changed yalnız orders tablosu için kullanılabilir.')
        if item.record_id not in ids[item.table]:
            raise TrailError(f'trail {n}. kayıt: {item.table} tablosunda {item.record_id} kimlikli kayıt yok.')
        if item.date > audit:
            raise TrailError(f'trail {n}. kayıt denetim tarihinden sonra.')
        if item.id in seen:
            raise TrailError('trail: kayıt kimlikleri benzersiz olmalı.')
        seen.add(item.id)
        out.append(item.model_dump(mode='json'))
    return out
