from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator
from procurement_legal.schemas import Context, Identifier, Money

Condition = Literal['met', 'not_met', 'unknown']


class Record(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('*', mode='before')
    @classmethod
    def plain_values(cls, value, info):
        if info.field_name == 'amount' and isinstance(value, bool):
            raise ValueError('Tutar mantıksal değer olamaz.')
        if info.field_name.endswith('_date') and value is not None:
            if isinstance(value, datetime) or not isinstance(value, date) and (not isinstance(value, str) or len(value) != 10):
                raise ValueError('Tarih YYYY-MM-DD biçiminde olmalıdır.')
        return value


class Increase(Record):
    id: Identifier
    decision_date: date
    amount: Money
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    status: Literal['approved', 'proposed', 'cancelled'] = 'proposed'
    reference: str = Field(default='', max_length=240)
    unforeseen_necessity: Condition = 'unknown'
    within_original_project: Condition = 'unknown'
    inseparable: Condition = 'unknown'
    same_contractor: Condition = 'unknown'
    conditions_reference: str = Field(default='', max_length=240)


class Transfer(Record):
    id: Identifier
    transfer_date: date
    reference: str = Field(default='', max_length=240)
    written_permission: Condition = 'unknown'
    permission_date: date | None = None
    permission_reference: str = Field(default='', max_length=240)
    compulsory_reason: Condition = 'unknown'
    initial_tender_qualifications: Condition = 'unknown'
    conditions_reference: str = Field(default='', max_length=240)


class Contract(Record):
    id: Identifier
    contract_date: date
    reference: str = Field(default='', max_length=240)
    contract_scope: Literal['included', 'exempt', 'unknown'] = 'unknown'
    scope_reference: str = Field(default='', max_length=240)
    procurement_method: Literal['tender', 'direct', 'unknown'] = 'unknown'
    subject: Literal['goods', 'services', 'construction', 'unknown'] = 'unknown'
    pricing: Literal['unit_price', 'lump_sum', 'mixed', 'unknown'] = 'unknown'
    amount: Money
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    amount_basis: Literal['original_contract_prices_excluding_vat', 'other', 'unknown'] = 'unknown'
    special_regime: Literal['none_declared', 'present', 'unknown'] = 'unknown'
    increases_complete: StrictBool = False
    transfer_documents_complete: StrictBool = False
    increases: list[Increase] = Field(default_factory=list, max_length=100)
    transfers: list[Transfer] = Field(default_factory=list, max_length=100)

    @model_validator(mode='after')
    def dates_and_identity(self):
        for records in (self.increases, self.transfers):
            if len({r.id for r in records}) != len(records):
                raise ValueError('Aynı tablodaki kayıt kimlikleri tekrar edemez.')
        if any(r.decision_date < self.contract_date for r in self.increases):
            raise ValueError('İş artışı sözleşmeden önce olamaz.')
        if any(r.transfer_date < self.contract_date for r in self.transfers):
            raise ValueError('Devir sözleşmeden önce olamaz.')
        return self


class ContractRequest(Record):
    format: Literal['procurement_contract_v1'] = 'procurement_contract_v1'
    context: Context
    provider: Literal['template', 'ollama'] = 'template'
    contracts: list[Contract] = Field(min_length=1, max_length=40)

    @model_validator(mode='after')
    def bounds(self):
        if len({c.id for c in self.contracts}) != len(self.contracts):
            raise ValueError('Sözleşme kimlikleri tekrar edemez.')
        if sum(len(c.increases) + len(c.transfers) for c in self.contracts) > 400:
            raise ValueError('En fazla 400 iş artışı/devir kaydı kullanılabilir.')
        for c in self.contracts:
            dates = [c.contract_date, *[r.decision_date for r in c.increases],
                     *[r.transfer_date for r in c.transfers], *[r.permission_date for r in c.transfers]]
            if any(d and d > self.context.audit_date for d in dates):
                raise ValueError('İnceleme tarihinden sonraki kayıt kullanılamaz.')
        return self
