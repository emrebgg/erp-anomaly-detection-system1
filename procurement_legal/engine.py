"""Deterministic review signals; no statistical-model or legal-verdict promotion."""
from collections import defaultdict
from decimal import Decimal

from payables_system2.protocol import digest
from . import VERSION
from .schemas import ReviewRequest
from .sources import applicability, catalog
from .corpus import Corpus
from .limits import check_limit, split_pattern
from .line_matching import evaluate_lines, control_titles
from .medical_controls import evaluate_medical, control_titles as medical_titles
from .committee_controls import evaluate_committees, control_titles as committee_titles
from .analysis_identity import engine_fingerprint
from .legal_connections import connection_for

CONTROLS = {
    'invoice_repeat': 'Tekrar fatura kaydı',
    'payment_repeat': 'Tekrar ödeme / fatura tutarı aşımı',
    'acceptance_before_payment': 'Ödeme öncesi teslim ve kabul',
    'split_purchase': 'Aynı ihtiyacın parçalara bölünmesi işareti',
    'direct_22d_limit': 'İşlem tarihindeki 22/d parasal limiti',
    'direct_documents': 'Doğrudan temin onayı ve fiyat araştırması',
}
SPLIT_WINDOW_DAYS = 7  # Research heuristic, never a legal deadline or monetary threshold.


def analyze(body: ReviewRequest, *, corpus=None):
    # A batch may reuse one verified, read-only snapshot. HTTP requests still
    # verify the files afresh; there is no process-wide provenance cache.
    corpus = corpus if corpus is not None else Corpus()
    sources = {c['id']: c for c in catalog(corpus)}
    tables = {t: getattr(body, t) for t in ('invoices', 'payments', 'orders', 'receipts', 'order_lines', 'invoice_lines', 'receipt_lines')}
    prefixes = {'invoices': 'I', 'payments': 'P', 'orders': 'O', 'receipts': 'R', 'order_lines': 'OL', 'invoice_lines': 'IL', 'receipt_lines': 'RL'}
    refs = {(t, r.id): f'{prefixes[t]}{i+1}' for t, rows in tables.items() for i, r in enumerate(rows)}
    evidence = [{'id': refs[t, r.id], 'table': t, 'record': r.model_dump(mode='json')}
                for t, rows in tables.items() for r in rows]
    findings, facts = [], []
    titles = {**CONTROLS, **control_titles(body), **medical_titles(body), **committee_titles(body)}
    coverage = {key: {'evaluated': 0, 'excluded': 0, 'limitations': []} for key in titles}

    def exclude(control, reason, count=1):
        coverage[control]['excluded'] += count
        if reason not in coverage[control]['limitations']:
            coverage[control]['limitations'].append(reason)

    def fact(label, value, links):
        item = {'id': f'F{len(facts)+1}', 'label': label, 'value': value,
                'evidence_ids': list(dict.fromkeys(links))}
        facts.append(item)
        return item['id']

    def add(control, status, observation, fact_ids, source_ids, dates, missing, alternatives):
        if control in ('payment_repeat', 'acceptance_before_payment') and 'TR-5018-33' in source_ids:
            source_ids = [*source_ids, 'TR-5018-71']
            missing = [*missing, 'Kamu zararı yorumu için kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybının bağımsız delilleri']
        findings.append({'id': f'A{len(findings)+1}', 'control': control, 'title': titles[control],
                         'status': status, 'observation': observation, 'fact_ids': fact_ids,
                         'legal_references': [{'source_id': sid, 'connection': connection_for(control, sid),
                             'applicability': applicability(sources[sid], body.context, dates, corpus)} for sid in source_ids],
                         'missing_information': missing, 'alternative_explanations': alternatives,
                         'legal_verdict': 'not_determined'})

    # Invoice identity is supplier + buyer + full invoice number + year, not just amount.
    invoices = {r.id: r for r in body.invoices}
    orders = {r.id: r for r in body.orders}
    reversals = defaultdict(list)
    for row in body.payments:
        if row.status == 'reversed':
            reversals[row.invoice_id].append(row)
    reversed_invoices = set(reversals)
    reference_invoices = defaultdict(set)
    for row in body.payments:
        inv = invoices.get(row.invoice_id)
        if row.status == 'completed' and row.bank_reference and inv:
            reference_invoices[(inv.buyer_id, row.bank_reference)].add(inv.id)
    groups = defaultdict(list)
    for row in body.invoices:
        if row.status != 'issued':
            exclude('invoice_repeat', 'İptal ve alacak notları tekrar fatura karşılaştırmasına alınmadı.')
        elif not row.invoice_no:
            exclude('invoice_repeat', 'Fatura numarası eksik kayıtlar değerlendirilemedi.')
        else:
            coverage['invoice_repeat']['evaluated'] += 1
            groups[(row.buyer_id, row.supplier_id, row.invoice_no.casefold(), row.date.year)].append(row)
    for rows in groups.values():
        if len(rows) < 2:
            continue
        links = [refs['invoices', r.id] for r in rows]
        f = fact('Aynı taraf, yıl ve tam fatura numarasını taşıyan kayıt sayısı', str(len(rows)), links)
        add('invoice_repeat', 'review_candidate', 'Aynı belge kimliğine bağlı birden çok ERP fatura kaydı var.', [f],
            ['TR-213-230'], [r.date for r in rows],
            ['Asıl fatura/e-fatura kimliği ve aktarım günlüğü', 'İptal, düzeltme ve alacak notu bağlantıları'],
            ['Tek belge iki kez aktarılmış olabilir; ayrı ödeme yapıldığı bu bulgudan çıkarılamaz.'])

    # Separate bank transactions and a known invoice are required before summing cash.
    payment_groups = defaultdict(list)
    for row in body.payments:
        if row.status == 'completed':
            payment_groups[row.invoice_id].append(row)
        else:
            exclude('payment_repeat', 'Bekleyen/ters çevrilmiş ödemeler tamamlanmış ödeme toplamına alınmadı.')
    for invoice_id, rows in payment_groups.items():
        invoice = invoices.get(invoice_id)
        links = [refs['payments', r.id] for r in rows]
        missing = []
        if invoice is None or invoice.status != 'issued':
            missing.append('Bağlı aktif asıl fatura')
        elif any(r.currency != invoice.currency for r in rows):
            missing.append('Aynı para biriminde fatura–ödeme mutabakatı veya belgeli kur dönüşümü')
        if any(not r.bank_reference for r in rows):
            missing.append('Her tamamlanmış ödeme için banka işlem referansı')
        elif len({r.bank_reference for r in rows}) != len(rows):
            missing.append('Tekrarlayan banka referanslarının tek işlem mi ayrı ödeme mi olduğunun doğrulanması')
        if invoice and any(len(reference_invoices[(invoice.buyer_id, r.bank_reference)]) > 1 for r in rows if r.bank_reference):
            missing.append('Farklı faturalardaki ortak banka referansının gerçek hareket ve belgeli dağıtımla mutabakatı; Banka / ERP mutabakatı ekranında incelenmeli')
        if invoice_id in reversed_invoices:
            missing.append('Tamamlanmış ve ters kayıtların asıl işlem bağlantısıyla net mutabakatı; ters kaydın referansı farklı olabilir')
        if missing:
            exclude('payment_repeat', 'Bağlantı, para birimi veya banka referansı eksik/tutarsız ödeme grupları değerlendirilemedi.', len(rows))
            f = fact('Mutabakat bekleyen tamamlanmış ödeme kayıt sayısı', str(len(rows)), links)
            add('payment_repeat', 'insufficient_evidence', 'Ödeme kayıtlarından güvenilir tekrar ödeme kararı verilemiyor.', [f],
                ['TR-5018-33'], [r.date for r in rows], missing, ['Aynı banka işlemi iki kez aktarılmış olabilir.'])
            continue
        coverage['payment_repeat']['evaluated'] += len(rows)
        total = sum((r.amount for r in rows), Decimal(0))
        if total > invoice.amount:
            links.append(refs['invoices', invoice.id])
            ids = [fact('Tamamlanmış ayrı banka işlemlerinin toplamı', f'{total:.2f} {invoice.currency}', links),
                   fact('Bağlı faturanın toplamı', f'{invoice.amount:.2f} {invoice.currency}', [refs['invoices', invoice.id]])]
            observation = ('Ayrı banka referanslı birden çok ödemenin toplamı' if len(rows) >= 2 else 'Tamamlanmış tek ödemenin tutarı') + ' bağlı fatura tutarını aşıyor.'
            add('payment_repeat', 'review_candidate', observation, ids,
                ['TR-5018-33'], [r.date for r in rows] + [invoice.date],
                ['Avans, iade, mahsup, diğer faturalara dağıtım ve hak sahibi doğrulaması'],
                ['Belgeli avans veya farklı yükümlülüklere ait dağıtım olabilir; tekrar ödeme kesinleşmedi.'])
    if not body.payments_complete:
        coverage['payment_repeat']['limitations'].append('Ödeme geçmişinin tamlığı bildirilmedi; eksik iade/ters kayıtlar olabilir.')

    # Receipt absence counts only in an explicitly complete extract, as of payment time.
    receipts = defaultdict(list)
    for r in body.receipts:
        receipts[r.order_id].append(r)
    for payment in body.payments:
        if payment.status != 'completed':
            continue
        invoice = invoices.get(payment.invoice_id)
        links = [refs['payments', payment.id]]
        missing = []
        if payment.kind != 'settlement':
            missing.append('Ödemenin kesin ödeme mi belgeli avans mı olduğu')
        if not invoice or not invoice.order_id:
            missing.append('Asıl fatura ve sipariş bağlantısı')
        elif invoice.order_id not in orders or orders[invoice.order_id].status != 'active':
            missing.append('Bağlı aktif sipariş kaydı')
        if payment.invoice_id in reversed_invoices:
            # A reversal can have its own (or no) bank reference. Without an
            # explicit reversal/allocation link, its amount cannot be netted or
            # ignored when treating this invoice as a completed settlement.
            missing.append('Tamamlanmış ve ters kayıtların asıl banka hareketiyle net mutabakatı; banka referansı farklı olsa da ters kayıt açıklanmalı')
            links.extend(refs['payments', row.id] for row in reversals[payment.invoice_id])
        if invoice:
            links.append(refs['invoices', invoice.id])
            if invoice.status != 'issued':
                missing.append('Aktif asıl fatura ve iptal/alacak notu mutabakatı')
        if missing:
            exclude('acceptance_before_payment', 'Avans türü veya asıl fatura/sipariş bağlantısı doğrulanamayan ödemeler var.')
            f = fact('İncelenen ödeme tarihi', str(payment.date), links)
            add('acceptance_before_payment', 'insufficient_evidence', 'Ödeme ile teslim/kabul zinciri kurulamadı.', [f],
                ['TR-5018-33'], [payment.date], missing, ['Avans veya farklı bir siparişe ait ödeme olabilir.'])
            continue
        links.append(refs['orders', invoice.order_id])
        available = [r for r in receipts[invoice.order_id] if r.date <= payment.date]
        links.extend(refs['receipts', r.id] for r in available)
        if any(r.accepted and r.date < payment.date for r in available):
            coverage['acceptance_before_payment']['evaluated'] += 1
            continue
        f = fact('Kabul belgesiyle eşleştirilecek ödeme tarihi', str(payment.date), links)
        if any(r.accepted and r.date == payment.date for r in available):
            exclude('acceptance_before_payment', 'Aynı gün kabul ve ödeme kayıtlarında saat bilgisi bulunmadığından işlem sırası doğrulanamadı.')
            add('acceptance_before_payment', 'insufficient_evidence', 'Kabul ve ödeme aynı tarihte; yalnız gün bilgisiyle hangisinin önce olduğu belirlenemiyor.', [f],
                ['TR-5018-33'], [payment.date], ['Saat ve saat dilimi içeren kabul/onay ve ödeme zamanları'],
                ['Kabul ödemeden önce veya sonra gerçekleşmiş olabilir.'])
        elif body.receipts_complete:
            coverage['acceptance_before_payment']['evaluated'] += 1
            add('acceptance_before_payment', 'review_candidate', 'Tam olduğu bildirilen belgelerde ödeme tarihine kadar olumlu kabul kaydı bulunmuyor.', [f],
                ['TR-5018-33'], [payment.date], ['Ödeme usulü, tam kabul tutanağı ve yetkili onay', 'Sipariş toplamına/kalemine göre kısmi kabul kapsamı'],
                ['Özel ödeme usulü veya bildirilen veri tamlığında hata olabilir.'])
        else:
            exclude('acceptance_before_payment', 'Kabul belgesi çıkarımının tamlığı doğrulanmadı.')
            add('acceptance_before_payment', 'insufficient_evidence', 'Kabul kaydı görünmüyor; belge çıkarımı eksik olabileceği için yokluk kanıtı sayılmadı.', [f],
                ['TR-5018-33'], [payment.date], ['Ödeme tarihine kadarki tam teslim ve kabul belgeleri'],
                ['Belge sistemde var olup bu veri aktarımında bulunmayabilir.'])

    # Annual standard limits are compared only when all scope/amount attestations exist.
    threshold_checks = {o.id: check_limit(o, body.context, corpus, sources) for o in body.orders}
    for order in body.orders:
        checked = threshold_checks[order.id]
        links = [refs['orders', order.id]]
        if checked['status'] == 'not_applicable':
            exclude('direct_22d_limit', 'Alım yöntemi, kayıt durumu veya beyan edilen kurum/işlem kapsamı nedeniyle standart 22/d limiti uygulanmadı.')
        elif checked['status'] != 'compared':
            exclude('direct_22d_limit', '; '.join(checked['missing_information']))
        else:
            coverage['direct_22d_limit']['evaluated'] += 1
            if checked['above_limit']:
                limit = checked['limit']
                fids = [fact('Bildirilen KDV hariç alım tutarı', f'{order.amount:.2f} TRY', links),
                        fact('İşlem tarihinde idare sınıfına uygulanan standart 22/d limiti', f"{limit['amount']} TRY", links)]
                facts[-1]['legal_source'] = {k: limit[k] for k in ('source_id', 'version_id', 'document_sha256', 'excerpt_ids')}
                add('direct_22d_limit', 'review_candidate', 'Bildirilen KDV hariç tutar, işlem tarihindeki standart 22/d parasal limitini aşıyor.',
                    fids, ['TR-DT-14', 'TR-LIMIT-22D'], [order.date],
                    ['Alım/fiyat araştırması belgesi, adına alım yapılan idare, istisna ve özel limit belgelerinin asılları'],
                    ['Alım tutarı, seçilen 22/d kolu veya standart limit uygulanabilirliği hatalı bildirilmiş olabilir.'])

        if order.status != 'active' or order.method not in ('direct_22d', 'direct_22f'):
            exclude('direct_documents', 'Bu belge kontrolü yalnız aktif 22/d ve 22/f alımlarına uygulanır.')
            continue
        app = applicability(sources['TR-DT-4'], body.context, [order.date], corpus)
        if app['eligibility'] != 'candidate' or app['temporal_status'] != 'verified':
            exclude('direct_documents', 'Kurum kapsamı veya işlem tarihindeki belge hükmü doğrulanamadı.')
            continue
        absent = []
        if not order.approval_reference:
            absent.append('Onay belgesi ve görevlendirme dayanağı')
        if not order.market_research_reference:
            absent.append('Piyasa fiyat araştırması ve dayanak belgeleri')
        if not absent:
            coverage['direct_documents']['evaluated'] += 1
        elif not order.procurement_documents_complete:
            exclude('direct_documents', 'Onay/fiyat araştırması aktarımı tam değil; eksik referans belge yokluğu sayılamaz.')
        else:
            coverage['direct_documents']['evaluated'] += 1
            f = fact('Belge kontrolü yapılan alım tarihi', str(order.date), links)
            add('direct_documents', 'review_candidate', 'Tam olduğu bildirilen alım dosyasında zorunlu onay veya fiyat araştırması belge referansı eksik.',
                [f], ['TR-DT-4'], [order.date], absent,
                ['Belge başka sistemde bulunuyor veya tamlık beyanı hatalı olabilir; en az üç teklif veya zorunlu ilan sonucu çıkarılmaz.'])

    # Shared need, not shared supplier, is the grouping unit. The 7-day window is a heuristic.
    order_groups = defaultdict(list)
    for order in body.orders:
        if order.status != 'active' or order.method != 'direct_22d' or not order.need_id:
            exclude('split_purchase', 'Yalnız aktif, ihtiyaç kimliği bilinen 22/d alımları bu sezgisel kontrolün kapsamındadır.')
            continue
        coverage['split_purchase']['evaluated'] += 1
        order_groups[(order.buyer_id, order.need_id, order.currency)].append(order)
    for group in order_groups.values():
        ordered = sorted(group, key=lambda r: (r.date, r.id))
        last_window = set()
        for start, first in enumerate(ordered):
            window = [r for r in ordered[start:] if (r.date-first.date).days <= SPLIT_WINDOW_DAYS]
            ids = {r.id for r in window}
            if len(window) < 2 or ids <= last_window:
                continue
            last_window = ids
            links = [refs['orders', r.id] for r in window]
            fids = [fact('Aynı ihtiyaca bağlı yakın tarihli 22/d alımı sayısı', str(len(window)), links),
                    fact('Alımlar arasındaki gün sayısı', str((window[-1].date-first.date).days), links),
                    fact('Aynı para birimindeki alım toplamı', f'{sum((r.amount for r in window), Decimal(0)):.2f} {first.currency}', links),
                    fact('Kayıtlı alım yöntemi', '22/d', links)]
            pattern = split_pattern(window, threshold_checks)
            source_ids = ['TR-4734-5', 'TR-DT-14']
            if pattern['status'] == 'compared':
                limit = threshold_checks[first.id]['limit']
                fids.append(fact('Aynı dönem ve idare sınıfı için doğrulanan standart limit', f"{limit['amount']} TRY", links))
                facts[-1]['legal_source'] = {k: limit[k] for k in ('source_id', 'version_id', 'document_sha256', 'excerpt_ids')}
                source_ids.append('TR-LIMIT-22D')
            missing = ['Yıllık ihtiyaç planı, bağımsız ihtiyaç gerekçeleri ve istisna belgeleri']
            if pattern['status'] != 'compared':
                missing.insert(0, 'İşlem tarihinde geçerli 22/d limiti, yararlanıcı idare ve vergi esası')
            add('split_purchase', 'review_candidate', 'Aynı alıcı ve ihtiyaç için kısa aralıkta birden çok 22/d alımı var; bölünme amacı doğrulanmadı.', fids,
                source_ids, [r.date for r in window], missing,
                ['Bağımsız veya öngörülemeyen ihtiyaçlar olabilir; yakınlık tek başına hukuka aykırılık değildir.'])
            findings[-1]['threshold_pattern'] = pattern

    for check in evaluate_lines(body) + evaluate_medical(body, corpus, sources) + evaluate_committees(body, corpus, sources):
        key = check['control']
        if check['status'] == 'not_applicable':
            exclude(key, check['observation'])
            continue
        if check['status'] == 'insufficient_evidence':
            exclude(key, check['observation'])
        else:
            coverage[key]['evaluated'] += 1
        if check['status'] != 'no_signal':
            links = [refs[t, id] for t, id in check['evidence_keys'] if (t, id) in refs]
            values = check['values'] or [('Eşleştirme durumu', 'Belge bağlantısı doğrulanamadı')]
            fids = [fact(label, value, links) for label, value in values]
            source_ids = check.get('source_ids', ['TR-5018-33', 'TR-GOODS-ACCEPTANCE'] if key == 'line_acceptance' else [])
            add(key, check['status'], check['observation'], fids, source_ids, check['dates'],
                check['missing_information'], check['alternative_explanations'])
            if key == 'line_acceptance' and any(orders[id].method in ('direct_22d', 'direct_22f')
                                               for t, id in check['evidence_keys'] if t == 'orders' and id in orders):
                app = findings[-1]['legal_references'][-1]['applicability']
                app['eligibility'] = 'out_of_scope'
                app['reasons'].append('Doğrudan temin kaydı, bu yönetmeliğin ihale sonucu mal alımı kapsamına otomatik alınmaz.')

    controls = []
    for key, title in titles.items():
        related = [f for f in findings if f['control'] == key]
        c = coverage[key]
        incomplete = key == 'payment_repeat' and not body.payments_complete
        status = 'review_candidate' if any(f['status'] == 'review_candidate' for f in related) else (
            'insufficient_evidence' if c['excluded'] or not c['evaluated'] or incomplete else 'no_signal')
        controls.append({'id': key, 'title': title, 'status': status, **c})
    case = body.model_dump(mode='json', exclude={'provider'})
    implementation = engine_fingerprint()
    return {'version': VERSION, 'case_sha256': digest(case), 'context': body.context.model_dump(mode='json'),
            'controls': controls, 'findings': findings, 'facts': facts, 'evidence': evidence,
            'sources': list(sources.values()), 'source_verification': corpus.summary(),
            'threshold_checks': list(threshold_checks.values()),
            'engine_sha256': implementation,
            'analysis_sha256': digest({'case': case, 'corpus': corpus.registry_sha256, 'version': VERSION,
                                      'engine_sha256': implementation}),
            'submitted_exception': body.exception_note or None,
            'data_completeness': {'receipts': body.receipts_complete, 'payments': body.payments_complete,
                                  'order_lines': body.order_lines_complete, 'invoice_lines': body.invoice_lines_complete,
                                  'receipt_lines': body.receipt_lines_complete},
            'method': {'kind': 'deterministic_controls', 'split_window_days': SPLIT_WINDOW_DAYS,
                       'window_is_legal_deadline': False,
                       'monetary_threshold_applied': any(c['status'] == 'compared' for c in threshold_checks.values())},
            'legal_validation': False, 'semantic_validation': False, 'included_in_benchmark': False,
            'real_precision': None, 'real_recall': None, 'confirmed_violation_count': None}
