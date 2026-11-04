"""Build the pinned legal corpus from official downloads staged in output/legal-research.

No network, inference, or approval of new legal text occurs here. Source URLs and
selectors are explicit; rebuilding after a source change still requires checking
the affected text and effectivity basis. Uses only the Python standard library.
"""
from pathlib import Path
from io import BytesIO
from html.parser import HTMLParser
import gzip
import hashlib
import json
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / 'output/legal-research/raw'
DEST = ROOT / 'procurement_legal/corpus'
CHECKED_ON = '2026-11-01'


class Text(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []
    def handle_data(self, text):
        self.parts.append(text)


def plain(html):
    parser = Text(); parser.feed(html)
    return ' '.join(' '.join(parser.parts).split())


def paragraphs(data):
    node = ET.fromstring(zipfile.ZipFile(BytesIO(data)).read('word/document.xml'))
    return [''.join(p.itertext()) for p in node.findall('.//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')]


def build():
    DEST.mkdir(parents=True, exist_ok=True)
    docs, excerpts, provisions = {}, {}, {}

    def document(id, file, url, kind='docx', encoding='utf-8', member=None):
        data = (STAGING/file).read_bytes()
        packed = file.endswith('.json') or file.endswith('.html')
        stored = file + '.gz' if packed else file
        target = DEST/stored
        target.write_bytes(gzip.compress(data, mtime=0) if packed else data)
        docs[id] = {'id': id, 'file': stored, 'compression': 'gzip' if packed else None,
                    'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), 'url': url,
                    'kind': kind, 'encoding': encoding, 'retrieved_on': CHECKED_ON}
        if member:
            docs[id]['member'] = member
            inner = zipfile.ZipFile(BytesIO(data)).read(member)
            docs[id]['member_sha256'] = hashlib.sha256(inner).hexdigest()
            return ' '.join(inner.decode('utf-16le', errors='ignore').split()) if kind == 'zip_legacy_word' else paragraphs(inner)
        if kind == 'docx':
            return paragraphs(data)
        return data

    law = document('kik-4734', '4734.docx', 'https://dosyalar.kik.gov.tr/genel/IhaleGovTr/Kanunlar/4734.docx')
    direct = document('kik-dt', 'direct-temin-2024.docx', 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1454')
    lim25 = document('kik-limit-2025', 'limit-teblig-2025.docx', 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1473')
    lim26 = document('kik-limit-2026', 'limit-teblig-2026.docx', 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1541')
    document('kik-limit-comparison', 'limits-2026.pdf', 'https://dosyalar.kik.gov.tr/yardim/dokumanlar/2026_Esik_Degerler_Parasal_Limitler_Karsilastirma.pdf', 'pdf')
    document('hmb-5018-archive', '5018-hmb.pdf', 'https://ms.hmb.gov.tr/uploads/2019/01/I-1-5018-Say%C4%B1l%C4%B1-Kamu-Mal%C3%AE-Y%C3%B6netimi-ve-Kontrol-Kanunu.pdf', 'pdf')
    gib = document('gib-230', 'gib-230-api-4.json', 'https://gib.gov.tr/api/gibportal/mevzuat/madde/findById?maddeId=7130&status=2', 'gib_json')
    faq = document('ekap-faq', 'ekap-faq.html', 'https://ekap.kik.gov.tr/EKAP/Ortak/EKAPSSS.html?tip=1', 'html', 'cp1254')
    kz = zipfile.ZipFile(STAGING/'kgt-2026-05.zip')
    member = next(n for n in kz.namelist() if n.endswith('.docx') and 'ekler' not in n.lower())
    kgt = document('kik-kgt-2026', 'kgt-2026-05.zip', 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1556', 'zip_docx', member=member)
    for id in (38, 197, 126):
        document(f'kik-index-{id}', f'kik-category-{id}.json', f'https://www.kik.gov.tr/MevzuatData.asmx/TekItemGetir?ItemID={id}', 'json')
    document('tbmm-2365', 'vuk-2365-tbmm.pdf', 'https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc064/kanunmgkc064/kanunmgkc06402365.pdf', 'pdf')
    document('tbmm-5812', 'tbmm-5812.pdf', 'https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc093/kanuntbmmc093/kanuntbmmc09305812.pdf', 'pdf')
    document('hmb-5018-2024', '5018-hmb-2024.pdf', 'https://ms.hmb.gov.tr/uploads/sites/23/2024/07/KAMU-MALI-YONETIMI-VE-KONTROL-KANUNU-1.pdf', 'pdf')
    document('kik-index-25', 'kik-category-25.json', 'https://www.kik.gov.tr/MevzuatData.asmx/TekItemGetir?ItemID=25', 'json')
    gz = zipfile.ZipFile(STAGING/'goods-acceptance.zip')
    goods_member = next(n for n in gz.namelist() if n.endswith('.doc'))
    goods = document('kik-goods', 'goods-acceptance.zip', 'https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1426', 'zip_legacy_word', member=goods_member)

    def excerpt(id, doc, text, locator):
        if not text:
            raise ValueError('Empty source excerpt: '+id)
        excerpts[id] = {'id': id, 'document_id': doc, 'text': text,
                        'text_sha256': hashlib.sha256(text.encode()).hexdigest(), 'locator': locator}
        return id

    def select(ps, prefix):
        found = [(i, t) for i, t in enumerate(ps) if t.startswith(prefix)]
        if len(found) != 1:
            raise ValueError(f'Expected one paragraph: {prefix}: {len(found)}')
        return found[0]

    def para(id, doc, ps, prefix):
        i, text = select(ps, prefix)
        return excerpt(id, doc, text, {'kind': 'paragraph', 'index': i})

    p5 = para('4734-5p3', 'kik-4734', law, 'Eşik değerlerin altında kalmak amacıyla')
    commencement = para('4734-69', 'kik-4734', law, 'Madde 69-')
    p22d = para('4734-22d', 'kik-4734', law, 'd) Büyükşehir belediyesi sınırları')
    p22f = para('4734-22f', 'kik-4734', law, 'f) (Değişik: 20/11/2008-5812/8 md.) Özelliğinden')
    dt_start = para('dt-start', 'kik-dt', direct, 'MADDE 22-')
    p4 = para('dt-4p2', 'kik-dt', direct, '(2) Alımlar için onay belgesi')
    p14 = [para('dt-14p'+str(i), 'kik-dt', direct, prefix) for i, prefix in [
        (3, '(3) Parasal limitler dâhilinde'), (4, '(4) Kanunun 18 inci maddesinde'),
        (5, '(5) Alım yapacak idarenin tabi olduğu')]]
    repealed = para('kgt-22-repeal', 'kik-kgt-2026', kgt, 'Madde 22-(Değişik: 13/4/2013-')
    gib_data = json.loads(gib)['resultContainer']
    assert gib_data['id'] == 7130 and gib_data['kanunNo'] == '213' and gib_data['status'] == 2 and gib_data['deleted'] is False
    excerpt('vuk-230-snapshot', 'gib-230', plain(gib_data['description']), {'kind': 'gib_description', 'id': 7130})
    vuk_identity = excerpt('vuk-230-identity', 'gib-230', plain(gib_data['description']).split(' 4. ')[0], {'kind': 'gib_fragment', 'id': 7130})
    # pypdf is pinned in requirements; exact excerpts stay anchored to official bytes/page.
    from pypdf import PdfReader
    def pdf_fragment(id, doc, page, start, end):
        meta = docs[doc]
        meta.setdefault('extract_pages', [])
        if page not in meta['extract_pages']:
            meta['extract_pages'].append(page)
        text = ' '.join(PdfReader(STAGING/meta['file']).pages[page-1].extract_text().split())
        a = text.index(start); b = text.index(end, a) if end else len(text)
        return excerpt(id, doc, text[a:b].strip(), {'kind': 'pdf_page_fragment', 'page': page})
    vuk_amendment = pdf_fragment('2365-34-identity', 'tbmm-2365', 6, 'MADDE 34.', '4. Malın')
    vuk_start = pdf_fragment('2365-99', 'tbmm-2365', 19, 'MADDE 99.', 'Yürütme :')
    medical_publication = pdf_fragment('5812-publication', 'tbmm-5812', 1, '(Resmi Gazete ile yayımı:', 'MADDE 1-')
    medical_amendment = pdf_fragment('5812-8f', 'tbmm-5812', 6, 'MADDE 8-', '“h)')
    medical_start = pdf_fragment('5812-35', 'tbmm-5812', 24, 'MADDE 35-', 'MADDE 36-')
    budget_snapshot = pdf_fragment('5018-33p1-snapshot', 'hmb-5018-2024', 20, 'Madde 33-', 'Gerçekleştirme görevlileri,')
    goods_proof = []
    for id, text in [
        ('goods-2', 'Madde 2- Bu Yönetmelik, 4734 sayılı Kamu İhale Kanunu kapsamındaki kamu kurum ve kuruluşlarının, bu Kanun hükümlerine göre yaptıkları ihaleler sonucunda teslim edilen mal için 4735 sayılı Kamu İhale Sözleşmeleri Kanununun 11 inci maddesi uyarınca kuracakları muayene ve kabul komisyonlarının kuruluş ve çalışma esasları ile ara denetim, muayene ve kabul işlemlerinde uygulanacak esas ve usulleri kapsar.'),
        ('goods-24', 'Madde 24- İhale dokümanında belirtilmiş olması şartıyla, taahhüt konusu işin tamamlanmış ve müstakil kullanıma elverişli bölümleri için kısmi kabul yapılabilir. Kısmi kabul yapılan bölümler için bu Yönetmelik hükümleri aynen uygulanır.'),
        ('goods-30', 'Madde 30- Bu Yönetmelik 01.01.2003 tarihinde yürürlüğe girer.')]:
        assert text in goods, id
        goods_proof.append(excerpt(id, 'kik-goods', text, {'kind': 'legacy_word_fragment', 'review': 'Word conversion cross-check; original compound-file UTF16 fragment'}))
    faq_text = plain(faq.decode('cp1254'))
    quote = 'Doğrudan temin alanından girilen veriler KDV hariç, aylık girilmelidir.'
    assert quote in faq_text
    excerpt('faq-vat', 'ekap-faq', quote, {'kind': 'html_text_fragment'})

    def version(id, start, proof, basis, end=None):
        return {'version_id': id, 'effective_from': start, 'effective_to': end,
                'verified_through': CHECKED_ON, 'excerpt_ids': proof,
                'temporal_basis': basis, 'verification': 'official_text_and_commencement'}

    provisions['TR-4734-5'] = {'scope': 'Yalnız madde 5 üçüncü fıkra; bütün madde veya bütün kanun değildir.',
        'versions': [version('4734-5p3-20030101', '2003-01-01', [p5, commencement],
            'KİK güncel işlenmiş metninde değişiklik notu bulunmayan üçüncü fıkra; m.69 açık başlangıç tarihi.')]}
    provisions['TR-4734-22F'] = {'scope': 'Yalnız m.22 birinci fıkra (f) bendi. Ürün ve gerekçe üst verisi hukuki uygunluk kararı değildir; test/tetkik sarfı ve somut ürün nitelendirmesi uzman incelemesi gerektirir.',
        'versions': [version('4734-22f-20081205', '2008-12-05', [p22f, medical_publication, medical_amendment, medical_start],
            'KİK güncel bent metni ve değişiklik notu 5812 m.8 ile karşılaştırıldı. TBMM resmî nüshası yayın tarihini 05.12.2008/27075 olarak verir; 5812 m.35(a) m.8 için yayım tarihinde yürürlük öngörür. Kabul tarihi 20.11.2008 başlangıç değildir.')]}
    provisions['TR-DT-14'] = {'scope': 'Yalnız madde 14 üçüncü, dördüncü ve beşinci fıkralar.',
        'versions': [version('dt-14p3-5-20240201', '2024-02-01', p14+[dt_start],
            'Tebliğ m.22 açık yürürlük tarihi; KİK güncel metninde bu fıkralarda değişiklik yok; değişiklik listesi 23.08.2024 yalnız m.4/1 eklemesini gösterir.')]}
    provisions['TR-DT-4'] = {'scope': 'Yalnız madde 4 ikinci fıkra; üç teklif veya zorunlu ilan şartı değildir.',
        'versions': [version('dt-4p2-20240201', '2024-02-01', [p4, dt_start],
            'Tebliğ m.22 ve güncel fıkranın değişikliksiz metni; m.4/1 eklemesi bu fıkraya taşınmaz.')]}
    provisions['TR-213-230'] = {'scope': 'Yalnız m.230 bent 1-3: fatura tarihi/numarası ve taraf kimliği. Bent 5 sevk irsaliyesi değişikliği kapsam dışıdır.',
        'versions': [version('vuk-230-b1-3-19810101', '1981-01-01', [vuk_identity, vuk_amendment, vuk_start],
            'GİB güncel bent 1-3 metni, TBMM 2365 m.34 ve m.99 diğer hükümler için açık 01.01.1981 başlangıcı; 1985 değişikliği yalnız bent 5 içinde işaretlidir.')]}
    provisions['TR-5018-33'] = {'scope': 'HMB 2024 konsolide nüshasında m.33/1 özgün metni doğrulandı. 2026 güncel değişiklik zinciri doğrulanamadığından otomatik tarih gerekçesi yapılamaz.',
        'versions': [], 'snapshot_excerpt_ids': [budget_snapshot]}
    provisions['TR-GOODS-ACCEPTANCE'] = {'scope': 'Yalnız değişiklik notu bulunmayan m.2 kapsam, m.24 kısmi kabul ve m.30 başlangıç. Teknik şartname ve kabul kararının hukuki geçerliliği ayrıca incelenir.',
        'versions': [version('goods-2-24-20030101', '2003-01-01', goods_proof,
            'KİK güncel listesinde 18.05.2024 değişiklik işlenmiş resmî dosya; seçilen m.2 ve m.24 değişikliksiz, m.30 açık başlangıç. Değişmiş m.13/25 için tarih iddiası yapılmaz.')]}
    provisions['TR-KGT-22-REPEALED'] = {'scope': 'Eski madde 22 kaldırılmıştır; güncel alıma dayanak yapılmaz.', 'versions': [], 'repealed_from': '2024-02-01', 'snapshot_excerpt_ids': [repealed]}
    provisions['TR-EKAP-VAT'] = {'scope': 'Resmî teknik açıklama; norm veya güncel parasal limit kaynağı değildir.', 'versions': [], 'snapshot_excerpt_ids': ['faq-vat']}

    limits = []
    for year, ps, doc, amounts in [(2025, lim25, 'kik-limit-2025', {'metropolitan': '800366.00', 'other': '266618.00'}),
                                   (2026, lim26, 'kik-limit-2026', {'metropolitan': '1021827.00', 'other': '340391.00'})]:
        a = para(f'limit-{year}-22d', doc, ps, 'd) 22 nci maddesinin birinci fıkrasının (d) bendinde')
        b = para(f'limit-{year}-start', doc, ps, 'MADDE 5-')
        for location, amount in amounts.items():
            assert f'{int(float(amount)):,}'.replace(',', '.') in excerpts[a]['text']
            limits.append({'version_id': f'22d-{year}-{location}', 'source_id': 'TR-LIMIT-22D',
                           'effective_from': f'{year}-02-01', 'effective_to': f'{year+1}-02-01',
                           'verified_through': CHECKED_ON, 'location': location, 'currency': 'TRY',
                           'amount': amount, 'amount_basis': 'excluding_vat', 'branch': 'monetary',
                           'excerpt_ids': [a, b], 'document_id': doc})
    provisions['TR-LIMIT-22D'] = {'scope': 'Yalnız 2025/1 ve 2026/1 tebliğlerinin 22/d standart parasal limitleri.',
        'versions': [version('limit-rule-'+str(year), f'{year}-02-01', [f'limit-{year}-22d', f'limit-{year}-start'],
            'Kamu İhale Tebliği m.3/1(d), m.5 ve sonraki yıl tebliğinin güncellemesi.', f'{year+1}-02-01') for year in (2025, 2026)]}
    registry = {'schema_version': 1, 'checked_on': CHECKED_ON, 'documents': docs,
                'excerpts': excerpts, 'provisions': provisions, 'limits': limits,
                'related_provisions': {'4734-22d': p22d, '4734-22f': p22f},
                'legal_validation': False, 'scope_validation': 'record-specific review required'}
    (DEST/'registry.json').write_text(json.dumps(registry, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps({'documents': len(docs), 'excerpts': len(excerpts), 'limits': len(limits),
                      'registry_sha256': hashlib.sha256((DEST/'registry.json').read_bytes()).hexdigest(),
                      'next_step': 'Review source/interval changes before updating the trusted registry digest in corpus.py.'}, ensure_ascii=False))


if __name__ == '__main__':
    build()
