"""Operational reconciliation; repeated references alone never prove duplicate cash."""
from collections import Counter, defaultdict
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

from payables_system2.protocol import digest
from procurement_legal.corpus import Corpus
from procurement_legal.sources import catalog, applicability
from . import VERSION
from .schemas import PaymentRequest

TITLES = {'shared_reference': 'Farklı faturalarda ortak banka referansı',
          'allocation_amount': 'Banka hareketi ve dağıtılan ödeme toplamı',
          'allocation_parties': 'Banka hareketi ile fatura taraflarının eşleşmesi',
          'payment_link': 'ERP ödemesinin banka hareketi bağlantısı',
          'bank_link': 'Satın alma banka hareketinin ERP bağlantısı',
          'bank_reversal_link': 'Banka iade/ters kayıt bağlantısı',
          'invoice_payment_total': 'Fatura bazında banka destekli ödeme toplamı'}
LIMITS = ['Aynı banka referansı tek başına mükerrer ödeme veya mevzuat ihlali değildir. Hesap ve bankanın gerçek hareket anahtarıyla kapsam ayrılır.',
          'Yalnız tek alıcıya yapılan, kaydedilmiş satın alma borç transferleri desteklenir. Çok alıcılı özet banka partileri ve döviz dönüşümü değerlendirilmez.',
          'Tutarlar ERP ödeme satırlarının dağıtım tutarıdır. Tek banka ödemesi birden çok faturaya dağıtılabilir; aynı ERP satırı iki harekete bağlanamaz.',
          'İade, ters kayıt, eksik aktarım ve taraf eşleştirme belirsizliği ayrıca gösterilir. Kaynak belgelerinin gerçekliği otomatik doğrulanmaz.',
          '5018 m.33/1 için güncel kaynak ve yürürlük delili ayrı doğrulanır. Bu modül operasyonel banka/ERP mutabakatıdır; LLM yalnız kanıta bağlı belge sorularını önceliklendirir. Koşullu mevzuat gerekçesi ana satın alma incelemesindedir.']


def rules_id():
    root = Path(__file__).parent
    return digest({n: sha256((root / n).read_bytes()).hexdigest() for n in ('core.py', 'schemas.py')})


def compute(request, base_hash, corpus=None):
    body = PaymentRequest.model_validate(request)
    corpus = corpus or Corpus()
    source = next(s for s in catalog(corpus) if s['id'] == 'TR-5018-33')
    invoices = {r.id: r for r in body.invoices}
    payments = {r.id: r for r in body.payments}
    banks = {r.id: r for r in body.bank_transactions}
    by_bank, by_payment = defaultdict(list), {}
    for a in body.allocations:
        by_bank[a.bank_transaction_id].append(a)
        by_payment[a.payment_id] = a
    for rows in by_bank.values(): rows.sort(key=lambda a: a.id)
    tables = {'invoices': body.invoices, 'payments': body.payments, 'bank_transactions': body.bank_transactions, 'allocations': body.allocations}
    prefixes = {'invoices': 'I:', 'payments': 'P:', 'bank_transactions': 'B:', 'allocations': 'A:'}
    evidence = [{'id': prefixes[name] + r.id, 'table': name, 'record': r.model_dump(mode='json', exclude_none=True)}
                for name, rows in tables.items() for r in sorted(rows, key=lambda r: r.id)]
    checks, entries = [], []

    def emit(control, key, status, observation, facts, links, missing, alternatives, dates):
        fid = control + ':' + digest(key)[:20]
        missing = list(dict.fromkeys(missing))
        checks.append({'id': fid, 'control': control, 'title': TITLES[control], 'status': status,
                       'observation': observation, 'missing_information': missing})
        if status in ('no_signal', 'excluded'): return
        app = applicability(source, body.context, dates or [body.context.audit_date], corpus)
        entries.append({'finding_id': fid, 'control': control, 'title': TITLES[control], 'status': status,
                        'observation': observation, 'facts': [{'id': fid + f':F{i}', 'label': label, 'value': str(value), 'evidence_ids': links}
                                                          for i, (label, value) in enumerate(facts, 1)],
                        'evidence_ids': links, 'legal_state': 'no_legal_basis' if app['eligibility'] == 'out_of_scope' else 'insufficient_basis',
                        'legal_reference': {'source_id': source['id'], 'applicability': app,
                                            'connection': 'Hesaplanan tutar veya taraf farkı, banka ve gerçekleştirme belgelerinin incelenmesi için operasyonel işarettir; tek başına 5018 m.33 aykırılığı değildir.'},
                        'legal_verdict': 'not_determined', 'questions': [{'id': fid + f':Q{i}', 'text': q} for i, q in enumerate(dict.fromkeys([*missing, 'Asıl banka ekstresi, hesap ve gerçek işlem anahtarının doğrulanması',
                                                                                  'Fatura, hak sahibi ve ödeme dağıtım/mahsup belgesinin doğrulanması']), 1)],
                        'counterpoints': [{'id': fid + f':C{i}', 'text': a} for i, a in enumerate(alternatives, 1)]})

    bank_identity_count = Counter((b.account_id, b.transaction_key) for b in body.bank_transactions
                                  if b.account_id and b.transaction_key and b.status == 'posted' and b.direction == 'debit'
                                  and b.purpose == 'procurement' and b.transaction_type == 'transfer')
    reversed_bank_ids = {b.reversal_of_id for b in body.bank_transactions if b.reversal_of_id}
    reversed_payments = defaultdict(list)
    for payment in body.payments:
        if payment.status == 'reversed':
            reversed_payments[payment.invoice_id].append(payment)
    states = {}
    for b in sorted(body.bank_transactions, key=lambda r: r.id):
        rows = by_bank[b.id]
        links = ['B:' + b.id] + ['A:' + a.id for a in rows]
        excluded = b.status != 'posted' or b.direction == 'credit' or b.purpose == 'other' or b.transaction_type == 'batch'
        missing = []
        if b.purpose != 'procurement': missing.append('Hareketin satın alma ödemesi kapsamı')
        if b.direction != 'debit' or b.transaction_type != 'transfer': missing.append('Tek alıcıya yapılan borç transferi türü')
        if not b.account_id or not b.transaction_key or not b.bank_reference or not b.source_reference:
            missing.append('Hesap, gerçek banka hareketi anahtarı, referans ve asıl ekstre belge dayanağı')
        if bank_identity_count[b.account_id, b.transaction_key] > 1:
            missing.append('Aynı hesap ve gerçek banka hareketi anahtarının tekrar aktarımının giderilmesi')
        if b.id in reversed_bank_ids: missing.append('Harekete bağlı iade/ters kaydın net mutabakatı')
        if not body.bank_extract_complete: missing.append('İade/ters kayıtlar dahil banka aktarımının tamlığı')
        if not body.payments_complete: missing.append('ERP ödeme geçmişinin tamlığı')
        if not body.allocations_complete: missing.append('Bütün ödeme dağıtım bağlantılarının tamlığı')
        if not rows: missing.append('Banka hareketinin ERP ödeme dağıtım bağlantıları')
        linked = []
        for a in rows:
            p = payments.get(a.payment_id)
            if not a.reference: missing.append('Her dağıtım bağlantısının belge referansı')
            if p is None:
                missing.append('Dağıtımda belirtilen ERP ödeme kaydı: ' + a.payment_id)
                continue
            links.append('P:' + p.id)
            inv = invoices.get(p.invoice_id)
            if inv: links.append('I:' + inv.id)
            else: missing.append('Ödemeye bağlı asıl fatura: ' + p.invoice_id)
            if p.status != 'completed': missing.append('Dağıtımın tamamlanmış ödeme satırına bağlanması')
            if inv and inv.status != 'issued': missing.append('Asıl fatura ve iptal/alacak notu mutabakatı')
            if inv and (p.date < inv.date or b.date < inv.date): missing.append('Faturadan önceki ERP/banka ödemesinin avans veya kesin ödeme dayanağı')
            if p.kind != 'settlement': missing.append('Ödemenin kesin ödeme mi avans mı olduğunun mutabakatı')
            if p.invoice_id in reversed_payments:
                missing.append('ERP ödeme ters kayıtlarının net mutabakatı; farklı veya boş banka referansı ters kaydı dışlamaz')
                links.extend('P:' + reverse.id for reverse in reversed_payments[p.invoice_id])
            if not p.bank_reference or p.bank_reference != b.bank_reference: missing.append('ERP ve banka hareket referanslarının eşleşmesi')
            if p.currency != b.currency or inv and inv.currency != b.currency: missing.append('Aynı para birimi; kur dönüşümü bu modülde yapılmaz')
            linked.append((p, inv))
        links = list(dict.fromkeys(links))
        money_comparable = bool(linked) and all(p.status == 'completed' and p.currency == b.currency for p, _ in linked)
        total = sum((p.amount for p, _ in linked), Decimal(0)) if money_comparable else None
        difference = total - b.amount if total is not None else None
        status = 'excluded' if excluded else 'insufficient_evidence' if missing else 'review_candidate' if difference else 'no_signal'
        observation = ('Dağıtılan ERP ödeme toplamı banka hareketi tutarından farklı.' if difference
                       else 'Bildirilen banka hareketi ve dağıtım tutarı eşleşiyor; bu sonuç hukuki uygunluk değildir.' if difference == 0
                       else 'Banka hareketinin tutar dağıtımı güvenilir biçimde karşılaştırılamadı.')
        emit('allocation_amount', b.id, status, observation,
             [('Banka hareketi tutarı', f'{b.amount:.2f} {b.currency}'), ('Dağıtılan ERP ödeme toplamı', f'{total:.2f} {b.currency}' if total is not None else 'Karşılaştırılmadı'),
              ('Dağıtım eksi banka tutarı', f'{difference:.2f} {b.currency}' if difference is not None else 'Hesaplanmadı')], links, missing,
             ['Tek ödeme birden çok faturaya dağıtılmış olabilir.', 'Eksik dağıtım, iade, yanlış bağlantı veya banka masrafı farkı açıklayabilir; asıl belgeler gerekir.'], [b.date, *[p.date for p, _ in linked]])
        party_missing = list(missing)
        if not b.buyer_id or not b.supplier_id or not b.party_mapping_reference:
            party_missing.append('Banka ve ERP taraf kodlarını aynı tüzel kişiye bağlayan belge ve eşleştirme dayanağı')
        mismatches = [(p, inv) for p, inv in linked if inv and (inv.buyer_id != b.buyer_id or inv.supplier_id != b.supplier_id)]
        party_status = 'excluded' if excluded else 'insufficient_evidence' if party_missing else 'review_candidate' if mismatches else 'no_signal'
        emit('allocation_parties', b.id, party_status,
             'Dağıtılan faturalardaki taraf kodları banka hareketinin taraflarıyla farklı görünüyor.' if mismatches else 'Bildirilen taraf kodlarında açık eşleşme çelişkisi oluşmadı; tüzel kişi gerçekliği ayrıca doğrulanmalıdır.',
             [('Banka alıcı kurum kodu', b.buyer_id or 'Eksik'), ('Banka hak sahibi/tedarikçi kodu', b.supplier_id or 'Eksik'), ('Farklı taraflı fatura sayısı', len({inv.id for _, inv in mismatches}))], links, party_missing,
             ['Kod eşleştirme hatası, belgeli temlik veya ödeme aracısı olabilir; fark tek başına yanlış kişiye ödeme kanıtı değildir.'], [b.date])
        states[b.id] = {'amount': status, 'parties': party_status, 'excluded': excluded}
        if not rows:
            # Only a declared complete procurement extract supports an unmatched-row signal.
            link_missing = [m for m in missing if m != 'Banka hareketinin ERP ödeme dağıtım bağlantıları']
            emit('bank_link', b.id, 'excluded' if excluded else 'insufficient_evidence' if link_missing else 'review_candidate',
                 'Bildirilen satın alma banka hareketine ERP ödeme bağlantısı verilmedi.', [('Banka hareketi kimliği', b.id)], links, link_missing,
                 ['Ödeme başka bir dönemde veya aktarılmamış kayıtta olabilir; bağlantı eksikliği tek başına usulsüz ödeme değildir.'], [b.date])

    for b in sorted(body.bank_transactions, key=lambda r: r.id):
        if b.reversal_of_id and b.reversal_of_id not in banks:
            emit('bank_reversal_link', b.id, 'insufficient_evidence', 'İade/ters kaydın bağlandığı asıl banka hareketi bulunamadı.',
                 [('İade/ters kayıt kimliği', b.id), ('Eksik asıl banka hareketi', b.reversal_of_id)], ['B:' + b.id],
                 ['Asıl banka hareketi ve iade/ters kaydın belge bağlantısı'], ['Asıl hareket farklı dönemde veya eksik aktarımda bulunabilir.'], [b.date])

    # Dangling links stay visible even if they refer to no bank row.
    for a in sorted(body.allocations, key=lambda r: r.id):
        if a.bank_transaction_id not in banks:
            p = payments.get(a.payment_id)
            emit('payment_link', ['allocation', a.id], 'insufficient_evidence', 'Dağıtım bağlantısında belirtilen banka hareketi bulunamadı.',
                 [('Eksik banka hareketi kimliği', a.bank_transaction_id)], ['A:' + a.id] + (['P:' + p.id] if p else []),
                 ['Dağıtımın asıl banka hareketi ve ERP ödeme kaydı'], ['Banka aktarımı veya bağlantı kimliği hatalı/eksik olabilir.'], [p.date] if p else [])
    for p in sorted(body.payments, key=lambda r: r.id):
        if p.status != 'completed' or p.id in by_payment: continue
        emit('payment_link', ['payment', p.id], 'insufficient_evidence', 'Tamamlanmış ERP ödemesi bir banka hareketine açıkça bağlanmadı.',
             [('Ödeme kimliği', p.id), ('Bildirilen banka referansı', p.bank_reference or 'Eksik')], ['P:' + p.id],
             ['Hesap ve gerçek banka hareketi anahtarıyla ödeme dağıtım bağlantısı'], ['Aynı referans başka hesap veya tarihte tekrar kullanılabilir; referanstan otomatik eşleştirme yapılmadı.'], [p.date])

    invoice_payments = defaultdict(list)
    for p in body.payments:
        if p.status == 'completed': invoice_payments[p.invoice_id].append(p)
    for invoice_id, reversals in sorted(reversed_payments.items()):
        if invoice_payments.get(invoice_id): continue
        inv = invoices.get(invoice_id)
        emit('payment_link', ['reversals', invoice_id], 'insufficient_evidence',
             'ERP ters kayıtları için asıl tamamlanmış ödeme ve net banka bağlantısı kurulamadı.',
             [('Ters kayıt sayısı', len(reversals)), ('Bağlı fatura kimliği', invoice_id)],
             ['P:' + p.id for p in reversals] + (['I:' + inv.id] if inv else []),
             ['Ters kayıtların asıl ERP ödemesi, banka hareketi ve belgeli net mutabakatı'],
             ['Asıl ödeme başka dönemde veya bu aktarımın dışında olabilir; ters kayıt yok sayılmaz.'],
             [p.date for p in reversals])
    for invoice_id, rows in sorted(invoice_payments.items()):
        rows.sort(key=lambda p: p.id)
        inv = invoices.get(invoice_id)
        links = ['P:' + p.id for p in rows] + (['I:' + inv.id] if inv else [])
        missing = []
        if not inv or inv.status != 'issued': missing.append('Aktif asıl fatura ve iptal/alacak notu mutabakatı')
        if not body.payments_complete: missing.append('İade, avans ve ters kayıtlar dahil ERP ödeme geçmişinin tamlığı')
        for p in rows:
            a = by_payment.get(p.id)
            b = banks.get(a.bank_transaction_id) if a else None
            if a: links.append('A:' + a.id)
            if b: links.append('B:' + b.id)
            if not a or not b or states.get(b.id, {}).get('amount') != 'no_signal' or states.get(b.id, {}).get('parties') != 'no_signal':
                missing.append('Her ödemenin tam tutar/taraf mutabakatı yapılmış banka hareketi ve dağıtım belgesi')
            if p.kind != 'settlement': missing.append('Kesin ödeme, avans ve mahsup ayrımı')
            if p.invoice_id in reversed_payments:
                missing.append('Ödemenin ters kayıt sonrası net durumu')
                links.extend('P:' + reverse.id for reverse in reversed_payments[p.invoice_id])
        comparable = bool(inv) and all(p.currency == inv.currency for p in rows)
        if not comparable: missing.append('Faturayla aynı para biriminde ödeme toplamı')
        total = sum((p.amount for p in rows), Decimal(0)) if comparable else None
        over = total is not None and total > inv.amount
        emit('invoice_payment_total', invoice_id, 'insufficient_evidence' if missing else 'review_candidate' if over else 'no_signal',
             'Bildirilen ERP ödeme toplamı fatura tutarını aşıyor; bu fark tek başına ayrı para çıkışını kanıtlamaz.' if over
             else 'Bu fatura toplamında aşım işareti oluşmadı; eksik banka dayanakları ayrıca gösterilir.',
             [('Fatura kimliği', invoice_id), ('Fatura tutarı', f'{inv.amount:.2f} {inv.currency}' if inv else 'Eksik'),
              ('Tamamlanmış ERP ödeme toplamı', f'{total:.2f} {inv.currency}' if total is not None else 'Para birimleri / fatura eksik; karşılaştırılmadı')],
             list(dict.fromkeys(links)), missing, ['Belgeli avans, mahsup, başka yükümlülüğe dağıtım veya iade mutabakatı sonucu değiştirebilir.'], [p.date for p in rows] + ([inv.date] if inv else []))

    groups = defaultdict(list)
    for p in body.payments:
        inv = invoices.get(p.invoice_id)
        if p.status == 'completed' and p.bank_reference:
            groups[(inv.buyer_id if inv else '', p.bank_reference)].append(p)
    for (buyer, ref), rows in sorted(groups.items()):
        if len({p.invoice_id for p in rows}) < 2: continue
        rows.sort(key=lambda p: p.id)
        links = ['P:' + p.id for p in rows]
        assigned = [by_payment.get(p.id) for p in rows]
        for a in assigned:
            if a:
                links.append('A:' + a.id)
                if a.bank_transaction_id in banks: links.append('B:' + a.bank_transaction_id)
        known = all(a and a.bank_transaction_id in states for a in assigned)
        bank_ids = {a.bank_transaction_id for a in assigned if a}
        excluded = known and all(states[i]['excluded'] for i in bank_ids)
        active_bank_ids = {i for i in bank_ids if i in states and not states[i]['excluded']}
        resolved = known and bool(active_bank_ids) and all(states[i]['amount'] == 'no_signal' and states[i]['parties'] == 'no_signal' for i in active_bank_ids)
        status = 'no_signal' if resolved else 'excluded' if excluded else 'insufficient_evidence'
        missing = [] if resolved or excluded else ['Ortak referansın hesap/gerçek işlem bazında ayrılması ve tam tutar/taraf dağıtımı']
        observation = ('Ortak referansın banka hareketleri ve belgeli fatura dağıtımları mutabık; referans tekrarı tek başına alarm üretilmedi.' if resolved else 'Aynı kurumun farklı faturalarında ortak banka referansı var; ayrı para çıkışı veya mükerrer ödeme kanıtlanmadı.')
        if resolved and len(active_bank_ids) < len(bank_ids):
            observation = (f'Yalnız kapsam içindeki {len(active_bank_ids)} banka hareketinin tutar ve taraf dağılımları mutabık; '
                           f'{len(bank_ids)-len(active_bank_ids)} hareket bu kontrolün dışında kaldı. '
                           'Kontrol dışındaki hareketlerin mutabakatı doğrulanmadı. Ortak referans tek başına alarm sayılmadı.')
        emit('shared_reference', digest([buyer, ref])[:16], status, observation,
             [('Ortak banka referansı', ref), ('Farklı fatura sayısı', len({p.invoice_id for p in rows})), ('İlgili ERP ödeme sayısı', len(rows))], list(dict.fromkeys(links)), missing,
             ['Tek banka transferi birden çok faturaya dağıtılmış olabilir.', 'Aynı referans farklı hesaplarda veya bankanın ayrı hareketlerinde kullanılmış olabilir.'], [p.date for p in rows])
    normalized = body.model_dump(mode='json', exclude_none=True)
    return {'version': VERSION, 'base_analysis_sha256': base_hash, 'input': normalized, 'input_sha256': digest(normalized),
            'rules_sha256': rules_id(), 'source': source, 'checks': checks, 'entries': entries, 'evidence': evidence,
            'limitations': LIMITS, 'legal_validation': False, 'semantic_validation': False, 'confirmed_violation_count': None,
            'llm_role': 'follow_up_selection_only', 'source_promotion_allowed': False}


def packet(entries):
    return {'entries': [{k: e[k] for k in ('finding_id', 'observation', 'questions')} |
                       {'facts': [{k: f[k] for k in ('id', 'label', 'value')} for f in e['facts']]} for e in entries],
            'law_selection_allowed': False, 'legal_verdict_allowed': False}


def default_selection(payload):
    return {'selections': [{'finding_id': e['finding_id'], 'fact_ids': [f['id'] for f in e['facts']],
                            'question_ids': [q['id'] for q in e['questions'][:2]]} for e in payload['entries']]}


def selection_schema(payload):
    def array(values): return {'type': 'array', 'uniqueItems': True, 'items': {'type': 'string', 'enum': list(values)}}
    entries = payload['entries']
    props = {'finding_id': {'type': 'string', 'enum': [e['finding_id'] for e in entries]},
             'fact_ids': array(f['id'] for e in entries for f in e['facts']),
             'question_ids': array(q['id'] for e in entries for q in e['questions'])}
    return {'type': 'object', 'additionalProperties': False, 'required': ['selections'], 'properties': {
        'selections': {'type': 'array', 'minItems': len(entries), 'maxItems': len(entries),
                       'items': {'type': 'object', 'additionalProperties': False, 'required': list(props), 'properties': props}}}}


def validate_selection(selection, payload):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result: raise ValueError('duplicate_key')
            result[k] = v
        return result
    chosen = json.loads(selection, object_pairs_hook=unique) if isinstance(selection, str) else deepcopy(selection)
    if type(chosen) is not dict or set(chosen) != {'selections'} or type(chosen['selections']) is not list: raise ValueError('selection_shape')
    expected = {e['finding_id']: e for e in payload['entries']}
    if len(chosen['selections']) != len(expected): raise ValueError('selection_count')
    seen = set()
    for row in chosen['selections']:
        if type(row) is not dict or set(row) != {'finding_id', 'fact_ids', 'question_ids'}: raise ValueError('selection_fields')
        fid = row['finding_id']
        if not isinstance(fid, str) or fid not in expected or fid in seen: raise ValueError('finding_identity')
        seen.add(fid); entry = expected[fid]
        for key, collection in (('fact_ids', 'facts'), ('question_ids', 'questions')):
            values = row[key]
            if not isinstance(values, list) or any(not isinstance(v, str) for v in values) or len(values) != len(set(values)) or not set(values) <= {v['id'] for v in entry[collection]}:
                raise ValueError('unlinked_' + key)
        if set(row['fact_ids']) != {f['id'] for f in entry['facts']}: raise ValueError('omitted_facts')
        if not 1 <= len(row['question_ids']) <= 3: raise ValueError('question_count')
    return chosen


def assemble(request, base_hash, corpus=None, selection=None, mode='template', attempts=0, failure_code=None, telemetry=None):
    if mode not in ('template', 'llm_selection', 'fallback', 'no_findings') or type(attempts) is not int or attempts not in (0, 1): raise ValueError('generation_metadata')
    if mode == 'llm_selection' and attempts != 1: raise ValueError('model_attempt')
    value = compute(request, base_hash, corpus)
    payload = packet(value['entries'])
    chosen = validate_selection(selection if selection is not None else default_selection(payload), payload)
    selected = {r['finding_id']: r for r in chosen['selections']}
    for e in value['entries']: e['selection'] = selected[e['finding_id']]
    value.update(mode=mode, attempts=attempts, failure_code=failure_code, telemetry=telemetry)
    return {**value, 'review_sha256': digest(value)}


def validate_review(value, base_hash, context=None):
    if context is not None and PaymentRequest.model_validate(value['input']).context.model_dump(mode='json') != context: raise ValueError('payment_context_changed')
    expected = assemble(value['input'], base_hash, selection={'selections': [e['selection'] for e in value['entries']]},
                        mode=value['mode'], attempts=value['attempts'], failure_code=value['failure_code'], telemetry=value['telemetry'])
    if value != expected: raise ValueError('payment_review_changed')
    return value
