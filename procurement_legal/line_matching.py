"""Line matching with scoped credits and settlement-time evidence cutoffs."""
from collections import Counter, defaultdict
from decimal import Decimal
from .credit_links import CREDIT_TITLE, affects, header_affects, is_credit, plan_credits

TITLES = {'line_price': 'Kalem birim fiyatı', 'line_quantity': 'Toplam fatura miktarı',
          'line_acceptance': 'Kesin ödenen kalemlerin kabul miktarı'}


def control_titles(body):
    invoices = {r.id: r for r in body.invoices}
    base = TITLES if any((body.order_lines, body.invoice_lines, body.receipt_lines)) else {}
    return {**base, **(CREDIT_TITLE if any(is_credit(r, invoices) for r in body.invoice_lines) or any(i.status == 'credit' for i in body.invoices) else {})}


def evaluate_lines(body):
    result = []; orders = {r.id: r for r in body.orders}; invoices = {r.id: r for r in body.invoices}
    receipts = {r.id: r for r in body.receipts}; ols = {r.id: r for r in body.order_lines}
    lines = {r.id: r for r in body.invoice_lines}; groups = defaultdict(list); unresolved = []
    credits = plan_credits(body); result.extend(credits['checks'])

    def emit(control, status, observation, keys, values=(), dates=(), missing=()):
        result.append(dict(control=control, status=status, observation=observation,
            evidence_keys=list(dict.fromkeys(keys)), values=list(values), dates=list(dates),
            missing_information=list(missing), alternative_explanations=[
                'Sözleşme değişikliği, eksik aktarım veya düzeltme belgesi sonucu değiştirebilir.']))

    for row in body.invoice_lines:
        inv = invoices.get(row.invoice_id)
        if inv and inv.status == 'cancelled': continue
        keys = [('invoice_lines', row.id)] + ([('invoices', inv.id)] if inv else [])
        if is_credit(row, invoices):
            if inv and inv.status == 'issued':
                for c in TITLES:
                    emit(c, 'insufficient_evidence', 'Alacak kalemi, asıl fatura türüyle tutarlı değil.', keys,
                         missing=['Asıl fatura ve alacak notu türlerinin doğrulanması'])
            continue
        ol = ols.get(row.order_line_id); order = orders.get(ol.order_id) if ol else None
        valid = (inv and inv.status == 'issued' and ol and order and order.status == 'active'
                 and inv.order_id == order.id and row.product_id == ol.product_id and row.unit == ol.unit)
        if not valid:
            unresolved.append(row)
            for c in TITLES:
                emit(c, 'insufficient_evidence', 'Kalem bağlantısı veya ürün/birim eşitliği doğrulanamadı.', keys,
                     missing=['Aktif asıl belgeler, sipariş kalemi bağlantısı ve aynı ürün/birim'])
            continue
        keys += [('order_lines', ol.id), ('orders', order.id)]
        groups[ol.id].append((row, inv, keys))
        credit_unknown = any(affects(c, ol, invoices, ols, lines, orders) for c in credits['pending']) or any(header_affects(i, ol, orders) for i in credits['empty_headers'])
        corrected = sum((c.quantity for c in credits['rows'] if c.id in credits['valid_ids'] and c.credit_for_line_id == row.id), Decimal(0))
        if (credit_unknown or corrected >= row.quantity or not ol.agreement_reference or row.currency != ol.currency or row.currency != inv.currency
                or ol.currency != order.currency or row.price_basis == 'unknown' or row.price_basis != ol.price_basis):
            emit('line_price', 'insufficient_evidence', 'Birim fiyatları ortak sözleşme ve vergi esasıyla karşılaştırılamıyor.', keys,
                 missing=['Belgelendirilmiş sözleşme/değişiklik referansı, aynı para birimi/KDV esası ve net kalem/fiyat düzeltmesi mutabakatı'])
        else:
            emit('line_price', 'review_candidate' if row.unit_price > ol.unit_price else 'no_signal',
                 'Fatura birim fiyatı belgeli sipariş fiyatını aşıyor.' if row.unit_price > ol.unit_price else 'Birim fiyat aşımı bulunmadı.', keys,
                 [('Fatura birim fiyatı', f'{row.unit_price} {row.currency}'), ('Belgeli sipariş birim fiyatı', f'{ol.unit_price} {ol.currency}')], [inv.date, order.date])

    for oid, entries in groups.items():
        ol = ols[oid]; order = orders[ol.order_id]
        keys = [k for _, _, ks in entries for k in ks]
        relevant_pending = [r for r in unresolved+credits['pending'] if affects(r, ol, invoices, ols, lines, orders)]
        missing_headers = [i for i in credits['empty_headers'] if header_affects(i, ol, orders)]
        base_complete = body.invoice_lines_complete and body.order_lines_complete
        complete = base_complete and not relevant_pending and not missing_headers
        linked = [r for r in credits['rows'] if r.id in credits['valid_ids'] and r.order_line_id == oid]
        credit_keys = [k for r in linked for k in [('invoice_lines', r.id), ('invoices', r.invoice_id)]]
        total = sum((r.quantity for r, *_ in entries), Decimal(0)) - sum((r.quantity for r in linked), Decimal(0))
        if complete:
            emit('line_quantity', 'review_candidate' if total > ol.quantity else 'no_signal',
                 ('Net fatura miktarı sipariş miktarını aşıyor.' if linked else 'Toplam fatura miktarı sipariş miktarını aşıyor.') if total > ol.quantity else 'Net fatura miktarında sipariş aşımı bulunmadı.',
                 keys+credit_keys, [('Net fatura miktarı', f'{total} {ol.unit}'), ('Sipariş miktarı', f'{ol.quantity} {ol.unit}')],
                 [order.date]+[i.date for _, i, _ in entries]+[invoices[r.invoice_id].date for r in linked])
        else:
            emit('line_quantity', 'insufficient_evidence', 'Tam fatura miktarı ve düzeltme zinciri doğrulanamadı.',
                 keys+[('invoice_lines', r.id) for r in relevant_pending]+[('invoices', i.id) for i in missing_headers],
                 missing=['Tam sipariş/fatura kalemleri ve alacak notu/iptal bağlantıları'])

        settled = defaultdict(list); paid_dates = {}; invoice_ids = {i.id for _, i, _ in entries}
        for iid in sorted(invoice_ids):
            inv = invoices[iid]; these = [(r, i, ks) for r, i, ks in entries if i.id == iid]
            ps = [p for p in body.payments if p.invoice_id == iid and p.status == 'completed']
            running = Decimal(0); paid_on = None
            for p in sorted(ps, key=lambda p: (p.date, p.id)):
                if p.kind == 'settlement' and p.currency == inv.currency:
                    running += p.amount
                    if running >= inv.amount and paid_on is None: paid_on = p.date
            prior = [p for p in ps if paid_on and p.date <= paid_on]
            bank_counts = Counter(p.bank_reference for p in body.payments if paid_on and p.date <= paid_on
                                  and p.status == 'completed' and p.bank_reference
                                  and (p.invoice_id not in invoices or invoices[p.invoice_id].buyer_id == inv.buyer_id))
            valid = bool(paid_on) and base_complete and body.receipt_lines_complete and body.receipts_complete and body.payments_complete
            valid = valid and all(p.kind == 'settlement' and p.currency == inv.currency and p.bank_reference and bank_counts[p.bank_reference] == 1 for p in prior)
            if paid_on:
                valid = valid and not any(p.status == 'reversed' and p.date <= paid_on for p in body.payments if p.invoice_id == iid)
                valid = valid and not any(affects(r, ol, invoices, ols, lines, orders, paid_on) for r in unresolved+credits['rows'])
                valid = valid and not any(header_affects(i, ol, orders, paid_on) for i in credits['empty_headers'])
            paid_dates[iid] = paid_on if valid else None
            if not valid:
                emit('line_acceptance', 'insufficient_evidence', 'Kalemin tamamen ödendiği ve kabul geçmişinin tamlığı doğrulanamadı.',
                     [k for _, _, ks in these for k in ks]+[('payments', p.id) for p in ps]
                     +[('invoice_lines', r.id) for r in credits['rows'] if affects(r, ol, invoices, ols, lines, orders, paid_on)],
                     missing=['Tam ödeme/banka mutabakatı; kısmi ödeme, avans veya alacak notu için nakit ve kalem dağıtımı; tam kabul kalemleri'])
            else:
                settled[paid_on].extend(these)

        cumulative = Decimal(0); cumulative_keys = []
        for paid_on, es in sorted(settled.items()):
            cumulative += sum((r.quantity for r, *_ in es), Decimal(0))
            cumulative_keys += [k for _, _, ks in es for k in ks]
            batch_ids = {i.id for _, i, _ in es}
            payment_keys = [('payments', p.id) for p in body.payments if p.invoice_id in batch_ids and p.status == 'completed' and p.date <= paid_on]
            partial_ids = {iid for iid in invoice_ids if paid_dates[iid] is None or paid_dates[iid] > paid_on}
            invalid = any(p.status == 'completed' and p.invoice_id in partial_ids and p.date <= paid_on for p in body.payments)
            before = Decimal(0); same_day = Decimal(0); rkeys = []; uncertain_day = False
            for row in body.receipt_lines:
                rh = receipts.get(row.receipt_id)
                if rh and (not rh.accepted or rh.date > paid_on): continue
                if row.order_line_id != oid:
                    if row.order_line_id in ols or (rh and rh.order_id != order.id): continue
                    invalid = True; rkeys.append(('receipt_lines', row.id)); continue
                rkeys.append(('receipt_lines', row.id))
                if rh: rkeys.append(('receipts', rh.id))
                if not rh or rh.order_id != order.id or row.product_id != ol.product_id or row.unit != ol.unit:
                    invalid = True; continue
                qty = row.quantity if row.event == 'delivery' else -row.quantity
                if rh.date < paid_on: before += qty
                else: same_day += qty; uncertain_day = True
            invalid |= before < 0 or before+same_day < 0
            status = 'insufficient_evidence' if invalid or uncertain_day else 'review_candidate' if cumulative > before else 'no_signal'
            emit('line_acceptance', status,
                 'Ödenen toplam kalem miktarı, ödeme öncesi net kabul miktarını aşıyor.' if status == 'review_candidate' else
                 'Ödenen kalemler için yeterli önceki net kabul miktarı var.' if status == 'no_signal' else 'Kabul sırası veya diğer ödemelerin kalem dağıtımı belirsiz.',
                 cumulative_keys+payment_keys+rkeys, [('Kesin ödenen birikimli miktar', f'{cumulative} {ol.unit}'),
                 ('Ödeme gününden önceki net kabul miktarı', f'{before} {ol.unit}')], [paid_on],
                 ['Saatli kabul/iade belgeleri ve kalem bazlı ödeme dağıtımı'] if status == 'insufficient_evidence' else ['Sözleşme, ödeme usulü, kabul/iade belgeleri ve değişiklikler'])
    return result
