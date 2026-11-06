"""Scoped source cards backed by pinned official files and dated provisions."""
from copy import deepcopy
from payables_system2.protocol import digest
from .corpus import Corpus

CARDS = [
    {
        'id': 'TR-GOODS-COMMITTEE-6',
        'law': 'Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik',
        'article': '2 ve 6 · birinci ve ikinci fıkra', 'title': 'Mal muayene ve kabul komisyonunun kuruluşu',
        'authority': 'Kamu İhale Kurumu', 'document_id': 'kik-goods',
        'url': 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1426',
        'summary': 'Yetkili makam, biri başkan ve biri işin uzmanı olmak üzere en az üç ve tek sayıda kişi ile yedek üyelerden komisyon kurar. Komisyonun tamamı ara denetimi gerçekleştiren personelden oluşturulamaz.',
        'mapping_limit': 'İhale sonucu mal alımıyla sınırlı. Doğrudan temin, hizmet ve yapım işlerine otomatik uygulanmaz. Bildirilen sayılar ve belge referansları, kişilerin yetkisini veya belgenin gerçekliğini doğrulamaz. İlan/yazılı duyuru tarihi 22.07.2005 öncesi işler bu sürümle değerlendirilmez. Bütün kuruluş şartları, ceza ve kamu zararı kapsam dışında.',
        'edition': 'KİK güncel m.6/1–2, özgün 22.06.2005 değişiklik m.2, geçici m.1 ve m.14 ile eşleşti. Arşiv başlangıcı 22.07.2005; güncel metin gözlemi 01.11.2026. Değişiklik ve özgün nüsha 06.11.2026 tarihinde alındı.',
        'scope': 'goods', 'accessed_on': '2026-11-06',
    },
    {
        'id': 'TR-GOODS-COMMITTEE-7B',
        'law': 'Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik',
        'article': '2 ve 7 · (b)', 'title': 'Her muayenede komisyonun fiilî katılımı',
        'authority': 'Kamu İhale Kurumu', 'document_id': 'kik-goods',
        'url': 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1426',
        'summary': 'Komisyon üyeleri her muayenede hazır bulunmak zorundadır.',
        'mapping_limit': 'İhale sonucu mal alımıyla sınırlı. İmza, kabul onayı veya çoğunluk oyu fiilî katılım yerine kullanılamaz. Asıl/yedek görevlendirmeleri, kişi kimlikleri ve muayene tutanağı ayrıca incelenir. Katılım sayısı eşitliği teknik kaliteyi veya kabul kararının hukuki geçerliliğini kanıtlamaz.',
        'edition': 'Özgün 2002 KİK nüshası ve güncel dosyada m.7(b) aynı; m.30 başlangıcı 01.01.2003. Güncel metin gözlemi 01.11.2026; bütün yönetmelik zinciri doğrulanmadı.',
        'scope': 'goods', 'accessed_on': '2026-11-06',
    },
    {
        'id': 'TR-4734-22F', 'law': '4734 sayılı Kamu İhale Kanunu', 'article': '22 · birinci fıkra (f)',
        'title': '22/f tıbbi alım gerekçesi', 'authority': 'Kamu İhale Kurumu / TBMM',
        'url': 'https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx', 'document_id': 'kik-4734',
        'summary': '22/f; stoklanması ekonomik olmayan veya acil durumlarda kullanılacak belirtilen tıbbi ürünleri, hastaya göre belirlenen hastaya özgü sarf malzemelerini ve test/tetkik sarfı alımlarını düzenler.',
        'mapping_limit': 'Tıbbi ürün olmak tek başına 22/f gerekçesi değildir. Bildirilen ürün ve gerekçe eşleşmesi yalnız üst veri kontrolüdür. Asıl belge, alternatif bent, test/tetkik sarfının nitelendirilmesi ve somut kapsam uzman tarafından incelenmelidir. Yeni bir zorunlu belge türü veya hukuka aykırılık kararı üretilmez.',
        'edition': 'KİK güncel bent metni + TBMM 5812 m.8, m.35(a) ve 05.12.2008/27075 yayım kaydı. Yalnız bu bent için başlangıç doğrulandı.',
        'scope': 'procurement', 'accessed_on': '2026-11-01',
    },
    {
        'id': 'TR-GOODS-ACCEPTANCE', 'law': 'Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik',
        'article': '2 ve 24', 'title': 'Mal alımında kapsam ve kısmi kabul', 'authority': 'Kamu İhale Kurumu',
        'url': 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1426', 'document_id': 'kik-goods',
        'summary': 'Kapsam, ihale sonucu teslim edilen malların muayene ve kabulüdür. İhale dokümanında belirtilmiş olması koşuluyla tamamlanmış ve bağımsız kullanılabilen bölümler için kısmi kabul yapılabilir.',
        'mapping_limit': 'Yalnız m.2 ve m.24. Doğrudan temine otomatik uygulanmaz; sözleşme rejimi, ihale dokümanı ve kısmi kabul koşulları belgeyle doğrulanmalıdır. Miktar eşleşmesi teknik kalite veya hukuki kabul kararı değildir.',
        'edition': 'KİK resmî 18.05.2024 değişiklik işlenmiş dosya; seçilen hükümler değişikliksiz, m.30 başlangıcı 01.01.2003. Değişmiş m.13/25 tarih zinciri kapsam dışında.',
        'scope': 'goods', 'accessed_on': '2026-11-01',
    },
    {
        'id': 'TR-213-230', 'law': '213 sayılı Vergi Usul Kanunu', 'article': '230 · bent 1-3',
        'title': 'Fatura kimliği ve şekli', 'authority': 'Gelir İdaresi Başkanlığı',
        'url': 'https://gib.gov.tr/mevzuat/kanun/434/madde/7130',
        'summary': 'Faturada düzenleme tarihi, seri/sıra numarası ve taraf bilgileri bulunması gerekir. Bu bilgiler belge kimliğini karşılaştırmaya yardım eder.',
        'mapping_limit': 'Aynı fatura numarasının ERP içinde birden çok bulunması, bu maddenin ihlal edildiğini tek başına kanıtlamaz; aynı belgenin iki aktarımı olabilir.',
        'edition': 'Yalnız bent 1-3: güncel GİB metni ve TBMM 2365 m.34/99 ile 01.01.1981 başlangıcı doğrulandı. Bent 5 ve sevk irsaliyesi tarih zinciri bu kartta değerlendirilmez.',
        'document_id': 'gib-230',
        'scope': 'invoice', 'accessed_on': '2026-11-01',
    },
    {
        'id': 'TR-5018-33', 'law': '5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu', 'article': '33 · birinci fıkra',
        'title': 'Giderin gerçekleştirilmesi', 'authority': 'Adalet Bakanlığı UYAP / TBMM',
        'url': 'https://mevzuat.adalet.gov.tr/mevzuat/102938',
        'summary': 'Kamu bütçesinden giderin gerçekleştirilmesinde alımın usule uygunluğu, yetkili onay ve gerçekleştirme belgeleri aranır; ödeme hak sahibine yapılır.',
        'mapping_limit': 'Ödeme/teslim uyumsuzluğu inceleme işaretidir. Avans, özel ödeme usulü, kısmi kabul ve kurumun kanun kapsamı ayrıca incelenir.',
        'edition': 'Yalnız m.33/1: TBMM ilk cümle, 5436 m.10/a-9 ve 18/f başlangıcı ile UYAP 2026 resmî konsolide metni eşleşti. 01.01.2006–03.11.2026 aralığı; diğer fıkra ve tüm kanun zinciri doğrulanmış sayılmaz.',
        'document_id': 'uyap-5018-2026',
        'scope': 'budget', 'accessed_on': '2026-11-03',
    },
    {
        'id': 'TR-5018-71', 'law': '5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu',
        'article': '71 · birinci fıkra ve ikinci fıkra (a), (b)',
        'title': 'Kamu zararı koşulları · fazla veya karşılıksız ödeme', 'authority': 'Adalet Bakanlığı UYAP / TBMM',
        'url': 'https://mevzuat.adalet.gov.tr/mevzuat/102938', 'document_id': 'uyap-5018-2026',
        'summary': 'Kamu zararı değerlendirmesinde görevlinin kasıt, kusur veya ihmali, mevzuata aykırı işlemle nedensellik ve kamu kaynağında azalma/artışa engel birlikte aranır. Belirlenen karşılıktan fazla ödeme ve mal/hizmet alınmadan ödeme seçili ölçütlerdendir.',
        'mapping_limit': 'Yalnız m.71/1 ve m.71/2 (a),(b). ERP tutar farkı veya kabul kaydının yokluğu kamu zararını kanıtlamaz. Fiilî teslim, hak sahibi, avans/mahsup, kusur, hukuka aykırılık, nedensellik ve gerçek kaynak kaybı ayrı delil gerektirir. Tahsil ve ceza hükümleri değerlendirilmez.',
        'edition': '5628 m.4 ilk fıkra değişikliği, m.6 ve TBMM yayım kaydıyla 04.05.2007 başlangıcı. Seçili (a),(b), özgün 5018 ve güncel UYAP ile eşleşti; 03.11.2026 son gözlem. Diğer fıkralar ve bütün kanun doğrulanmadı.',
        'scope': 'budget', 'accessed_on': '2026-11-03',
    },
    {
        'id': 'TR-4734-5', 'law': '4734 sayılı Kamu İhale Kanunu', 'article': '5',
        'title': 'Temel ilkeler · yalnız üçüncü fıkra', 'authority': 'Kamu İhale Kurumu',
        'url': 'https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx',
        'current_source_url': 'https://www.kik.gov.tr/Mevzuat.aspx?AnaSayfa=true&keyword=4734',
        'summary': 'Kanun temel alım ilkelerini düzenler; eşik değerlerin altında kalmak amacıyla alımların parçalara bölünmesini yasaklar.',
        'mapping_limit': 'Yakın tarihte aynı ihtiyaç için birden çok alım, amaç unsurunu veya parasal limit aşımını kanıtlamaz. İhtiyaç planı, istisna, yöntem ve işlem tarihindeki sınırlar incelenmelidir.',
        'edition': 'KİK güncel değişiklikler işlenmiş dosya; yalnız m.5/3 ve m.69 yürürlük delili doğrulandı. Dosyada 24.07.2026 değişiklikleri de bulunur.',
        'document_id': 'kik-4734',
        'scope': 'procurement', 'accessed_on': '2026-11-01',
    },
    {
        'id': 'TR-DT-14', 'law': 'Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ', 'article': '14',
        'title': 'Parasal limit, bölünme ve adına alım yapılan idare', 'authority': 'Kamu İhale Kurumu',
        'url': 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1454', 'document_id': 'kik-dt',
        'summary': 'Fiyat araştırmasında parasal sınırın aşılması halinde ihale yoluna gidilir. İhale usulleriyle karşılanması gereken ihtiyaçlar limite göre bölünemez. Başka idare adına alımda yararlanıcı idarenin limiti esas alınır.',
        'mapping_limit': 'Yalnız m.14/3-5 doğrulandı. Temsil/ağırlama kolu, özel artırılmış limitler ve ihtiyaçların bağımsızlığı ayrıca değerlendirilmelidir.',
        'edition': '11.07.2023/32245; yürürlük 01.02.2024; KİK 23.08.2024 değişiklikler işlenmiş nüsha.',
        'scope': 'procurement', 'accessed_on': '2026-11-01',
    },
    {
        'id': 'TR-DT-4', 'law': 'Doğrudan Temin Yöntemiyle Yapılacak Alımlara İlişkin Tebliğ', 'article': '4',
        'title': 'Onay ve piyasa fiyat araştırması belgeleri', 'authority': 'Kamu İhale Kurumu',
        'url': 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1454', 'document_id': 'kik-dt',
        'summary': 'Alım için onay belgesi düzenlenir; onaydan sonra görevlendirilen kişiler piyasa fiyat araştırması yapar ve dayanaklarını onay belgesine ekler.',
        'mapping_limit': 'Yalnız m.4/2. Referansların varlığı içerik ve zaman sırasını kanıtlamaz. Üç teklif veya her alımda zorunlu ilan şartı üretilmez.',
        'edition': '01.02.2024 yürürlük; 23.08.2024 eklemesi m.4/1 içindir, m.4/2 yerine kullanılmaz.',
        'scope': 'procurement', 'accessed_on': '2026-11-01',
    },
    {
        'id': 'TR-LIMIT-22D', 'law': 'Kamu İhale Tebliğleri · 2025/1 ve 2026/1', 'article': '3',
        'title': 'İşlem tarihindeki standart 22/d limitleri', 'authority': 'Kamu İhale Kurumu',
        'url': 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1541', 'document_id': 'kik-limit-2026',
        'summary': 'Standart 22/d parasal limitleri 2025 ve 2026 tebliğlerinin yürürlük dönemine ve adına alım yapılan idarenin büyükşehir sınırı içinde olup olmamasına göre seçilir.',
        'mapping_limit': 'Temsil/ağırlama koluna, 22/f tıbbi alımlarına, özel artırılmış limitlere, yabancı para veya KDV dahil/bilinmeyen tutara otomatik uygulanmaz.',
        'edition': '2025/1: 24.01.2025/32792; 2026/1: 22.01.2026/33145. İki dönemin başlangıcı tebliğ m.5 ile açıkça belirtilir.',
        'scope': 'procurement', 'accessed_on': '2026-11-01',
    },
    {
        'id': 'TR-KGT-22-REPEALED', 'law': 'Kamu İhale Genel Tebliği · kaldırılan hüküm', 'article': '22',
        'title': 'Eski doğrudan temin maddesi · kaldırıldı', 'authority': 'Kamu İhale Kurumu',
        'url': 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1556', 'document_id': 'kik-kgt-2026',
        'summary': 'Genel Tebliğ m.22, 11.07.2023 tarihli değişiklikle 01.02.2024 itibarıyla kaldırılmıştır.',
        'mapping_limit': 'Kaldırılan hüküm 2024 ve sonrası alımlara güncel gerekçe olarak getirilemez; yeni Doğrudan Temin Tebliği kullanılır.',
        'edition': '09.05.2026 yürürlük tarihli güncel KİK nüshası, m.22 kaldırma kaydı.',
        'scope': 'procurement', 'accessed_on': '2026-11-01',
    },
    {
        'id': 'TR-EKAP-VAT', 'law': 'EKAP resmî teknik açıklaması', 'article': 'SSS 10',
        'title': 'Tutarın KDV esası · teknik kaynak', 'authority': 'Kamu İhale Kurumu / EKAP',
        'url': 'https://ekap.kik.gov.tr/EKAP/Ortak/EKAPSSS.html?tip=1', 'document_id': 'ekap-faq',
        'summary': 'EKAP doğrudan temin alanında tutarların KDV hariç girileceğini belirtir.',
        'mapping_limit': 'Teknik açıklama kanun/tebliğ değildir. Sayfanın eski tutarları yıllık limit seçimine alınmaz; yalnız KDV esası için kullanılır.',
        'edition': 'Resmî SSS sayfası, doğrudan temin veri girişi sorusu. Tarihsel geçerlilik iddiası yoktur.',
        'scope': 'procurement', 'accessed_on': '2026-11-01',
    },
]


def catalog(corpus=None):
    corpus = corpus or Corpus()
    cards = deepcopy(CARDS)
    for card in cards:
        card['card_sha256'] = digest(card)  # Summary identity, independent of file provenance.
        doc = corpus.documents[card['document_id']]
        provision = corpus.data['provisions'][card['id']]
        versions = deepcopy(provision.get('versions', []))
        ids = list(dict.fromkeys(provision.get('snapshot_excerpt_ids', []) + [id for v in versions for id in v['excerpt_ids']]))
        card.update(text_kind='curated_paraphrase', effective_from=min((v['effective_from'] for v in versions), default=None),
                    effective_to=provision.get('repealed_from'),
                    temporal_validation=bool(versions) and all(corpus.proof_valid(v['excerpt_ids']) for v in versions),
                    document_sha256=doc['sha256'] if doc['verified'] else None,
                    source_integrity='verified' if doc['verified'] else 'failed',
                    verification_scope=provision['scope'], provision_versions=versions,
                    verified_through=provision.get('verified_through', str(corpus.checked_on)),
                    source_excerpts=[corpus.excerpts[id] for id in ids])
    return cards


def applicability(card, context, dates, corpus=None):
    """Institution eligibility and temporal validation remain separate dimensions."""
    reasons = []
    if context.country != 'TR':
        eligibility = 'out_of_scope' if context.country == 'foreign' else 'unknown'
        reasons.append('Türk mevzuatı için Türkiye işlem kapsamı doğrulanmalı.')
    else:
        scope = {'budget': context.budget_scope, 'procurement': context.procurement_scope,
                 'goods': context.acceptance_scope}.get(card['scope'])
        if scope == 'exempt' or (card['scope'] == 'budget' and context.institution_type in ('private_hospital', 'private_company')):
            eligibility = 'out_of_scope'
            reasons.append('Bu düzenleme için kurum/işlem kapsamı dışında.')
        elif card['scope'] in ('procurement', 'goods') and context.institution_type in ('private_hospital', 'private_company'):
            # A scope checkbox and a free-text reference cannot resolve a
            # conflicting legal status. Do not infer either public-law
            # applicability or a blanket exemption from private legal form.
            eligibility = 'unknown'
            reasons.append('Kurum türü ile kamu ihale kapsamı beyanı birlikte doğrulanmalı. Özel kurum olarak bildirilen kayıtta tüzel kişilik, kamu kontrolü ve işlem rejimi açıklığa kavuşmadan bu hüküm uygulanabilir sayılmadı.')
        elif scope is not None and (scope == 'unknown' or not context.scope_reference):
            eligibility = 'unknown'
            reasons.append('Kapsam ve istisna değerlendirmesinin belge referansı eksik.')
        elif context.institution_type == 'unknown' and scope is not None:
            eligibility = 'unknown'
            reasons.append('Kurumun hukuki statüsü bilinmiyor.')
        else:
            eligibility = 'candidate'
        if card['scope'] == 'goods':
            if context.procurement_scope == 'exempt' or context.acceptance_scope == 'exempt':
                eligibility = 'out_of_scope'
            elif context.procurement_scope != 'included' or not context.acceptance_scope_reference:
                eligibility = 'unknown'
                reasons.append('Mal alımı sözleşme rejimi ve kısmi kabul dayanağı ayrıca belgelenmeli.')
    corpus = corpus or Corpus()
    resolutions = [corpus.resolve(card['id'], d) for d in sorted({str(d) for d in dates})]
    statuses = {r['status'] for r in resolutions}
    temporal = 'verified' if statuses == {'verified'} else ('partial' if 'verified' in statuses else 'unverified')
    if 'integrity_failed' in statuses or card['source_integrity'] != 'verified':
        temporal = 'integrity_failed'
    reasons.append('İşlem tarihlerindeki belirtilen fıkra sürümü resmî metin ve yürürlük deliliyle eşleşti.' if temporal == 'verified'
                   else 'Bu tarihlerdeki hüküm sürümünün tamamı doğrulanamadı; kaynak ve tarih sonuçlarını inceleyin.')
    reasons.append('Kurum kapsamı beyanı, özel hükümler ve somut işlem belgeleri ayrıca incelenmelidir.')
    return {'eligibility': eligibility, 'temporal_status': temporal, 'date_resolutions': resolutions,
            'transaction_dates': sorted({str(d) for d in dates}), 'reasons': reasons,
            'legal_conclusion_allowed': False}
