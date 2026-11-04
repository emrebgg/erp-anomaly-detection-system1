"""Explicit document-line links; no name, unit, tax or exchange-rate inference."""
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Key = Annotated[str, Field(min_length=1, max_length=120, pattern=r'^\S(?:[^\r\n]*\S)?$')]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=6, allow_inf_nan=False)]
Price = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=6, allow_inf_nan=False)]


class Line(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    id: Key
    order_line_id: Key | None = None
    product_id: Key
    unit: Key
    quantity: Quantity

    @field_validator('*', mode='before')
    @classmethod
    def numbers(cls, value, info):
        if info.field_name in ('quantity', 'unit_price') and isinstance(value, bool):
            raise ValueError('Miktar/fiyat mantıksal değer olamaz.')
        return value


class PricedLine(Line):
    unit_price: Price
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    price_basis: Literal['excluding_vat', 'including_vat', 'unknown'] = 'unknown'


class OrderLine(PricedLine):
    order_id: Key
    order_line_id: None = None
    agreement_reference: str = Field(default='', max_length=240)


class InvoiceLine(PricedLine):
    invoice_id: Key
    kind: Literal['charge', 'credit'] = 'charge'
    credit_for_line_id: Key | None = None
    credit_effect: Literal['quantity_correction', 'price_adjustment', 'unknown'] = 'unknown'


class ReceiptLine(Line):
    receipt_id: Key
    event: Literal['delivery', 'return'] = 'delivery'
