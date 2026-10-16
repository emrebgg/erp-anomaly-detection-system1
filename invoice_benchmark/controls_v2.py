"""Development refinement: legal-name abbreviations and missing purchase orders.

No labels, expected reasons, scenario descriptions or upstream matcher code
are consulted. Review means an exception, never a fraud conclusion.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from difflib import SequenceMatcher
import re

ZERO = Decimal('0')
CENT = Decimal('0.01')
TOLERANCE = Decimal('0.02')


def money(value):
    try:
        number = Decimal(str(value if value is not None else '0'))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError('Invalid invoice numeric field') from exc
    if not number.is_finite():
        raise ValueError('Nonfinite invoice numeric field')
    return number


def norm(value):
    return re.sub(r'[^a-z0-9]', '', str(value or '').casefold())



def vendor_norm(value):
    # Generic legal-form and industry abbreviations; no company-specific alias.
    aliases = {'lab': 'laboratory', 'labs': 'laboratory', 'ltd': 'limited',
               'co': 'company', 'corp': 'corporation', 'inc': 'incorporated'}
    tokens = re.findall(r'[^\W_]+', str(value or '').casefold())
    return ''.join(aliases.get(token, token) for token in tokens)


def vendor_similarity(left, right):
    return SequenceMatcher(None, vendor_norm(left), vendor_norm(right)).ratio()


def po_key(value):
    key = norm(value)
    return key[2:] if key.startswith('po') else key


def similarity(left, right):
    return SequenceMatcher(None, norm(left), norm(right)).ratio()


def align_lines(invoice_lines, po_lines):
    selected, unused = [], set(range(len(po_lines)))
    for line in invoice_lines:
        candidates = []
        for index in unused:
            other = po_lines[index]
            exact_sku = bool(line.get('sku') and other.get('sku') and norm(line['sku']) == norm(other['sku']))
            score = 1.0 if exact_sku else similarity(line.get('description'), other.get('description'))
            candidates.append((score, -index, index))
        best = max(candidates) if candidates else None
        if best is None or best[0] < .55:
            selected.append((line, None))
        else:
            unused.remove(best[2])
            selected.append((line, po_lines[best[2]]))
    return selected


def infer_po(invoice, orders):
    ranked = []
    for order in orders:
        vendor = vendor_similarity(invoice.get('vendor'), order.get('vendor'))
        if vendor < .85 or str(invoice.get('currency', '')).upper() != str(order.get('currency', '')).upper():
            continue
        aligned = align_lines(invoice.get('line_items', []), order.get('lines', []))
        if not aligned or any(other is None for _, other in aligned):
            continue
        line_score = sum(similarity(line.get('description'), other.get('description')) for line, other in aligned) / len(aligned)
        price_score = sum(abs(money(line['unit_price']) - money(other['unit_price'])) <= max(abs(money(other['unit_price'])) * Decimal('.02'), Decimal('.05'))
                          for line, other in aligned) / len(aligned)
        ranked.append((.4 * vendor + .4 * line_score + .2 * price_score, str(order['po_number']), order))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    if not ranked or ranked[0][0] < .8 or (len(ranked) > 1 and ranked[0][0] - ranked[1][0] < .1):
        return None
    return ranked[0][2]


def score_controls(records, purchase_orders, receipts):
    orders = {po_key(order['po_number']): order for order in purchase_orders}
    if len(orders) != len(purchase_orders):
        raise ValueError('Ambiguous normalized purchase-order identities')
    received = defaultdict(lambda: ZERO)
    for receipt in receipts:
        for line in receipt.get('lines', []):
            received[(po_key(receipt['po_number']), str(line['line_no']))] += money(line['quantity'])
    committed, submitted, previous = defaultdict(lambda: ZERO), set(), []
    outputs = []
    for record in records:
        invoice = record['invoice']
        findings, reject = [], False

        def add(code, title, meaning, evidence, fatal=False):
            nonlocal reject
            if code not in {item['code'] for item in findings}:
                findings.append({'code': code, 'title': title, 'meaning': meaning, 'evidence': evidence})
            reject |= fatal

        vendor, number = vendor_norm(invoice.get('vendor')), norm(invoice.get('invoice_number'))
        currency = str(invoice.get('currency') or '').upper()
        total, subtotal, discount, tax = (money(invoice.get(name)) for name in ('total', 'subtotal', 'discount', 'tax'))
        identity = (vendor, number)
        if not vendor or not number or not currency or not invoice.get('line_items'):
            add('MISSING_REQUIRED_FIELD', 'Zorunlu alan eksik', 'Satıcı, fatura numarası, para birimi ve en az bir kalem gerekir.', {})
        if vendor and number and identity in submitted:
            add('DUPLICATE_INVOICE', 'Mükerrer fatura numarası', 'Aynı normalize satıcı ve fatura numarası daha önce işlendi.',
                {'vendor': invoice.get('vendor'), 'invoice_number': invoice.get('invoice_number')}, True)
        try:
            issued = date.fromisoformat(str(invoice.get('invoice_date')))
            due = date.fromisoformat(str(invoice.get('due_date')))
            if due < issued:
                add('DUE_DATE_BEFORE_INVOICE', 'Vade fatura tarihinden önce', 'Tarih tutarsızlığı incelenmeli.',
                    {'invoice_date': str(issued), 'due_date': str(due)})
        except (ValueError, TypeError):
            issued = None
            add('INVALID_INVOICE_DATE', 'Tarih değerlendirilemiyor', 'Geçerli fatura ve vade tarihleri gerekir.', {})
        for prior in previous:
            if (issued is not None and prior['date'] is not None and prior['vendor'] == vendor
                    and prior['number'] != number and prior['currency'] == currency
                    and abs((issued - prior['date']).days) <= 14 and abs(total - prior['total']) <= TOLERANCE):
                add('POSSIBLE_DUPLICATE', 'Yakın mükerrer adayı', 'Aynı satıcı, para birimi ve tutar son 14 gün içindeki başka faturada var.',
                    {'previous_record_id': prior['record_id'], 'total': str(total)})
        summed = ZERO
        for line in invoice.get('line_items', []):
            quantity, price, amount = (money(line.get(key)) for key in ('quantity', 'unit_price', 'amount'))
            calculated = (quantity * price).quantize(CENT, rounding=ROUND_HALF_UP)
            summed += amount
            if abs(amount - calculated) > TOLERANCE:
                add('LINE_AMOUNT_MISMATCH', 'Kalem tutarı uyuşmuyor', 'Miktar × birim fiyat ile yazılı kalem tutarı farklı.',
                    {'description': line.get('description'), 'printed': str(amount), 'calculated': str(calculated)})
            if quantity <= 0 or price < 0:
                add('INVALID_LINE_VALUE', 'Kalem değerini inceleyin', 'Bu pozitif fatura kontrolünde miktar pozitif, birim fiyat negatif olmayan değer olmalıdır; kredi/iade ayrı değerlendirilir.',
                    {'quantity': str(quantity), 'unit_price': str(price)})
        if abs(summed - subtotal) > TOLERANCE:
            add('SUBTOTAL_MISMATCH', 'Ara toplam uyuşmuyor', 'Yazılı kalem tutarlarının toplamı ara toplamdan farklı.',
                {'sum_of_lines': str(summed), 'subtotal': str(subtotal)})
        calculated_total = subtotal - discount + tax
        if abs(total - calculated_total) > TOLERANCE:
            add('TOTAL_MISMATCH', 'Genel toplam uyuşmuyor', 'Ara toplam − iskonto + vergi ile genel toplam farklı.',
                {'printed_total': str(total), 'calculated_total': str(calculated_total)})
        if invoice.get('po_number'):
            order = orders.get(po_key(invoice['po_number']))
        else:
            order = infer_po(invoice, purchase_orders)
            add('PO_MISSING', 'Faturada sipariş numarası eksik',
                'Olası sipariş eşleştirmesi belge üzerindeki eksik numaranın yerine geçmez; manuel doğrulama gerekir.',
                {'suggested_po_number': order.get('po_number') if order else None})
        matched = []
        if order is None:
            add('PO_NOT_FOUND', 'Sipariş bulunamadı', 'Yazılı sipariş yok veya eksik numaradan güvenilir tek sipariş çıkarılamadı.',
                {'po_number': invoice.get('po_number')})
        else:
            if vendor_similarity(invoice.get('vendor'), order.get('vendor')) < .85:
                add('VENDOR_MISMATCH', 'Sipariş satıcısı uyuşmuyor', 'Fatura satıcısı sipariş satıcısıyla yeterince benzer değil.',
                    {'invoice_vendor': invoice.get('vendor'), 'po_vendor': order.get('vendor')}, True)
            if currency != str(order.get('currency', '')).upper():
                add('CURRENCY_MISMATCH', 'Para birimi uyuşmuyor', 'Fatura ve siparişin para birimleri farklı.',
                    {'invoice_currency': currency, 'po_currency': order.get('currency')})
            matched = align_lines(invoice.get('line_items', []), order.get('lines', []))
            for line, po_line in matched:
                if po_line is None:
                    add('UNMATCHED_LINE', 'Siparişte eşleşmeyen kalem', 'Kalem için kullanılmamış yeterince benzer sipariş satırı yok.',
                        {'description': line.get('description')})
                    continue
                key = (po_key(order['po_number']), str(po_line['line_no']))
                prior_quantity = committed[key]
                quantity, ordered, price, po_price = (money(line['quantity']), money(po_line['quantity']), money(line['unit_price']), money(po_line['unit_price']))
                cumulative = prior_quantity + quantity
                if price - po_price > max(abs(po_price) * Decimal('.02'), Decimal('.05')):
                    add('PRICE_VARIANCE', 'Sipariş fiyatı aşılıyor', 'Birim fiyat siparişi yüzde 2 veya 0,05 mutlak toleransın ötesinde aşıyor.',
                        {'invoice_unit_price': str(price), 'po_unit_price': str(po_price)})
                if cumulative > ordered:
                    add('QUANTITY_EXCEEDS_PO', 'Sipariş miktarı aşılıyor', 'Bu fatura ve önceki reddedilmemiş faturalar sipariş miktarını aşıyor.',
                        {'cumulative': str(cumulative), 'ordered': str(ordered)}, True)
                if order.get('receipt_required') and cumulative > received[key]:
                    add('QUANTITY_EXCEEDS_RECEIPT', 'Mal kabul miktarı yetersiz', 'Kümülatif fatura miktarı kayıtlı mal kabulü aşıyor.',
                        {'cumulative': str(cumulative), 'received': str(received[key])})
        decision = 'reject' if reject else ('needs_review' if findings else 'auto_approve')
        outputs.append({'record_id': record['record_id'], 'decision': decision, 'findings': findings})
        if decision != 'reject':
            if vendor and number:
                submitted.add(identity)
            previous.append({'vendor': vendor, 'number': number, 'currency': currency, 'total': total,
                             'date': issued, 'record_id': record['record_id']})
            if order is not None:
                for line, po_line in matched:
                    if po_line is not None:
                        committed[(po_key(order['po_number']), str(po_line['line_no']))] += money(line['quantity'])
    return outputs
