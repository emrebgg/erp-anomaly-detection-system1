"""Explicit quantity-credit links. A credit never implies returned goods or cash."""
from collections import defaultdict
from decimal import Decimal

CREDIT_TITLE = {'line_credit': 'Alacak notu ve asıl kalem bağlantısı'}


def is_credit(row, invoices):
    invoice = invoices.get(row.invoice_id)
    return row.kind == 'credit' or (invoice is not None and invoice.status == 'credit')


def affects(row, line, invoices, order_lines, lines, orders, on=None):
    invoice = invoices.get(row.invoice_id)
    if invoice and (invoice.status == 'cancelled' or (on and invoice.date > on)):
        return False
    targets = {row.order_line_id} if row.order_line_id in order_lines else set()
    original = lines.get(row.credit_for_line_id)
    if original and original.order_line_id in order_lines:
        targets.add(original.order_line_id)
    if targets:
        return line.id in targets
    if invoice and invoice.order_id:
        return invoice.order_id == line.order_id
    order = orders.get(line.order_id)
    if invoice and order and (invoice.buyer_id != order.buyer_id or invoice.supplier_id != order.supplier_id):
        return False
    return True  # No scoped link exists; do not guess an unrelated parent.


def header_affects(invoice, line, orders, on=None):
    if invoice.status != 'credit' or (on and invoice.date > on):
        return False
    if invoice.order_id:
        return invoice.order_id == line.order_id
    order = orders.get(line.order_id)
    return not order or (invoice.buyer_id == order.buyer_id and invoice.supplier_id == order.supplier_id)


def plan_credits(body):
    invoices = {r.id: r for r in body.invoices}; orders = {r.id: r for r in body.orders}
    order_lines = {r.id: r for r in body.order_lines}; lines = {r.id: r for r in body.invoice_lines}
    credit_rows = [r for r in body.invoice_lines if is_credit(r, invoices)
                   and (r.invoice_id not in invoices or invoices[r.invoice_id].status != 'cancelled')]
    grouped = defaultdict(list); pending, checks = [], []
    valid = set()
    for row in credit_rows:
        inv = invoices.get(row.invoice_id); original = lines.get(row.credit_for_line_id)
        source = invoices.get(original.invoice_id) if original else None
        ol = order_lines.get(row.order_line_id); order = orders.get(ol.order_id) if ol else None
        keys = [('invoice_lines', row.id)]
        if inv: keys.append(('invoices', inv.id))
        if original: keys.append(('invoice_lines', original.id))
        if source: keys.append(('invoices', source.id))
        if ol: keys.append(('order_lines', ol.id))
        if order: keys.append(('orders', order.id))
        linked = (inv and inv.status == 'credit' and row.kind == 'credit' and row.credit_effect == 'quantity_correction' and original and original.id != row.id
                  and original.kind == 'charge' and not original.credit_for_line_id and source and source.status == 'issued'
                  and ol and order and order.status == 'active'
                  and row.order_line_id == original.order_line_id and inv.order_id == source.order_id == order.id
                  and (inv.buyer_id, inv.supplier_id) == (source.buyer_id, source.supplier_id) == (order.buyer_id, order.supplier_id)
                  and row.product_id == original.product_id == ol.product_id and row.unit == original.unit == ol.unit
                  and row.currency == original.currency == inv.currency == source.currency and inv.date >= source.date
                  and row.unit_price == original.unit_price and row.price_basis != 'unknown' and row.price_basis == original.price_basis)
        if not linked:
            pending.append(row)
            checks.append({'control': 'line_credit', 'status': 'insufficient_evidence',
                'observation': 'Alacak kaleminin asıl fatura ve sipariş kalemine bağlantısı doğrulanamadı.',
                'evidence_keys': keys, 'values': [('Alacak bağlantısı', 'Asıl belge zinciri doğrulanamadı')],
                'dates': [inv.date] if inv else [], 'missing_information': ['Miktar düzeltmesi türü, asıl fatura kalemi, aynı taraf/ürün/birim/para birimi/fiyat/KDV esası ve alacak tarihi'],
                'alternative_explanations': ['Farklı bir belgeye ait düzeltme, eksik aktarım veya fiyat düzeltmesi olabilir.']})
        else:
            grouped[original.id].append((row, inv, source, ol, keys))
    for original_id, rows in grouped.items():
        original = lines[original_id]; total = sum((r.quantity for r, *_ in rows), Decimal(0))
        excess = total > original.quantity
        if excess:
            pending.extend(r for r, *_ in rows)
        else:
            valid.update(r.id for r, *_ in rows)
        checks.append({'control': 'line_credit', 'status': 'review_candidate' if excess else 'no_signal',
            'observation': 'Bağlı alacak miktarı asıl fatura kaleminin miktarını aşıyor.' if excess else 'Bağlı alacak miktarı asıl kalem sınırı içinde.',
            'evidence_keys': list(dict.fromkeys(k for *_, keys in rows for k in keys)),
            'values': [('Asıl fatura kalemi miktarı', f'{original.quantity} {original.unit}'),
                       ('Bağlı alacak miktarı toplamı', f'{total} {original.unit}')],
            'dates': [inv.date for _, inv, *_ in rows],
            'missing_information': ['Asıl alacak belgeleri, iptal ve tekrar kayıtlarının mutabakatı'],
            'alternative_explanations': ['Aynı düzeltme birden çok aktarılmış olabilir; mal iadesi veya nakit iadesi bu bağlantıdan çıkarılmaz.']})
    empty_headers = [i for i in body.invoices if i.status == 'credit' and not any(l.invoice_id == i.id for l in body.invoice_lines)]
    for inv in empty_headers:
        checks.append({'control': 'line_credit', 'status': 'insufficient_evidence',
            'observation': 'Alacak belgesinin kalemleri ve asıl belge bağlantısı bu aktarımda yok.',
            'evidence_keys': [('invoices', inv.id)], 'values': [('Alacak belgesi tarihi', str(inv.date))],
            'dates': [inv.date], 'missing_information': ['Alacak kalemleri, düzeltme türü ve asıl fatura kalemi'],
            'alternative_explanations': ['Belge ayrı bir siparişe veya yalnız fiyat düzeltmesine ait olabilir.']})
    return {'rows': credit_rows, 'valid_ids': valid, 'pending': pending, 'checks': checks, 'empty_headers': empty_headers}
