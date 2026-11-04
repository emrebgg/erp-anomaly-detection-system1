"""Create a new corpus edition from captured official bytes; never overwrite v4."""
from copy import deepcopy
import base64
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import unicodedata

from pypdf import PdfReader
from procurement_legal.corpus import plain
from research_tools.audit_5018_sources import verify as verify_historical_edge

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'output/goal-continuation'
OLD = ROOT / 'procurement_legal/corpus'
NEW = ROOT / 'procurement_legal/corpus_v5'


def glyphs(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text))


def prepare():
    if NEW.exists():
        raise ValueError('new_corpus_must_not_exist')
    verify_historical_edge()
    old_audit_dir = ROOT / 'docs/research/5018_source_audit_2026-11-02'
    audit = json.loads((old_audit_dir / 'audit.json').read_text(encoding='utf-8'))
    response_raw = (EVIDENCE / '5018-uyap-response.json').read_bytes()
    response = json.loads(response_raw)
    if response['metadata']['FMTY'] != 'SUCCESS' or response['data']['mimeType'] != 'text/html' or response['data']['version'] != 9:
        raise ValueError('unexpected_official_response')
    current_raw = base64.b64decode(response['data']['content'], validate=True)
    # The transported document is UTF-8, despite its obsolete Word meta charset.
    current = plain(current_raw.decode('utf-8', errors='strict'))
    found = re.search(r'(Madde 33-\s*Bütçelerden.*?tamamlanır\.)', current)
    if not found or '\ufffd' in found[1]:
        raise ValueError('current_first_paragraph_missing')
    paragraph = found[1]
    cleaned = re.sub(r'^Madde\s*33\s*-\s*', '', paragraph)
    cleaned = re.sub(r'\(Değişik son cümle:[^)]*\)', '', cleaned)
    reconstructed = glyphs(audit['original_first_sentence']) + audit['replacement_last_sentence_glyphs']
    if glyphs(cleaned) != reconstructed:
        raise ValueError('current_text_not_reconstructed')
    marker = re.search(r'7592\s+\(II\)\s+sayılı\s+Cetvel\s+9/8/2026', current)
    if not marker:
        raise ValueError('2026_change_table_missing')
    original_doc = audit['documents']['original']
    original = (old_audit_dir / original_doc['file']).read_bytes()
    if sha256(original).hexdigest() != original_doc['sha256']:
        raise ValueError('original_source_changed')
    original_encoding = 'utf-8'
    try:
        original_text = plain(original.decode(original_encoding))
    except UnicodeDecodeError:
        original_encoding = 'cp1254'
        original_text = plain(original.decode(original_encoding))
    if audit['original_first_sentence'] not in original_text:
        raise ValueError('original_first_sentence_not_present')
    amendment_doc = audit['documents']['amendment']
    amendment = (old_audit_dir / amendment_doc['file']).read_bytes()
    if sha256(amendment).hexdigest() != amendment_doc['sha256']:
        raise ValueError('amendment_source_changed')
    pdf = PdfReader(BytesIO(amendment))
    amendment_text = ' '.join(pdf.pages[3].extract_text().split())
    commencement_text = ' '.join(pdf.pages[15].extract_text().split())
    if audit['replacement_last_sentence_glyphs'] not in glyphs(amendment_text):
        raise ValueError('replacement_not_in_official_page')

    data = deepcopy(json.loads((OLD / 'registry.json').read_text(encoding='utf-8')))
    # A refreshed budget paragraph does not refresh the other legal sources.
    for provision in data['provisions'].values():
        provision['verified_through'] = data['checked_on']
    data['checked_on'] = '2026-11-03'
    shutil.copytree(OLD, NEW)

    def document(identity, filename, raw, url, kind, **extra):
        (NEW / filename).write_bytes(gzip.compress(raw, mtime=0))
        data['documents'][identity] = {'id': identity, 'file': filename, 'compression': 'gzip',
                                     'sha256': sha256(raw).hexdigest(), 'bytes': len(raw),
                                     'url': url, 'kind': kind, **extra}

    document('uyap-5018-2026', '5018-uyap-20261103.html.gz', current_raw,
             'https://mevzuat.adalet.gov.tr/mevzuat/102938', 'html', encoding='utf-8',
             transport={'url': 'https://bedesten.adalet.gov.tr/mevzuat/getDocumentContent', 'method': 'POST',
                        'body': {'data': {'documentType': 'MEVZUAT', 'id': '102938'}, 'applicationName': 'UyapMevzuat'},
                        'response_sha256': sha256(response_raw).hexdigest(), 'version': 9})
    document('tbmm-5018-original', '5018-original-tbmm.html.gz', original, original_doc['url'], 'html', encoding=original_encoding)
    document('ab-5436', '5436-ab.pdf.gz', amendment, amendment_doc['url'], 'pdf', extract_pages=[4, 16])

    def excerpt(identity, doc, text, locator):
        data['excerpts'][identity] = {'id': identity, 'document_id': doc, 'text': text,
                                      'text_sha256': sha256(text.encode('utf-8')).hexdigest(), 'locator': locator}

    excerpt('5018-33p1-current', 'uyap-5018-2026', paragraph, {'kind': 'html_text_fragment'})
    excerpt('5018-original-first-sentence', 'tbmm-5018-original', audit['original_first_sentence'], {'kind': 'html_text_fragment'})
    excerpt('5436-10a9', 'ab-5436', audit['replacement_last_sentence_glyphs'], {'kind': 'pdf_page_glyph_fragment', 'page': 4})
    excerpt('5436-18-f', 'ab-5436', commencement_text, {'kind': 'pdf_page_fragment', 'page': 16})
    excerpt('5018-current-7592', 'uyap-5018-2026', marker[0], {'kind': 'html_text_fragment'})
    data['provisions']['TR-5018-33'] = {
        'verified_through': '2026-11-03',
        'scope': 'Yalnız m.33 birinci fıkra. TBMM ilk cümle + 5436 m.10/a-9 ve 18/f + UYAP resmî 2026 konsolide metni eşleşti. Diğer fıkraların 2018 değişiklikleri bu fıkraya taşınmaz. Kurum kapsamı ve somut işlem ayrıca doğrulanır.',
        'versions': [{'version_id': '5018-33p1-20060101-uyap20261103', 'effective_from': '2006-01-01',
                      'effective_to': None, 'verified_through': '2026-11-03',
                      'excerpt_ids': ['5018-33p1-current', '5018-original-first-sentence', '5436-10a9', '5436-18-f', '5018-current-7592'],
                      'temporal_basis': '5436 m.18/f seçili 10/a-9 için 01.01.2006 başlangıcı; yeniden kurulan ilk fıkra, 7592 değişiklik listesini de içeren canlı UYAP resmî konsolide metniyle eşleşir. Kaynak gözlemi 03.11.2026; tüm kanun veya somut aykırılık doğrulaması değildir.',
                      'verification': 'official_current_text_and_selected_amendment_commencement'}],
        'snapshot_excerpt_ids': ['5018-33p1-snapshot']}
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    (NEW / 'registry.json').write_bytes(raw)
    report = {'checked_on': '2026-11-03', 'new_registry_sha256': sha256(raw).hexdigest(),
              'previous_registry_sha256': sha256((OLD / 'registry.json').read_bytes()).hexdigest(),
              'selected_33p1_chain_verified': True, 'entire_law_amendment_chain_verified': False,
              'legal_validation': False, 'reconstructed_text_matches_current': True,
              'transport_encoding': 'UTF-8 strict; obsolete meta Windows-1254 disregarded',
              'document_count': len(data['documents']), 'excerpt_count': len(data['excerpts']),
              'response_sha256': sha256(response_raw).hexdigest(), 'html_sha256': sha256(current_raw).hexdigest()}
    (EVIDENCE / 'budget-corpus-preparation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    print(json.dumps(prepare(), ensure_ascii=True))
