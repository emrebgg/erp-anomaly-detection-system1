from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator
from procurement_legal.schemas import Context, Identifier


class Record(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    @field_validator('*',mode='before')
    @classmethod
    def plain_dates(cls,value,info):
        if info.field_name.endswith('_date') and value is not None:
            if isinstance(value,datetime) or not isinstance(value,date) and (not isinstance(value,str) or len(value)!=10):
                raise ValueError('Tarih YYYY-MM-DD biçiminde olmalıdır.')
        return value


class Notice(Record):
    recipient_id: Identifier
    notice_date: date | None = None
    reference: str = Field(default='',max_length=240)


class Tender(Record):
    id: Identifier
    procedure: Literal['open','restricted','negotiated_21b','negotiated_21c','negotiated_other','direct_22d','direct_22f','unknown']='unknown'
    approval_date: date | None = None
    approval_reference: str = Field(default='',max_length=240)
    contract_date: date | None = None
    contract_reference: str = Field(default='',max_length=240)
    participant_count: int = Field(default=1,strict=True,ge=1,le=200)
    notifications_complete: StrictBool = False
    special_regime: Literal['none_declared','present','unknown']='unknown'
    complaint_status: Literal['none_declared','pending','unknown']='unknown'
    notices: list[Notice] = Field(default_factory=list,max_length=200)
    @model_validator(mode='after')
    def unique_recipients(self):
        if len({n.recipient_id for n in self.notices})!=len(self.notices): raise ValueError('Bildirim muhatapları tekrar edemez.')
        return self


class TenderRequest(Record):
    format: Literal['procurement_tender_v1']='procurement_tender_v1'
    context: Context
    provider: Literal['template','ollama']='template'
    tenders: list[Tender] = Field(min_length=1,max_length=40)
    @model_validator(mode='after')
    def bounded_dates(self):
        if len({t.id for t in self.tenders})!=len(self.tenders): raise ValueError('İhale kimlikleri tekrar edemez.')
        if sum(len(t.notices) for t in self.tenders)>400: raise ValueError('Toplam bildirim sınırı 400 kayıttır.')
        for t in self.tenders:
            dates=[t.approval_date,t.contract_date,*[n.notice_date for n in t.notices]]
            if any(d and d>self.context.audit_date for d in dates): raise ValueError('İnceleme tarihinden sonraki kayıt kullanılamaz.')
        return self
