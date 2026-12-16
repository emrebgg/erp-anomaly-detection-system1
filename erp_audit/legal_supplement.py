"""The pinned legal corpus plus one hash-pinned supplement, for erp_audit only.

``corpus_v7`` has no 22/d limit before 2025-02-01, so the engine abstains on
January-2025 orders. The supplement adds the 2024 standard monetary limits from
KİK's official comparison table (cross-checked against Kamu İhale Tebliği
2024/1, Resmî Gazete 24.01.2024/32439). ``corpus_v7`` and its trusted registry
hash are not touched; sealed studies keep using plain ``Corpus``.

A supplemented corpus reports its own ``registry_sha256`` (base + supplement),
so no result computed with it can pass for a plain-v7 result.
"""
import json
import re
from copy import deepcopy
from datetime import date
from io import BytesIO
from pathlib import Path

from procurement_legal.corpus import Corpus, CorpusError, glyphs, sha

SUPPLEMENT_DIR = Path(__file__).parent / 'corpus_supplement'
SUPPLEMENT_SHA256 = 'dbdb46c03e2c74f2429d647ff3c2975956183103b1910fc40503b3ff38ffe3ad'
MAX_BYTES = 2_000_000
AMOUNT = re.compile(r'\d{1,3}(?:\.\d{3})+')


class SupplementedCorpus(Corpus):
    def __init__(self, root=None, supplement_dir=None):
        super().__init__(root)
        folder = Path(supplement_dir or SUPPLEMENT_DIR).resolve()
        try:
            raw = (folder / 'supplement.json').read_bytes()
            if len(raw) > MAX_BYTES or sha(raw) != SUPPLEMENT_SHA256:
                raise CorpusError('supplement_hash_mismatch')
            spec = json.loads(raw)
            if spec['schema_version'] != 1:
                raise CorpusError('unsupported_supplement_version')
            for doc in spec['documents'].values():
                if doc['id'] in self.documents:
                    raise CorpusError('supplement_overrides_base_document')
                self.documents[doc['id']] = self._supplement_document(folder, doc)
            for item in spec['excerpts'].values():
                if item['id'] in self.excerpts:
                    raise CorpusError('supplement_overrides_base_excerpt')
                self.excerpts[item['id']] = self._supplement_excerpt(item)
            self.data = deepcopy(self.data)
            provision = self.data['provisions']['TR-LIMIT-22D']
            version = spec['version']
            start, end = date.fromisoformat(version['effective_from']), date.fromisoformat(version['effective_to'])
            if any(start < date.fromisoformat(v['effective_to']) and date.fromisoformat(v['effective_from']) < end
                   for v in provision['versions']):
                raise CorpusError('supplement_version_overlaps_base')
            provision['versions'].append(version)
            provision['scope'] = provision['scope'] + ' ERP denetimi eki: 2024/1 tebliğinin 22/d limitleri.'
            self.supplement_limits = spec['limits']
        except (OSError, KeyError, TypeError, ValueError) as exc:
            raise exc if isinstance(exc, CorpusError) else CorpusError('supplement_unavailable_or_invalid') from exc
        self.base_registry_sha256 = self.registry_sha256
        self.supplement_sha256 = SUPPLEMENT_SHA256
        self.registry_sha256 = sha(f'{self.base_registry_sha256}+{SUPPLEMENT_SHA256}'.encode())

    @staticmethod
    def _supplement_document(folder, doc):
        path = (folder / doc['file']).resolve()
        if path.parent != folder or doc['kind'] != 'pdf':
            raise CorpusError('invalid_supplement_document')
        raw = path.read_bytes()
        if len(raw) > MAX_BYTES or len(raw) != doc['bytes'] or sha(raw) != doc['sha256'] or not raw.startswith(b'%PDF-'):
            raise CorpusError('supplement_document_hash_mismatch')
        from pypdf import PdfReader
        page = PdfReader(BytesIO(raw)).pages[doc['page'] - 1]
        return {'id': doc['id'], 'url': doc['url'], 'sha256': doc['sha256'], 'verified': True, 'error': None,
                'pages': {str(doc['page']): ' '.join(page.extract_text().split())}}

    def _supplement_excerpt(self, item):
        doc = self.documents[item['document_id']]
        locator = item['locator']
        ok = (sha(item['text'].encode()) == item['text_sha256'] and locator['kind'] == 'pdf_page_glyph_fragment'
              and glyphs(item['text']) in glyphs(doc['pages'].get(str(locator['page']), '')))
        return {**deepcopy(item), 'verified': bool(ok), 'document_sha256': doc['sha256']}

    def limit(self, on, location):
        found = super().limit(on, location)
        if found['status'] != 'no_version_at_date':
            return found
        day = date.fromisoformat(str(on))
        rows = [r for r in self.supplement_limits if r['location'] == location
                and date.fromisoformat(r['effective_from']) <= day < date.fromisoformat(r['effective_to'])]
        if len(rows) != 1:
            return found
        row = deepcopy(rows[0])
        expected = 'kik-limit-' + row['effective_from'][:4]
        # The table lists old/new metropolitan, then old/new other amounts.
        amounts = AMOUNT.findall(self.excerpts.get(row['excerpt_ids'][0], {}).get('text', ''))
        stated = amounts[1 if location == 'metropolitan' else 3].replace('.', '') + '.00' if len(amounts) == 4 else None
        # Continuity: the next year's verified tebliğ must name this amount as the one it replaces.
        nxt = re.findall(r'([\d.]+),-TL', self.excerpts.get('limit-2025-22d', {}).get('text', ''))
        replaced = nxt[0 if location == 'metropolitan' else 2].replace('.', '') + '.00' if len(nxt) == 4 else None
        status = 'verified'
        if (row['document_id'] != expected or not self.proof_for_document(row['excerpt_ids'], expected)
                or row['amount'] != stated or row['amount'] != replaced or row['currency'] != 'TRY' or row['branch'] != 'monetary'):
            status = 'integrity_failed'
        elif day > min(date.fromisoformat(row['verified_through']), self.checked_on):
            status = 'beyond_verification_date'
        row.update(status=status, date=str(day), document_sha256=self.documents[expected]['sha256'], supplement=True)
        if status != 'verified':
            row['amount'] = None
        return row

    def summary(self):
        return {**super().summary(), 'base_registry_sha256': self.base_registry_sha256,
                'supplement_sha256': self.supplement_sha256}
