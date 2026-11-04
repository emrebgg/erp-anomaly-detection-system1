"""Richer developer-authored cases; no claim of real or independent labels."""
from copy import deepcopy
from decimal import Decimal

from procurement_legal.scenarios import line_case

FAMILIES = {
    'instalments': ('Taksit ve ödeme toplamı', ('balanced', 'excess', 'mixed_currency')),
    'bank_history': ('Banka durum ve aktarım geçmişi', ('pending', 'reversed', 'repeated_reference')),
    'partial_receipts': ('Birden çok kabul kalemi', ('enough', 'short', 'same_day')),
    'credit_chain': ('Miktar düzeltmesi zinciri', ('corrected', 'still_excess', 'unknown_effect', 'excessive_credit')),
    'aggregate_invoices': ('Bir siparişe bağlı çoklu fatura', ('balanced', 'excess', 'unlinked')),
    'unit_tax_basis': ('Birim ve KDV karşılaştırılabilirliği', ('same_basis', 'different_unit', 'different_tax_basis')),
    'acceptance_returns': ('Kabul sonrası iade', ('none', 'before_payment', 'after_payment')),
    'legal_scope': ('Yabancı ve özel kurum ayrımı', ('public', 'private', 'foreign')),
    'coexisting_signals': ('Birlikte görülen işaretler', ('both', 'payment_only', 'none')),
    'cancelled_distractor': ('İptal belgesi ve gerçek tekrar', ('cancelled', 'active', 'credit')),
}


def base(replica):
    body = line_case()
    quantity = Decimal(10+replica)
    price = Decimal(11+replica)+Decimal('0.75')
    for row in (body['order_lines'][0], body['invoice_lines'][0]):
        row.update(quantity=str(quantity), unit_price=str(price), product_id=f'SYN-MED-{replica}')
    for row in body['receipt_lines']: row['product_id'] = f'SYN-MED-{replica}'
    body['receipt_lines'][0]['quantity'] = '4'
    body['receipt_lines'][1]['quantity'] = str(quantity-4)
    amount = str(quantity*price)
    for row in (body['orders'][0], body['invoices'][0], body['payments'][0]): row['amount'] = amount
    return body


def check(control, status, sources=()):
    return {'control': control, 'expected': status, 'permitted_sources': sorted(sources)}


def scenario(family, variant, replica):
    b = base(replica); inv = b['invoices'][0]; pay = b['payments'][0]
    il = b['invoice_lines'][0]; ol = b['order_lines'][0]
    quantity, price = Decimal(il['quantity']), Decimal(il['unit_price'])
    expectations = []
    if family == 'instalments':
        first = (Decimal(inv['amount'])/2).quantize(Decimal('0.01'))
        pay['amount'] = str(first)
        b['payments'].append({**pay, 'id': 'p2', 'bank_reference': 'SYN-INSTALMENT-2', 'amount': str(Decimal(inv['amount'])-first)})
        if variant == 'excess': b['payments'][1]['amount'] = str(Decimal(b['payments'][1]['amount'])+Decimal('0.01'))
        if variant == 'mixed_currency': b['payments'][1]['currency'] = 'EUR'
        expectations = [check('payment_repeat', {'balanced':'no_signal','excess':'review_candidate','mixed_currency':'insufficient_evidence'}[variant])]
    elif family == 'bank_history':
        extra = {**pay, 'id':'p2', 'status':'pending', 'bank_reference':'SYN-PENDING'}
        if variant == 'reversed': extra.update(status='reversed', bank_reference=pay['bank_reference'])
        if variant == 'repeated_reference': extra.update(status='completed', bank_reference=pay['bank_reference'])
        b['payments'].append(extra)
        expectations = [check('payment_repeat', 'no_signal' if variant == 'pending' else 'insufficient_evidence')]
    elif family == 'partial_receipts':
        if variant == 'short': b['receipt_lines'][1]['quantity'] = str(quantity-5)
        if variant == 'same_day': b['receipts'][1]['date'] = pay['date']
        expectations = [check('line_acceptance', {'enough':'no_signal','short':'review_candidate','same_day':'insufficient_evidence'}[variant], () if variant == 'enough' else ('TR-GOODS-ACCEPTANCE',))]
    elif family == 'credit_chain':
        il['quantity'] = str(quantity+2); inv['amount'] = pay['amount'] = str((quantity+2)*price)
        credit_quantity = quantity+3 if variant == 'excessive_credit' else Decimal(1) if variant == 'still_excess' else Decimal(2)
        b['invoices'].append({**inv, 'id':'ci', 'invoice_no':'SYN-CREDIT', 'status':'credit', 'date':'2026-10-03', 'amount':str(credit_quantity*price)})
        b['invoice_lines'].append({**il, 'id':'cil', 'invoice_id':'ci', 'kind':'credit', 'quantity':str(credit_quantity),
            'credit_for_line_id':'il', 'credit_effect':'unknown' if variant == 'unknown_effect' else 'quantity_correction'})
        expectations = [check('line_credit', 'review_candidate' if variant == 'excessive_credit' else 'insufficient_evidence' if variant == 'unknown_effect' else 'no_signal'),
                        check('line_quantity', 'no_signal' if variant == 'corrected' else 'review_candidate' if variant == 'still_excess' else 'insufficient_evidence')]
    elif family == 'aggregate_invoices':
        first = Decimal(6); second = quantity-first+(1 if variant == 'excess' else 0)
        il['quantity'] = str(first); inv['amount'] = pay['amount'] = str(first*price)
        b['invoices'].append({**inv, 'id':'i2', 'invoice_no':'SYN-INVOICE-2', 'amount':str(second*price)})
        b['invoice_lines'].append({**il, 'id':'il2', 'invoice_id':'i2', 'quantity':str(second), 'order_line_id':None if variant == 'unlinked' else 'ol'})
        b['payments'].append({**pay, 'id':'p2', 'invoice_id':'i2', 'bank_reference':'SYN-AGGREGATE-2', 'amount':str(second*price)})
        expectations = [check('line_quantity', {'balanced':'no_signal','excess':'review_candidate','unlinked':'insufficient_evidence'}[variant])]
    elif family == 'unit_tax_basis':
        il['unit_price'] = str(price+1); inv['amount'] = pay['amount'] = str(quantity*(price+1))
        if variant == 'different_unit': il['unit'] = 'kutu'
        if variant == 'different_tax_basis': il['price_basis'] = 'including_vat'
        expectations = [check('line_price', 'review_candidate' if variant == 'same_basis' else 'insufficient_evidence')]
    elif family == 'acceptance_returns':
        if variant != 'none':
            b['receipts'].append({'id':'rr', 'order_id':'o', 'date':'2026-10-04' if variant == 'before_payment' else '2026-10-06', 'accepted':True})
            b['receipt_lines'].append({**b['receipt_lines'][0], 'id':'rlr', 'receipt_id':'rr', 'quantity':'1', 'event':'return'})
        expectations = [check('line_acceptance', 'review_candidate' if variant == 'before_payment' else 'no_signal', ('TR-GOODS-ACCEPTANCE',) if variant == 'before_payment' else ())]
    elif family == 'legal_scope':
        b['invoices'].append({**inv, 'id':'i2'})
        if variant == 'private':
            b['context'].update(institution_type='private_hospital', budget_scope='exempt', procurement_scope='exempt', acceptance_scope='exempt')
        if variant == 'foreign': b['context']['country'] = 'foreign'
        expectations = [check('invoice_repeat','review_candidate',() if variant == 'foreign' else ('TR-213-230',))]
    elif family == 'coexisting_signals':
        if variant != 'none': pay['amount'] = str(Decimal(inv['amount'])+1)
        if variant == 'both': b['receipts'] = []; b['receipt_lines'] = []
        expectations = [check('payment_repeat','no_signal' if variant == 'none' else 'review_candidate'),
                        check('acceptance_before_payment','review_candidate' if variant == 'both' else 'no_signal')]
    elif family == 'cancelled_distractor':
        second = {**inv, 'id':'i2', 'status':{'cancelled':'cancelled','active':'issued','credit':'credit'}[variant]}
        b['invoices'].append(second)
        expectations = [check('invoice_repeat','review_candidate' if variant == 'active' else 'no_signal', ('TR-213-230',) if variant == 'active' else ())]
    else:
        raise ValueError('unknown_challenge_family')
    return b, expectations


def generate(replicas=12):
    if type(replicas) is not int or not 1 <= replicas <= 50: raise ValueError('invalid_replicas')
    items, labels = [], []
    for family, (title, variants) in FAMILIES.items():
        for replica in range(replicas):
            for variant in variants:
                identity = f'RICH-{family}-{replica:02}-{variant}'
                body, expectations = scenario(family,variant,replica)
                items.append({'id':identity, 'group_id':f'{family}-{replica:02}', 'family':family,
                              'family_title':title, 'variant':variant, 'input':body})
                labels.append({'id':identity, 'checks':expectations})
    return items, labels
