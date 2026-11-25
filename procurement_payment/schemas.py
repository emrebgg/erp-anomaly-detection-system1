from datetime import date
from typing import Literal
from pydantic import Field, StrictBool, model_validator
from procurement_legal.schemas import Context, Identifier, Invoice, Money, Payment, Record


class BankTransaction(Record):
    id: Identifier
    account_id: str = Field(default='', max_length=120)
    transaction_key: str = Field(default='', max_length=120)
    bank_reference: str = Field(default='', max_length=120)
    buyer_id: str = Field(default='', max_length=120)
    supplier_id: str = Field(default='', max_length=120)
    date: date
    amount: Money
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    direction: Literal['debit', 'credit', 'unknown'] = 'unknown'
    status: Literal['posted', 'pending', 'reversed'] = 'posted'
    transaction_type: Literal['transfer', 'batch', 'unknown'] = 'unknown'
    purpose: Literal['procurement', 'other', 'unknown'] = 'unknown'
    source_reference: str = Field(default='', max_length=240)
    party_mapping_reference: str = Field(default='', max_length=240)
    reversal_of_id: Identifier | None = None

    @model_validator(mode='after')
    def reversal_kind(self):
        if self.reversal_of_id and self.direction != 'credit':
            raise ValueError('İade/ters işlem bağlantısı yalnız alacak hareketinde kullanılır.')
        if self.reversal_of_id == self.id: raise ValueError('Hareket kendisinin ters kaydı olamaz.')
        return self


class Allocation(Record):
    id: Identifier
    payment_id: Identifier
    bank_transaction_id: Identifier
    reference: str = Field(default='', max_length=240)


class PaymentRequest(Record):
    format: Literal['procurement_payment_v1'] = 'procurement_payment_v1'
    context: Context
    provider: Literal['template', 'ollama'] = 'template'
    invoices: list[Invoice] = Field(default_factory=list, max_length=200)
    payments: list[Payment] = Field(default_factory=list, max_length=200)
    bank_transactions: list[BankTransaction] = Field(default_factory=list, max_length=200)
    allocations: list[Allocation] = Field(default_factory=list, max_length=400)
    payments_complete: StrictBool = False
    bank_extract_complete: StrictBool = False
    allocations_complete: StrictBool = False

    @model_validator(mode='after')
    def identity_and_dates(self):
        for name in ('invoices', 'payments', 'bank_transactions', 'allocations'):
            rows = getattr(self, name)
            if len({r.id for r in rows}) != len(rows): raise ValueError(name + ': kayıt kimlikleri tekrar edemez.')
            if any(r.date > self.context.audit_date for r in rows if hasattr(r, 'date')):
                raise ValueError('İnceleme tarihinden sonraki kayıt kullanılamaz.')
        # One ERP payment row represents one allocation, never two bank debits.
        if len({a.payment_id for a in self.allocations}) != len(self.allocations):
            raise ValueError('Bir ERP ödeme satırı birden fazla banka hareketine dağıtılamaz; ayrı ödeme satırları kullanın.')
        banks = {row.id: row for row in self.bank_transactions}
        for row in self.bank_transactions:
            original = banks.get(row.reversal_of_id)
            if original and original.direction == 'credit':
                raise ValueError('İade/ters kayıt asıl borç hareketine bağlanmalı; başka bir alacak hareketine bağlanamaz.')
        if not self.payments and not self.bank_transactions:
            raise ValueError('İncelenecek ödeme veya banka hareketi bulunmalı.')
        return self
