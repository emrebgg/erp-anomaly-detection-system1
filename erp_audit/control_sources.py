"""Hash-pinned internal-control sources for the control review signals (segregation of duties).

One official document: the Kamu İç Kontrol Standartları annex (Standard 9, Görevler ayrılığı), Tebliğ published
in Resmî Gazete 26.12.2007/26738. It is kept apart from ``corpus_v7`` and from the 22/d limit supplement, so no
pinned registry hash and no published result changes. Loading fails closed: a changed ``sources.json``, a changed
PDF or an excerpt that is not on its page raises ``CorpusError``.
"""
import json
from copy import deepcopy
from datetime import date
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from procurement_legal.corpus import CorpusError, glyphs, sha

FOLDER = Path(__file__).parent / 'control_sources'
SOURCES_SHA256 = 'e4e02b7fa2c2142f60a4b733158b94eebca569a372d46b38c650cba4a2063899'
MAX_BYTES = 2_000_000


@lru_cache(maxsize=1)
def load():
    """Verified provisions with their excerpts: ``{'sha256': ..., 'provisions': {id: {...}}}``."""
    try:
        raw = (FOLDER / 'sources.json').read_bytes()
        if len(raw) > MAX_BYTES or sha(raw) != SOURCES_SHA256:
            raise CorpusError('control_sources_hash_mismatch')
        spec = json.loads(raw)
        if spec['schema_version'] != 1:
            raise CorpusError('unsupported_control_sources_version')
        pages = {key: _page(doc) for key, doc in spec['documents'].items()}
        provisions = {}
        for pid, prov in spec['provisions'].items():
            excerpts = []
            for eid in prov['excerpt_ids']:
                item = spec['excerpts'][eid]
                doc = spec['documents'][item['document_id']]
                ok = (sha(item['text'].encode()) == item['text_sha256']
                      and item['locator'] == {'kind': 'pdf_page_glyph_fragment', 'page': doc['page']}
                      and glyphs(item['text']) in glyphs(pages[item['document_id']]))
                if not ok:
                    raise CorpusError('control_source_excerpt_not_verified')
                excerpts.append({'id': eid, 'text': item['text'], 'document_url': doc['url'],
                                 'document_sha256': doc['sha256'], 'page': doc['page']})
            provisions[pid] = {**{k: deepcopy(v) for k, v in prov.items() if k != 'excerpt_ids'}, 'excerpts': excerpts}
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise exc if isinstance(exc, CorpusError) else CorpusError('control_sources_unavailable_or_invalid') from exc
    return {'sha256': SOURCES_SHA256, 'provisions': provisions}


def _page(doc):
    path = (FOLDER / doc['file']).resolve()
    if path.parent != FOLDER.resolve() or doc['kind'] != 'pdf':
        raise CorpusError('invalid_control_source_document')
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES or len(raw) != doc['bytes'] or sha(raw) != doc['sha256'] or not raw.startswith(b'%PDF-'):
        raise CorpusError('control_source_document_hash_mismatch')
    from pypdf import PdfReader
    return ' '.join(PdfReader(BytesIO(raw)).pages[doc['page'] - 1].extract_text().split())


def reference(provision_id, on_date):
    """The provision as a legal reference for a record dated ``on_date`` (ISO), with its temporal status."""
    prov = load()['provisions'][provision_id]
    day = date.fromisoformat(on_date)
    start = date.fromisoformat(prov['effective_from'])
    end = date.fromisoformat(prov['effective_to']) if prov['effective_to'] else None
    in_force = start <= day and (end is None or day < end)
    return {'source_id': provision_id, 'title': prov['title'], 'instrument': prov['instrument'],
            'temporal_status': prov['temporal_status'] if in_force else 'not_in_force_on_date',
            'temporal_basis': prov['temporal_basis'], 'excerpts': prov['excerpts'] if in_force else [],
            'sources_sha256': SOURCES_SHA256}
