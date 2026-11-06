"""Offline, byte-pinned official evidence and date-specific provision resolution.

Verification means the stated official text and effectivity evidence matched the
packaged snapshot. It never means an institution or conduct is legally compliant.
No runtime downloads, current-date assumptions, or latest-version fallbacks.
"""
from copy import deepcopy
from datetime import date
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
import gzip
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
import unicodedata

CORPUS_DIR = Path(__file__).parent/'corpus_v7'
MAX_BYTES = 12_000_000
TRUSTED_REGISTRY_SHA256 = 'a5877c318713fdb1ebff7fd938ea55ff5c0f8bfea551489d37283ebf292f3ea9'


class CorpusError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def glyphs(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text))


class Text(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []
    def handle_data(self, value):
        self.parts.append(value)


def plain(value):
    parser = Text(); parser.feed(value)
    return ' '.join(' '.join(parser.parts).split())


def docx_paragraphs(data):
    with zipfile.ZipFile(BytesIO(data)) as z:
        if z.getinfo('word/document.xml').file_size > MAX_BYTES:
            raise CorpusError('document_xml_too_large')
        root = ET.fromstring(z.read('word/document.xml'))
    return [''.join(p.itertext()) for p in root.findall('.//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')]


class Corpus:
    def __init__(self, root=None):
        self.root = Path(root or CORPUS_DIR).resolve()
        try:
            manifest = self.root/'registry.json'
            if manifest.stat().st_size > 1_000_000:
                raise CorpusError('registry_too_large')
            raw = manifest.read_bytes()
            self.registry_sha256 = sha(raw)
            if self.registry_sha256 != TRUSTED_REGISTRY_SHA256:
                raise CorpusError('registry_hash_mismatch')
            self.data = json.loads(raw)
            if self.data['schema_version'] != 1:
                raise CorpusError('unsupported_registry_version')
            self.checked_on = date.fromisoformat(self.data['checked_on'])
            self.documents, self.excerpts = {}, {}
            for id, doc in self.data['documents'].items():
                self.documents[id] = self._document(doc)
            for id, item in self.data['excerpts'].items():
                self.excerpts[id] = self._excerpt(item)
        except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise CorpusError('registry_unavailable_or_invalid') from exc

    def _document(self, doc):
        result = {'id': doc['id'], 'url': doc['url'], 'sha256': doc['sha256'], 'verified': False, 'error': None}
        try:
            path = (self.root/doc['file']).resolve()
            if path.parent != self.root or path.stat().st_size > MAX_BYTES:
                raise CorpusError('invalid_document_path_or_size')
            if doc.get('compression') == 'gzip':
                with gzip.open(path, 'rb') as f:
                    raw = f.read(MAX_BYTES+1)
            else:
                raw = path.read_bytes()
            if len(raw) > MAX_BYTES or len(raw) != doc['bytes'] or sha(raw) != doc['sha256']:
                raise CorpusError('document_hash_mismatch')
            kind = doc['kind']
            if kind == 'zip_docx':
                with zipfile.ZipFile(BytesIO(raw)) as z:
                    if z.getinfo(doc['member']).file_size > MAX_BYTES:
                        raise CorpusError('member_too_large')
                    member = z.read(doc['member'])
                if sha(member) != doc['member_sha256']:
                    raise CorpusError('archive_member_hash_mismatch')
                result['paragraphs'] = docx_paragraphs(member)
            elif kind == 'zip_legacy_word':
                with zipfile.ZipFile(BytesIO(raw)) as z:
                    if z.getinfo(doc['member']).file_size > MAX_BYTES:
                        raise CorpusError('member_too_large')
                    member = z.read(doc['member'])
                if sha(member) != doc['member_sha256'] or not member.startswith(b'\xd0\xcf\x11\xe0'):
                    raise CorpusError('legacy_document_hash_mismatch')
                # Selected unamended paragraphs were also checked in a Word-rendered copy.
                result['text'] = ' '.join(member.decode('utf-16le', errors='ignore').split())
            elif kind == 'docx':
                result['paragraphs'] = docx_paragraphs(raw)
            elif kind == 'gib_json':
                obj = json.loads(raw)['resultContainer']
                if obj['id'] != 7130 or obj['kanunNo'] != '213' or obj['status'] != 2 or obj['deleted'] is not False:
                    raise CorpusError('wrong_gib_article')
                result['text'] = plain(obj['description'])
            elif kind == 'html':
                result['text'] = plain(raw.decode(doc['encoding']))
            elif kind == 'pdf':
                if not raw.startswith(b'%PDF-'):
                    raise CorpusError('wrong_pdf_signature')
                if doc.get('extract_pages'):
                    from pypdf import PdfReader
                    pdf = PdfReader(BytesIO(raw))
                    result['pages'] = {str(p): ' '.join(pdf.pages[p-1].extract_text().split()) for p in doc['extract_pages']}
            result['verified'] = True
        except (OSError, ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile, ET.ParseError) as exc:
            result['error'] = str(exc) if isinstance(exc, CorpusError) else type(exc).__name__
        return result

    def _excerpt(self, item):
        doc = self.documents.get(item['document_id'], {})
        ok = doc.get('verified', False) and sha(item['text'].encode()) == item['text_sha256']
        try:
            selector = item['locator']
            if selector['kind'] == 'paragraph':
                ok = ok and doc['paragraphs'][selector['index']] == item['text']
            elif selector['kind'] == 'gib_description':
                ok = ok and doc['text'] == item['text']
            elif selector['kind'] in ('gib_fragment', 'legacy_word_fragment'):
                ok = ok and item['text'] in doc['text']
            elif selector['kind'] == 'pdf_page_fragment':
                ok = ok and item['text'] in doc['pages'][str(selector['page'])]
            elif selector['kind'] == 'pdf_page_glyph_fragment':
                ok = ok and glyphs(item['text']) in glyphs(doc['pages'][str(selector['page'])])
            elif selector['kind'] == 'html_text_fragment':
                ok = ok and item['text'] in doc['text']
            else:
                ok = False
        except (KeyError, IndexError, TypeError):
            ok = False
        return {**deepcopy(item), 'verified': bool(ok), 'document_sha256': doc.get('sha256')}

    def proof_valid(self, ids):
        return bool(ids) and all(self.excerpts.get(id, {}).get('verified') is True for id in ids)

    def proof_for_document(self, ids, document_id):
        return (self.proof_valid(ids) and self.documents.get(document_id, {}).get('verified') is True
                and all(self.excerpts[e]['document_id'] == document_id for e in ids))

    def resolve(self, source_id, on):
        on = date.fromisoformat(str(on))
        provision = self.data['provisions'].get(source_id, {})
        base = {'date': str(on), 'source_id': source_id, 'version_id': None, 'status': 'not_verified',
                'document_sha256': [], 'excerpt_ids': [], 'effective_from': None, 'effective_to': None}
        if on > min(self.checked_on, date.fromisoformat(provision.get('verified_through', str(self.checked_on)))):
            return {**base, 'status': 'beyond_verification_date'}
        if provision.get('repealed_from') and on >= date.fromisoformat(provision['repealed_from']):
            return {**base, 'status': 'repealed' if self.proof_valid(provision.get('snapshot_excerpt_ids', [])) else 'integrity_failed'}
        versions = [v for v in provision.get('versions', []) if date.fromisoformat(v['effective_from']) <= on
                    and (v['effective_to'] is None or on < date.fromisoformat(v['effective_to']))]
        if len(versions) > 1:
            return {**base, 'status': 'ambiguous_versions'}
        if not versions:
            return {**base, 'status': 'no_version_at_date' if provision.get('versions') else 'not_verified'}
        v = versions[0]
        result = {**base, **{k: v[k] for k in ('version_id', 'effective_from', 'effective_to', 'excerpt_ids')},
                  'verified_through': v['verified_through'], 'temporal_basis': v['temporal_basis'],
                  'document_sha256': sorted({self.excerpts[e]['document_sha256'] for e in v['excerpt_ids'] if e in self.excerpts}),
                  'document_urls': sorted({self.documents[self.excerpts[e]['document_id']]['url'] for e in v['excerpt_ids'] if e in self.excerpts})}
        multi = {'TR-213-230': {'gib-230', 'tbmm-2365'}, 'TR-GOODS-ACCEPTANCE': {'kik-goods'},
                 'TR-GOODS-COMMITTEE-6': {'kik-goods', 'committee-2005', 'committee-index'},
                 'TR-GOODS-COMMITTEE-7B': {'kik-goods', 'committee-original'},
                 'TR-4734-22F': {'kik-4734', 'tbmm-5812'},
                 'TR-5018-33': {'uyap-5018-2026', 'tbmm-5018-original', 'ab-5436'},
                 'TR-5018-71': {'uyap-5018-2026', 'tbmm-5018-original', 'tbmm-5628-html', 'tbmm-5628-pdf'}}
        expected_document = {'TR-4734-5': 'kik-4734', 'TR-DT-14': 'kik-dt', 'TR-DT-4': 'kik-dt',
                             'TR-LIMIT-22D': 'kik-limit-'+v['effective_from'][:4]}.get(source_id)
        multi_ok = (source_id in multi and self.proof_valid(v['excerpt_ids'])
                    and {self.excerpts[e]['document_id'] for e in v['excerpt_ids']} == multi[source_id])
        if source_id == 'TR-4734-22F' and set(v['excerpt_ids']) != {
                '4734-22f', '5812-publication', '5812-8f', '5812-35'}:
            multi_ok = False
        if source_id == 'TR-5018-33':
            required = {'5018-33p1-current', '5018-original-first-sentence', '5436-10a9', '5436-18-f', '5018-current-7592'}
            if set(v['excerpt_ids']) != required or v['effective_from'] != '2006-01-01':
                multi_ok = False
            elif multi_ok:
                current = self.excerpts['5018-33p1-current']['text']
                current = re.sub(r'^Madde\s*33\s*-\s*', '', current)
                current = re.sub(r'\(Değişik son cümle:[^)]*\)', '', current)
                rebuilt = self.excerpts['5018-original-first-sentence']['text'] + self.excerpts['5436-10a9']['text']
                multi_ok = glyphs(current) == glyphs(rebuilt)
        if source_id == 'TR-5018-71':
            required = {'5018-71p1', '5018-71p2a', '5018-71p2b', '5018-71-original-a', '5018-71-original-b',
                        '5628-4-first', '5628-6', '5628-publication', '5018-71-last-paragraph-703-note', '5018-current-7592'}
            if set(v['excerpt_ids']) != required or v['effective_from'] != '2007-05-04':
                multi_ok = False
            elif multi_ok:
                normalized = lambda id: glyphs(self.excerpts[id]['text'].replace('\u00ad', ''))
                multi_ok = (normalized('5018-71p1') == normalized('5628-4-first')
                            and normalized('5018-71p2a') == normalized('5018-71-original-a')
                            and normalized('5018-71p2b') == normalized('5018-71-original-b')
                            and normalized('5628-6') == glyphs('MADDE 6- Bu Kanun yayımı tarihinde yürürlüğe girer.')
                            and '4.5.2007' in self.excerpts['5628-publication']['text'])
        if source_id == 'TR-GOODS-COMMITTEE-6':
            required = {'goods-2', 'goods-6p1', 'goods-6p2', 'goods-2005-2p1', 'goods-2005-2p2',
                        'goods-2005-transition', 'goods-2005-14', 'goods-2005-publication', 'goods-2005-index-date'}
            multi_ok = (multi_ok and set(v['excerpt_ids']) == required and v['effective_from'] == '2005-07-22'
                        and self.excerpts['goods-6p1']['text'] == self.excerpts['goods-2005-2p1']['text']
                        and self.excerpts['goods-6p2']['text'] == self.excerpts['goods-2005-2p2']['text']
                        and 'otuzuncu gün' in self.excerpts['goods-2005-14']['text']
                        and '22.06.2005' in self.excerpts['goods-2005-publication']['text']
                        and self.excerpts['goods-2005-index-date']['text'] == '(Yürürlük:22.07.2005)')
        if source_id == 'TR-GOODS-COMMITTEE-7B':
            required = {'goods-2', 'goods-7b', 'goods-original-7b', 'goods-original-30', 'goods-30'}
            multi_ok = (multi_ok and set(v['excerpt_ids']) == required and v['effective_from'] == '2003-01-01'
                        and self.excerpts['goods-7b']['text'] == self.excerpts['goods-original-7b']['text']
                        and self.excerpts['goods-original-30']['text'] == self.excerpts['goods-30']['text'])
        if not multi_ok and (not expected_document or not self.proof_for_document(v['excerpt_ids'], expected_document)):
            return {**result, 'status': 'integrity_failed'}
        if on > min(date.fromisoformat(v['verified_through']), self.checked_on):
            return {**result, 'status': 'beyond_verification_date'}
        return {**result, 'status': 'verified'}

    def limit(self, on, location):
        on = date.fromisoformat(str(on))
        rows = [r for r in self.data['limits'] if r['location'] == location
                and date.fromisoformat(r['effective_from']) <= on < date.fromisoformat(r['effective_to'])]
        if len(rows) != 1:
            return {'status': 'ambiguous_versions' if rows else 'no_version_at_date', 'date': str(on), 'amount': None}
        row = deepcopy(rows[0])
        status = 'verified'
        expected_document = 'kik-limit-'+row['effective_from'][:4]
        proof_ok = row['document_id'] == expected_document and self.proof_for_document(row['excerpt_ids'], expected_document)
        # The decree writes old/new metropolitan and old/new other amounts in that order.
        amounts = re.findall(r'([\d.]+),-TL', self.excerpts.get(row['excerpt_ids'][0], {}).get('text', '')) if row['excerpt_ids'] else []
        expected_amount = amounts[1 if location == 'metropolitan' else 3].replace('.', '')+'.00' if len(amounts) == 4 else None
        if not proof_ok or row['amount'] != expected_amount or row['currency'] != 'TRY' or row['branch'] != 'monetary':
            status = 'integrity_failed'
        elif on > min(date.fromisoformat(row['verified_through']), self.checked_on):
            status = 'beyond_verification_date'
        row.update(status=status, date=str(on), document_sha256=self.documents.get(row['document_id'], {}).get('sha256'))
        if status != 'verified':
            row['amount'] = None
        return row

    def summary(self):
        return {'checked_on': str(self.checked_on), 'registry_sha256': self.registry_sha256,
                'documents': [{k: v[k] for k in ('id', 'url', 'sha256', 'verified', 'error')} for v in self.documents.values()],
                'verified_documents': sum(v['verified'] for v in self.documents.values()),
                'total_documents': len(self.documents), 'verified_excerpts': sum(v['verified'] for v in self.excerpts.values()),
                'legal_validation': False}
