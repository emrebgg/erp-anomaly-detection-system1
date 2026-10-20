"""Minimal positive-invoice contract. Labels and optional unavailable facts rejected."""
from datetime import datetime, timezone
from decimal import Decimal
import math
import re

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

VERSION = 'portable_invoice_schema_v1'


class InvoiceEvent(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    record_id: str = Field(min_length=1, max_length=120)
    observed_at: datetime
    buyer_id: str = Field(min_length=1, max_length=120)
    supplier_id: str = Field(min_length=1, max_length=120)
    currency: str = Field(pattern=r'^(?:[A-Z]{3}|NOMINAL)$')
    amount: Decimal = Field(gt=0, le=Decimal('1000000000000000'), allow_inf_nan=False)
    payment_terms_days: float | None = Field(default=None, ge=0, le=3650, allow_inf_nan=False)

    @field_validator('record_id', 'buyer_id', 'supplier_id')
    @classmethod
    def identity(cls, value):
        if value.strip() != value or not value.strip():
            raise ValueError('Kimlik boş veya kenar boşluklu olamaz.')
        return value

    @field_validator('amount', 'payment_terms_days', mode='before')
    @classmethod
    def no_bool(cls, value):
        if isinstance(value, bool):
            raise ValueError('Parasal değer/vade boolean olamaz.')
        return value

    @field_validator('observed_at')
    @classmethod
    def aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError('Gözlem zamanında saat dilimi bulunmalı.')
        if not 1970 <= value.year <= 2100:
            raise ValueError('Gözlem tarihi 1970–2100 arasında olmalı.')
        return value.astimezone(timezone.utc)


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: str = VERSION
    events: list[InvoiceEvent] = Field(min_length=1, max_length=2000)

    @model_validator(mode='after')
    def coherent(self):
        if self.schema_version != VERSION:
            raise ValueError('Desteklenmeyen ortak şema sürümü.')
        if len({r.record_id for r in self.events}) != len(self.events):
            raise ValueError('Kayıt kimlikleri tekil olmalı.')
        return self


FIELDS = list(InvoiceEvent.model_fields)


def frame(rows):
    events = [row if isinstance(row, InvoiceEvent) else InvoiceEvent.model_validate(row) for row in rows]
    if not events or len({r.record_id for r in events}) != len(events):
        raise ValueError('Nonempty unique invoice events required')
    return pd.DataFrame([r.model_dump(mode='json') for r in events], columns=FIELDS)


def terms(value):
    text = str(value).strip().upper().replace(' ', '').replace('_', '')
    match = re.fullmatch(r'NET(\d{1,4})', text)
    if match:
        return float(match.group(1)) if int(match.group(1)) <= 3650 else None
    return 0. if text == 'DUEONRECEIPT' else None
