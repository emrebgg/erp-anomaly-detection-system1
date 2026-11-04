"""Explicit annual budget owners, spending types, dated allocations and opinions."""
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator
from procurement_legal.schemas import Context, Identifier

Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=2, allow_inf_nan=False)]
Category = Literal['goods', 'services', 'works', 'unknown']
Answer = Literal['yes', 'no', 'unknown']


class Record(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('*', mode='before')
    @classmethod
    def plain_values(cls, value, info):
        if info.field_name in ('amount', 'approved_annual_total') and isinstance(value, bool):
            raise ValueError('Tutar mantıksal değer olamaz.')
        if info.field_name.endswith('_date') and value is not None:
            if isinstance(value, datetime) or not isinstance(value, date) and (not isinstance(value, str) or len(value) != 10):
                raise ValueError('Tarih YYYY-MM-DD biçiminde olmalıdır.')
        return value


class Appropriation(Record):
    id: Identifier
    effective_date: date
    amount: Money
    reference: str = Field(default='', max_length=500)
    start_of_day_confirmed: StrictBool = False


class Spending(Record):
    id: Identifier
    budget_owner_id: Identifier
    spending_unit_id: Identifier | None = None
    transaction_key: Identifier | None = None
    category: Category = 'unknown'
    spending_date: date
    amount: Money
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    procedure: Literal['negotiated_21f', 'direct_22d', 'other', 'unknown'] = 'unknown'
    purpose: Literal['ordinary', 'representation', 'unknown'] = 'unknown'
    representation_kind: Literal['accommodation', 'travel', 'subsistence', 'other', 'unknown'] = 'unknown'
    representation_reference: str = Field(default='', max_length=500)
    status: Literal['completed', 'pending', 'cancelled', 'reversal', 'unknown'] = 'unknown'
    vat_basis: Literal['excluding_vat', 'including_vat', 'unknown'] = 'unknown'
    reference: str = Field(default='', max_length=500)


class Opinion(Record):
    id: Identifier
    budget_owner_id: Identifier
    year: int = Field(strict=True, ge=2000, le=2100)
    category: Category = 'unknown'
    decision_date: date
    status: Literal['granted', 'denied', 'pending', 'unknown'] = 'unknown'
    authority: Literal['public_procurement_board', 'other', 'unknown'] = 'unknown'
    scope_matches: Answer = 'unknown'
    approved_annual_total: Money | None = None
    reference: str = Field(default='', max_length=500)
    scope_reference: str = Field(default='', max_length=500)
    before_same_day_spending_confirmed: StrictBool = False
    timing_reference: str = Field(default='', max_length=500)


class BudgetScope(Record):
    id: Identifier
    budget_owner_id: Identifier
    year: int = Field(strict=True, ge=2000, le=2100)
    category: Literal['goods', 'services', 'works']
    budget_holder_confirmed: Answer = 'unknown'
    budget_kind: Literal['public_budget', 'separate_revolving_fund', 'other', 'unknown'] = 'unknown'
    scope_reference: str = Field(default='', max_length=500)
    standard_regime: Answer = 'unknown'
    limit_location: Literal['metropolitan', 'other', 'unknown'] = 'unknown'
    location_reference: str = Field(default='', max_length=500)
    calculation_basis_reference: str = Field(default='', max_length=500)
    appropriations_complete: StrictBool = False
    spending_complete: StrictBool = False
    opinions_complete: StrictBool = False
    appropriations: list[Appropriation] = Field(default_factory=list, max_length=100)
    spending: list[Spending] = Field(default_factory=list, max_length=1000)
    opinions: list[Opinion] = Field(default_factory=list, max_length=100)

    @model_validator(mode='after')
    def unique_records(self):
        for table in ('appropriations', 'spending', 'opinions'):
            values = getattr(self, table)
            if len({r.id for r in values}) != len(values): raise ValueError(table+': kayıt kimlikleri benzersiz olmalı.')
        if any(row.effective_date.year != self.year for row in self.appropriations):
            raise ValueError('Ödenek tarihi bütçe yılı içinde olmalıdır.')
        return self


class BudgetRequest(Record):
    format: Literal['procurement_annual_budget_v1'] = 'procurement_annual_budget_v1'
    context: Context
    provider: Literal['template', 'ollama'] = 'template'
    scopes: list[BudgetScope] = Field(min_length=1, max_length=40)

    @model_validator(mode='after')
    def bounded_dates(self):
        if len({s.id for s in self.scopes}) != len(self.scopes): raise ValueError('Bütçe kimlikleri benzersiz olmalıdır.')
        keys = [(s.budget_owner_id, s.year, s.category) for s in self.scopes]
        if len(set(keys)) != len(keys): raise ValueError('Aynı idare/yıl/alım türü tek bütçe grubunda verilmelidir.')
        for scope in self.scopes:
            if scope.year > self.context.audit_date.year: raise ValueError('Gelecek bütçe yılı incelenemez.')
            dates = [r.effective_date for r in scope.appropriations]+[r.spending_date for r in scope.spending]+[r.decision_date for r in scope.opinions]
            if any(d > self.context.audit_date for d in dates): raise ValueError('Denetim tarihinden sonraki kayıt kullanılamaz.')
        return self
