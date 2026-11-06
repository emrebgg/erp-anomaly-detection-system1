"""Bounded operational input. Missing documents are not negative evidence."""
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator
from .line_schemas import OrderLine, InvoiceLine, ReceiptLine

Identifier = Annotated[str, Field(min_length=1, max_length=120, pattern=r'^\S(?:[^\r\n]*\S)?$')]
Money = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2, allow_inf_nan=False)]
Scope = Literal['included', 'exempt', 'unknown']


class Record(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('*', mode='before')
    @classmethod
    def no_bool_numbers_or_timestamp_dates(cls, value, info):
        if info.field_name in ('amount',) and isinstance(value, bool):
            raise ValueError('Tutar mantıksal değer olamaz.')
        if info.field_name in ('date', 'audit_date', 'approval_date', 'market_research_date',
                                'committee_appointment_date', 'committee_inspection_date', 'committee_notice_date') and value is not None:
            if isinstance(value, datetime) or (not isinstance(value, date) and (not isinstance(value, str) or len(value) != 10)):
                raise ValueError('Tarih YYYY-MM-DD biçiminde olmalı.')
        return value


class Context(Record):
    country: Literal['TR', 'foreign', 'unknown'] = 'unknown'
    institution_type: Literal['public_hospital', 'private_hospital', 'public_entity', 'private_company', 'unknown'] = 'unknown'
    procurement_scope: Scope = 'unknown'
    budget_scope: Scope = 'unknown'
    acceptance_scope: Scope = 'unknown'
    acceptance_scope_reference: str = Field(default='', max_length=500)
    scope_reference: str = Field(default='', max_length=500)
    audit_date: date
    data_origin: Literal['synthetic_demo', 'synthetic_model_evidence', 'user_supplied'] = 'user_supplied'

    @model_validator(mode='after')
    def consistent_scope(self):
        if self.institution_type in ('private_hospital', 'private_company') and self.budget_scope == 'included':
            raise ValueError('Özel kurum için 5018 kapsamı dahil seçilemez; kurum statüsünü doğrulayın.')
        return self


class Invoice(Record):
    id: Identifier
    buyer_id: Identifier
    supplier_id: Identifier
    invoice_no: Identifier | None = None
    date: date
    amount: Money
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    order_id: Identifier | None = None
    status: Literal['issued', 'cancelled', 'credit'] = 'issued'


class Payment(Record):
    id: Identifier
    invoice_id: Identifier
    date: date
    amount: Money
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    bank_reference: Identifier | None = None
    status: Literal['completed', 'pending', 'reversed'] = 'completed'
    kind: Literal['settlement', 'advance', 'unknown'] = 'unknown'


class Order(Record):
    id: Identifier
    buyer_id: Identifier
    supplier_id: Identifier
    date: date
    amount: Money
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    need_id: Identifier | None = None
    method: Literal['direct_22d', 'direct_22f', 'open', 'restricted', 'negotiated', 'other', 'unknown'] = 'unknown'
    status: Literal['active', 'cancelled'] = 'active'
    vat_basis: Literal['excluding_vat', 'including_vat', 'unknown'] = 'unknown'
    limit_location: Literal['metropolitan', 'other', 'unknown'] = 'unknown'
    limit_location_reference: str = Field(default='', max_length=500)
    direct_22d_branch: Literal['monetary', 'representation', 'unknown'] = 'unknown'
    special_limit_review: Literal['standard', 'special', 'unknown'] = 'unknown'
    limit_basis_reference: str = Field(default='', max_length=500)
    approval_reference: str = Field(default='', max_length=240)
    market_research_reference: str = Field(default='', max_length=240)
    procurement_documents_complete: StrictBool = False
    approval_date: date | None = None
    market_research_date: date | None = None
    medical_category: Literal['medicine', 'vaccine', 'serum', 'antiserum', 'blood', 'blood_product', 'orthosis', 'prosthesis', 'medical_consumable', 'test_consumable', 'device', 'non_medical', 'mixed', 'unknown'] = 'unknown'
    medical_22f_reason: Literal['non_stockable', 'emergency', 'patient_specific', 'test_consumable', 'other', 'unknown'] = 'unknown'
    medical_reason_reference: str = Field(default='', max_length=240)
    medical_conditions_recorded: StrictBool = False
    medical_stocking_condition: Literal['yes', 'no', 'unknown'] = 'unknown'
    medical_stocking_reference: str = Field(default='', max_length=240)
    medical_emergency_condition: Literal['yes', 'no', 'unknown'] = 'unknown'
    medical_emergency_reference: str = Field(default='', max_length=240)

    @model_validator(mode='after')
    def explicit_medical_conditions(self):
        if not self.medical_conditions_recorded and (
                self.medical_stocking_condition != 'unknown' or self.medical_emergency_condition != 'unknown'
                or self.medical_stocking_reference or self.medical_emergency_reference):
            raise ValueError('Ayrı tıbbi koşul bilgileri için koşul kaydını etkinleştirin; bilgiler sessizce atlanmaz.')
        return self


class Receipt(Record):
    id: Identifier
    order_id: Identifier
    date: date
    accepted: StrictBool
    committee_recorded: StrictBool = False
    # Counts describe active commission seats for this inspection, excluding reserves.
    # The upper bound is an intake limit, not a statutory commission-size limit.
    committee_appointed_count: Annotated[int, Field(strict=True, ge=0, le=199)] | None = None
    committee_chair: Literal['yes', 'no', 'unknown'] = 'unknown'
    committee_specialist: Literal['yes', 'no', 'unknown'] = 'unknown'
    committee_reserves: Literal['yes', 'no', 'unknown'] = 'unknown'
    committee_only_interim_inspectors: Literal['yes', 'no', 'unknown'] = 'unknown'
    committee_appointment_reference: str = Field(default='', max_length=240)
    committee_appointment_date: date | None = None
    committee_inspection_date: date | None = None
    committee_attending_count: Annotated[int, Field(strict=True, ge=0, le=199)] | None = None
    committee_attendance_reference: str = Field(default='', max_length=240)
    committee_notice_date: date | None = None
    committee_notice_reference: str = Field(default='', max_length=240)

    @model_validator(mode='after')
    def explicit_committee_record(self):
        if not self.committee_recorded and any(
                getattr(self, field) != definition.default
                for field, definition in type(self).model_fields.items()
                if field.startswith('committee_') and field != 'committee_recorded'):
            raise ValueError('Komisyon bilgileri için komisyon kaydını etkinleştirin; bilgiler sessizce atlanmaz.')
        if (self.committee_appointed_count is not None and self.committee_attending_count is not None
                and self.committee_attending_count > self.committee_appointed_count):
            raise ValueError('Katılan yetkili üye sayısı görevlendirilen aktif üye sayısını aşamaz; gözlemcileri saymayın.')
        return self


class ModelCase(Record):
    cohort: str = Field(max_length=40, pattern=r'^(synb2b|finrca)_[0-9]+$')
    identity: Identifier


class ReviewRequest(Record):
    context: Context
    invoices: list[Invoice] = Field(default_factory=list, max_length=200)
    payments: list[Payment] = Field(default_factory=list, max_length=200)
    orders: list[Order] = Field(default_factory=list, max_length=200)
    receipts: list[Receipt] = Field(default_factory=list, max_length=200)
    receipts_complete: StrictBool = False
    payments_complete: StrictBool = False
    exception_note: str = Field(default='', max_length=1000)
    provider: Literal['template', 'ollama'] = 'template'
    model_case: ModelCase | None = None
    order_lines: list[OrderLine] = Field(default_factory=list, max_length=400)
    invoice_lines: list[InvoiceLine] = Field(default_factory=list, max_length=400)
    receipt_lines: list[ReceiptLine] = Field(default_factory=list, max_length=400)
    order_lines_complete: StrictBool = False
    invoice_lines_complete: StrictBool = False
    receipt_lines_complete: StrictBool = False

    @model_validator(mode='after')
    def identities_and_dates(self):
        for table in ('invoices', 'payments', 'orders', 'receipts', 'order_lines', 'invoice_lines', 'receipt_lines'):
            rows = getattr(self, table)
            if len({r.id for r in rows}) != len(rows):
                raise ValueError(f'{table}: kayıt kimlikleri benzersiz olmalı.')
            if any(r.date > self.context.audit_date for r in rows if hasattr(r, 'date')):
                raise ValueError(f'{table}: denetim tarihinden sonraki kayıt kullanılamaz.')
        invoices = {r.id: r for r in self.invoices}
        orders = {r.id: r for r in self.orders}
        for invoice in self.invoices:
            order = orders.get(invoice.order_id)
            if order and (order.buyer_id != invoice.buyer_id or order.supplier_id != invoice.supplier_id):
                raise ValueError('Fatura ile siparişin alıcı/satıcı bağlantısı tutarsız.')
        for order in self.orders:
            if any(d and d > self.context.audit_date for d in (order.approval_date, order.market_research_date)):
                raise ValueError('Onay ve araştırma belgeleri denetim tarihinden sonra olamaz.')
        for receipt in self.receipts:
            if any(d and d > self.context.audit_date for d in (receipt.committee_appointment_date,
                    receipt.committee_inspection_date, receipt.committee_notice_date)):
                raise ValueError('Komisyon belgeleri ve muayene tarihi denetim tarihinden sonra olamaz.')
        for line in self.invoice_lines:
            if line.kind != 'credit' and (line.credit_for_line_id or line.credit_effect != 'unknown'):
                raise ValueError('Asıl kalem bağlantısı yalnız alacak kaleminde kullanılabilir.')
        for payment in self.payments:
            invoice = invoices.get(payment.invoice_id)
            if invoice and payment.date < invoice.date and payment.kind == 'settlement':
                raise ValueError('Fatura öncesi ödeme için avans veya bilinmiyor türünü kullanın.')
        return self
