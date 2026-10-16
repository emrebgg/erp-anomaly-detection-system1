"""Stateless operational invoice checks; no labels, training or benchmark updates."""
from __future__ import annotations

from copy import deepcopy
from datetime import date
from decimal import Decimal, localcontext
import hashlib
from pathlib import Path
import re
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator

from .controls_v2 import po_key, score_controls
from .integrity import json_bytes
from .source import digest

ENGINE_SHA256 = '0b7a2284bcdd78b7a4e88cdb03a65bdcdcbe490640f5d8195e714a4ce7c7d5fb'
ADAPTER_SHA256 = digest(Path(__file__))
MoneyText = Annotated[str, StringConstraints(pattern=r'^-?[0-9]{1,12}(\.[0-9]{1,4})?$', max_length=18)]
ShortText = Annotated[str, StringConstraints(max_length=160)]
Identity = Annotated[str, StringConstraints(min_length=1, max_length=100, strip_whitespace=True)]
Currency = Annotated[str, StringConstraints(pattern=r'^[A-Za-z]{3}$')]


def _iso_date(value):
    if not isinstance(value, date) and (not isinstance(value, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value)):
        raise ValueError('Tarih YYYY-MM-DD biçiminde metin olmalı.')
    return value


ISODate = Annotated[date, BeforeValidator(_iso_date)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class InvoiceLine(InputModel):
    description: ShortText
    sku: ShortText | None = None
    quantity: MoneyText
    unit_price: MoneyText
    amount: MoneyText


class Invoice(InputModel):
    vendor: ShortText
    invoice_number: ShortText
    invoice_date: ISODate
    due_date: ISODate
    po_number: Identity | None = None
    currency: Currency
    line_items: list[InvoiceLine] = Field(min_length=1, max_length=20)
    subtotal: MoneyText
    discount: MoneyText
    tax: MoneyText
    total: MoneyText


class OrderLine(InputModel):
    line_no: int = Field(strict=True, ge=1, le=100000)
    description: ShortText
    sku: ShortText | None = None
    quantity: MoneyText
    unit_price: MoneyText


class PurchaseOrder(InputModel):
    po_number: Identity
    vendor: ShortText
    currency: Currency
    receipt_required: bool = Field(strict=True)
    lines: list[OrderLine] = Field(min_length=1, max_length=20)


class ReceiptLine(InputModel):
    line_no: int = Field(strict=True, ge=1, le=100000)
    quantity: MoneyText


class Receipt(InputModel):
    receipt_id: Identity
    po_number: Identity
    date: ISODate
    lines: list[ReceiptLine] = Field(min_length=1, max_length=20)


class LiveInvoiceRequest(InputModel):
    scope: Literal['invoice_only', 'purchase_matching']
    as_of: ISODate
    invoice: Invoice
    history: list[Invoice] = Field(default_factory=list, max_length=5)
    purchase_orders: list[PurchaseOrder] = Field(default_factory=list, max_length=10)
    receipts: list[Receipt] = Field(default_factory=list, max_length=40)

    @model_validator(mode='after')
    def coherent_context(self):
        if any(item.invoice_date > self.as_of for item in [*self.history, self.invoice]):
            raise ValueError('Fatura tarihi inceleme tarihinden sonra olamaz.')
        if any(item.date > self.as_of for item in self.receipts):
            raise ValueError('Gelecekteki mal kabul kaydı kullanılamaz.')
        for prior in self.history:
            if (any(Decimal(getattr(prior, name)) < 0 for name in ('subtotal', 'discount', 'tax', 'total'))
                    or Decimal(prior.discount) > Decimal(prior.subtotal)
                    or any(Decimal(line.quantity) <= 0 or Decimal(line.unit_price) < 0 or Decimal(line.amount) < 0
                           for line in prior.line_items)):
                raise ValueError('Geçmiş bağlamı yalnız pozitif faturalar içindir; kredi/iade kayıtları bu akışa eklenemez.')
        if self.scope == 'invoice_only' and (self.purchase_orders or self.receipts):
            raise ValueError('Belge kontrolünde sipariş/mal kabul bağlamını boş bırakın veya satın alma kapsamını seçin.')
        orders = {po_key(item.po_number): item for item in self.purchase_orders}
        if len(orders) != len(self.purchase_orders) or any(not key for key in orders):
            raise ValueError('Normalize sipariş numaraları boş veya tekrarlı olamaz.')
        for order in self.purchase_orders:
            if len({line.line_no for line in order.lines}) != len(order.lines):
                raise ValueError('Bir siparişte aynı satır numarası tekrarlanamaz.')
            if any(Decimal(line.quantity) <= 0 or Decimal(line.unit_price) < 0 for line in order.lines):
                raise ValueError('Sipariş bağlamında miktar pozitif, birim fiyat negatif olmayan değer olmalı.')
        receipt_ids = {item.receipt_id.casefold() for item in self.receipts}
        if len(receipt_ids) != len(self.receipts):
            raise ValueError('Mal kabul kimlikleri tekrarlanamaz.')
        for receipt in self.receipts:
            order = orders.get(po_key(receipt.po_number))
            allowed = {line.line_no for line in order.lines} if order else set()
            actual = [line.line_no for line in receipt.lines]
            if len(set(actual)) != len(actual) or not set(actual).issubset(allowed):
                raise ValueError('Mal kabul satırları tekil olmalı ve verilen siparişe bağlı olmalı.')
            if any(Decimal(line.quantity) < 0 for line in receipt.lines):
                raise ValueError('Bu pozitif fatura kontrolünde mal kabul miktarı negatif olamaz.')
        if sum(len(item.lines) for item in self.receipts) > 200:
            raise ValueError('Mal kabul bağlamı en fazla 200 satır olabilir.')
        return self


DOCUMENT_CODES = {'MISSING_REQUIRED_FIELD', 'DUPLICATE_INVOICE', 'POSSIBLE_DUPLICATE',
                  'DUE_DATE_BEFORE_INVOICE', 'INVALID_INVOICE_DATE', 'LINE_AMOUNT_MISMATCH',
                  'INVALID_LINE_VALUE', 'SUBTOTAL_MISMATCH', 'TOTAL_MISMATCH'}


def analyze(payload: LiveInvoiceRequest):
    if digest(Path(__file__)) != ADAPTER_SHA256:
        raise RuntimeError('Canlı kontrol kodu yüklendikten sonra değişti; sunucuyu yeniden başlatın.')
    engine_hash = digest(Path(__file__).with_name('controls_v2.py'))
    if engine_hash != ENGINE_SHA256:
        raise RuntimeError('Canlı kontrol motoru sabitlenen sürümle uyuşmuyor.')
    data = payload.model_dump(mode='json')
    # History order means prior submissions, not inferred invoice-date order.
    # The caller supplies this context; no benchmark fixture or label is loaded.
    records = [{'record_id': f'history-{index + 1}', 'invoice': item}
               for index, item in enumerate(data['history'])]
    records.append({'record_id': 'current', 'invoice': data['invoice']})
    with localcontext() as context:
        context.prec = 50  # exact bounded decimal multiplication before cent rounding
        result = score_controls(records, data['purchase_orders'], data['receipts'])[-1]
    findings = result['findings']
    # This adapter is for positive invoices; credits/surcharges need their own
    # declared policy. Keep the frozen conformance engine byte-identical.
    monetary_findings = []
    for field in ('subtotal', 'discount', 'tax', 'total'):
        if Decimal(data['invoice'][field]) < 0:
            monetary_findings.append({'code': 'NEGATIVE_' + field.upper(), 'title': 'Negatif parasal alanı inceleyin',
                                      'meaning': 'Bu akış pozitif faturalar içindir; negatif iskonto, vergi veya toplam ayrı belge bağlamı gerektirir.',
                                      'evidence': {'field': field, 'value': data['invoice'][field]}})
    if Decimal(data['invoice']['discount']) > Decimal(data['invoice']['subtotal']) >= 0:
        monetary_findings.append({'code': 'DISCOUNT_EXCEEDS_SUBTOTAL', 'title': 'İskonto ara toplamı aşıyor',
                                  'meaning': 'Pozitif fatura kapsamındaki iskonto tutarını doğrulayın.',
                                  'evidence': {'discount': data['invoice']['discount'], 'subtotal': data['invoice']['subtotal']}})
    if payload.scope == 'invoice_only':
        findings = [item for item in findings if item['code'] in DOCUMENT_CODES]
        findings += monetary_findings
        decision = ('reject' if any(item['code'] == 'DUPLICATE_INVOICE' for item in findings)
                    else 'needs_review' if findings else 'auto_approve')
    else:
        findings += monetary_findings
        decision = 'needs_review' if monetary_findings and result['decision'] == 'auto_approve' else result['decision']
    not_checked = ['PDF/OCR ve kaynak belgenin gerçekliği', 'Vergi oranının/mevzuatın doğruluğu',
                   'Gerçek hile, ödeme yetkisi veya banka hesabı doğrulaması',
                   'Satış siparişi, sevkiyat ve müşteri tahsilatı eşleştirmesi']
    if payload.scope == 'invoice_only':
        not_checked.append('Sipariş fiyatı/miktarı ve mal kabul uyumu')
    if not payload.history:
        not_checked.append('Geçmiş verilmedi: mükerrerlik ve önceki faturaların kümülatif etkisi sınanamaz')
    return {'scope': payload.scope, 'as_of': data['as_of'], 'decision': decision, 'findings': findings,
            'history_records': len(payload.history), 'input_sha256': hashlib.sha256(json_bytes(data)).hexdigest(),
            'engine_sha256': engine_hash, 'adapter_sha256': ADAPTER_SHA256,
            'rule_version': 'invoice_controls_v2 + live_positive_invoice_policy', 'system2_used': False,
            'precision': None, 'recall': None, 'not_checked': not_checked,
            'interpretation': 'Bu sonuç yalnız verilen alanlar ve bağlamdaki kuralları açıklar. '
                              'Bulgu olmaması hilesizlik veya otomatik ödeme onayı değildir. '
                              'Geçmiş, önceki gönderim sırasıyla ve kullanıcı tarafından sağlandığı haliyle kullanılır.'}


def examples():
    """Authored teaching inputs, never a benchmark or an accuracy estimate."""
    invoice = {'vendor': 'Demo Üretim A.Ş.', 'invoice_number': 'DEMO-101', 'invoice_date': '2026-10-01',
               'due_date': '2026-10-31', 'po_number': None, 'currency': 'TRY',
               'line_items': [{'description': 'Metal bağlantı parçası', 'sku': 'P-100',
                               'quantity': '10', 'unit_price': '100', 'amount': '1000'}],
               'subtotal': '1000', 'discount': '0', 'tax': '200', 'total': '1200'}
    base = {'scope': 'invoice_only', 'as_of': '2026-10-16', 'invoice': invoice,
            'history': [], 'purchase_orders': [], 'receipts': []}
    items = []

    def add(identity, name, description, payload):
        LiveInvoiceRequest.model_validate(payload)
        items.append({'id': identity, 'name': name, 'description': description, 'payload': deepcopy(payload)})

    add('normal', 'Tutarlı fatura', 'Miktar × fiyat, ara toplam ve genel toplam tutarlı. Sipariş bağlamı kullanılmaz.', base)
    changed = deepcopy(base)
    changed['invoice']['total'] = '1800'
    add('total', 'Genel toplam farkı', 'Aynı fatura alanlarında genel toplam değiştirilmiş öğretici örnek.', changed)
    changed = deepcopy(base)
    changed['invoice']['line_items'][0]['quantity'] = '15'
    add('quantity', 'Kalem hesabı farkı', 'Miktar değiştirilmiş, yazılı kalem tutarı korunmuş öğretici örnek.', changed)
    changed = deepcopy(base)
    changed['history'] = [deepcopy(invoice)]
    add('duplicate', 'Tekrar gönderilen fatura', 'Aynı fatura önceki gönderim bağlamında da bulunuyor. Kayıt saklanmaz.', changed)
    purchase = deepcopy(base)
    purchase['scope'] = 'purchase_matching'
    purchase['invoice']['po_number'] = 'PO-1'
    purchase['purchase_orders'] = [{'po_number': 'PO-1', 'vendor': invoice['vendor'], 'currency': 'TRY',
                                   'receipt_required': True, 'lines': [{'line_no': 1, 'description': 'Metal bağlantı parçası',
                                     'sku': 'P-100', 'quantity': '10', 'unit_price': '100'}]}]
    purchase['receipts'] = [{'receipt_id': 'GR-1', 'po_number': 'PO-1', 'date': '2026-10-02',
                             'lines': [{'line_no': 1, 'quantity': '10'}]}]
    changed = deepcopy(purchase)
    changed['invoice'].update(subtotal='1300', tax='260', total='1560')
    changed['invoice']['line_items'][0].update(unit_price='130', amount='1300')
    add('price', 'Sipariş fiyatı farkı', 'Satın alma örneği: aritmetik tutarlı, fatura birim fiyatı siparişten yüksek.', changed)
    changed = deepcopy(purchase)
    changed['receipts'][0]['lines'][0]['quantity'] = '5'
    add('receipt', 'Mal kabul miktarı farkı', 'Satın alma örneği: fatura miktarı sağlanan mal kabul miktarından fazla.', changed)
    return {'kind': 'authored_illustrative_inputs_not_accuracy_evaluation', 'items': items}
