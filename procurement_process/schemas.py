from datetime import date
import re

from pydantic import Field, StrictBool, field_validator, model_validator
from procurement_legal.schemas import Record, ReviewRequest


class ProcessOptions(Record):
    reference: ReviewRequest | None = None
    calibration_start: date | None = None
    order_before_invoice: StrictBool = False
    acceptance_before_settlement: StrictBool = False
    invoice_before_settlement: StrictBool = False

    @field_validator('calibration_start', mode='before')
    @classmethod
    def explicit_date(cls, value):
        if value is not None and type(value) is not date and (type(value) is not str or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value)):
            raise ValueError('Kalibrasyon başlangıcı YYYY-MM-DD olmalı.')
        return value

    @model_validator(mode='after')
    def reference_contract(self):
        if (self.reference is None) != (self.calibration_start is None):
            raise ValueError('Geçmiş kayıtlar ve kalibrasyon başlangıcı birlikte verilmelidir.')
        if self.reference and (self.reference.model_case is not None or self.reference.provider != 'template'):
            raise ValueError('Referans yalnız açık ERP kayıtlarını kullanır; model aktarımı veya LLM çağrısı içeremez.')
        return self
