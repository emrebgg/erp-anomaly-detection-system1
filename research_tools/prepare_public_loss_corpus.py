"""Prepare a separate selected m.71 edition; preserve previous source editions."""
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import unicodedata
from pypdf import PdfReader
from procurement_legal.corpus import plain

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT/'procurement_legal/corpus_v5'
NEW = ROOT/'procurement_legal/corpus_v6'
RESEARCH = ROOT/'output/goal-continuation/article71-research'


def glyphs(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text).replace('\u00ad', ''))


def original_fragment(source, wanted):
    flat, positions = [], []
    for index, char in enumerate(source):
        for glyph in glyphs(char):
            flat.append(glyph); positions.append(index)
    flat = ''.join(flat); wanted = glyphs(wanted)
    start = flat.index(wanted)
    fragment = source[positions[start]:positions[start+len(wanted)-1]+1]
    assert glyphs(fragment) == wanted
    return fragment


def article(text, number):
    start = re.search(r'MADDE\s*'+str(number)+r'[.\-–]*', text, re.IGNORECASE)
    end = re.search(r'MADDE\s*'+str(number+1)+r'[.\-–]*', text[start.end():], re.IGNORECASE)
    return text[start.start():start.end()+end.start()]


def prepare():
    if NEW.exists(): raise ValueError('new_edition_must_not_exist')
    old = (OLD/'registry.json').read_bytes()
    if sha256(old).hexdigest() != 'd7b45d290616d219bd10a042320d58ff4231bfa2b0d76ac78738ab650fbf941c':
        raise ValueError('v5_registry_changed')
    data = deepcopy(json.loads(old))
    current = plain(gzip.decompress((OLD/'5018-uyap-20261103.html.gz').read_bytes()).decode('utf-8'))
    original = plain(gzip.decompress((OLD/'5018-original-tbmm.html.gz').read_bytes()).decode('cp1254'))
    amendment_raw = (RESEARCH/'tbmm-5628.html').read_bytes()
    pdf_raw = (RESEARCH/'tbmm-5628.pdf').read_bytes()
    if sha256(amendment_raw).hexdigest() != '9be7fcfd98e80211017403154e5f04362acb3ace850fa94f4450643fadc9f3cc':
        raise ValueError('5628_html_changed')
    if sha256(pdf_raw).hexdigest() != 'ec93b066d3c848269e703bca3c943b2789ec7f43f556270da90690db8922b288':
        raise ValueError('5628_pdf_changed')
    amendment = plain(amendment_raw.decode('cp1254'))
    now, before = article(current, 71), article(original, 71)
    first = re.search(r'Kamu zararı;.*?olunmasıdır\.', now).group()
    a = re.search(r'a\).*?(?=b\))', now).group().strip()
    b = re.search(r'b\).*?(?=c\))', now).group().strip()
    first_amended = original_fragment(amendment, first)
    old_a, old_b = original_fragment(before, a), original_fragment(before, b)
    commencement = original_fragment(amendment, 'MADDE 6- Bu Kanun yayımı tarihinde yürürlüğe girer.')
    publication = re.search(r'\(Resmi Gazete ile yayımı:.*?26512\)', ' '.join(PdfReader(RESEARCH/'tbmm-5628.pdf').pages[0].extract_text().split())).group()
    assert '4.5.2007' in publication
    note = re.search(r'\[110\] 2/7/2018.*?(?=\[111\])', current).group().strip()
    assert '703' in note and '213' in note and 'bu fıkrada' in note
    shutil.copytree(OLD, NEW)
    def document(id, filename, raw, url, kind, **extra):
        (NEW/filename).write_bytes(gzip.compress(raw, mtime=0))
        data['documents'][id] = {'id': id, 'file': filename, 'compression': 'gzip', 'sha256': sha256(raw).hexdigest(),
                                 'bytes': len(raw), 'url': url, 'kind': kind, **extra}
    document('tbmm-5628-html', '5628-tbmm.html.gz', amendment_raw,
             'https://cdn.tbmm.gov.tr/KKBSPublicFile/D22/Y5/T1/KanunMetni/c3fa10a1-ecf9-4a9b-89b2-d8f88c27e4cf.html', 'html', encoding='cp1254')
    document('tbmm-5628-pdf', '5628-tbmm.pdf.gz', pdf_raw,
             'https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc091/kanuntbmmc091/kanuntbmmc09105628.pdf', 'pdf', extract_pages=[1, 3])
    def excerpt(id, doc, text, locator=None):
        data['excerpts'][id] = {'id': id, 'document_id': doc, 'text': text,
                               'text_sha256': sha256(text.encode()).hexdigest(),
                               'locator': locator or {'kind': 'html_text_fragment'}}
    excerpt('5018-71p1', 'uyap-5018-2026', first)
    excerpt('5018-71p2a', 'uyap-5018-2026', a)
    excerpt('5018-71p2b', 'uyap-5018-2026', b)
    excerpt('5018-71-original-a', 'tbmm-5018-original', old_a)
    excerpt('5018-71-original-b', 'tbmm-5018-original', old_b)
    excerpt('5628-4-first', 'tbmm-5628-html', first_amended)
    excerpt('5628-6', 'tbmm-5628-html', commencement)
    excerpt('5628-publication', 'tbmm-5628-pdf', publication, {'kind': 'pdf_page_fragment', 'page': 1})
    excerpt('5018-71-last-paragraph-703-note', 'uyap-5018-2026', note)
    ids = ['5018-71p1', '5018-71p2a', '5018-71p2b', '5018-71-original-a', '5018-71-original-b',
           '5628-4-first', '5628-6', '5628-publication', '5018-71-last-paragraph-703-note', '5018-current-7592']
    data['provisions']['TR-5018-71'] = {'verified_through': '2026-11-03', 'snapshot_excerpt_ids': [],
        'scope': 'Yalnız m.71/1 ve m.71/2 (a),(b). Tahsil, ceza, diğer bentler ve somut kamu zararı kararı kapsam dışı.',
        'versions': [{'version_id': '5018-71p1p2ab-20070504-uyap20261103', 'effective_from': '2007-05-04',
            'effective_to': None, 'verified_through': '2026-11-03', 'excerpt_ids': ids,
            'temporal_basis': '5628 m.4 ilk fıkra değişikliği; m.6 yayımda yürürlük, TBMM PDF 04.05.2007/26512. İkinci fıkra (a),(b) özgün 5018 ve güncel UYAP ile eşleşir. 703/213 son fıkra notu bu seçili hükümlere uygulanmaz. Diğer hükümler ve gerçek olayın hukuki sonucu doğrulanmış değildir.',
            'verification': 'official_selected_amendment_original_branches_and_commencement'}]}
    raw = (json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode()
    (NEW/'registry.json').write_bytes(raw)
    report = {'new_registry_sha256': sha256(raw).hexdigest(), 'documents': len(data['documents']),
              'excerpts': len(data['excerpts']), 'effective_from': '2007-05-04', 'old_edition_preserved': True,
              'selected_text_matches': True, 'entire_article_or_law_verified': False, 'legal_validation': False}
    (RESEARCH/'corpus-v6-preparation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__': print(json.dumps(prepare()))
