"""Pinned 62(i) / 2021 Tebliğ provisions and dated standard monetary limits."""
from copy import deepcopy
from datetime import date
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json
import re

from pypdf import PdfReader
from procurement_legal.corpus import CorpusError, docx_paragraphs, glyphs, plain

ROOT = Path(__file__).parent
REGISTRY_SHA256 = '61fe82beff68ca866b4ee584b3bc81491715845d7e05c514b8f2b0b266c33079'


def definition():
    try:
        raw = (ROOT/'source_registry.json').read_bytes()
        if sha256(raw).hexdigest() != REGISTRY_SHA256: raise ValueError('registry')
        return json.loads(raw)
    except (OSError, ValueError) as exc:
        raise CorpusError('annual_budget_registry_changed') from exc


def verify():
    source = definition()
    try:
        paragraphs = {}
        for key, doc in source['documents'].items():
            raw = (ROOT/'corpus'/doc['file']).read_bytes()
            if sha256(raw).hexdigest() != doc['sha256']: raise ValueError('document')
            if doc['kind'] == 'docx': paragraphs[key] = docx_paragraphs(raw)
        for excerpt in source['excerpts']:
            actual = '\n'.join(paragraphs[excerpt['document_id']][i] for i in excerpt['paragraph_indices'])
            if actual != excerpt['text'] or sha256(actual.encode()).hexdigest() != excerpt['text_sha256']:
                raise ValueError('excerpt')
        publication = '\n'.join(p.extract_text() for p in PdfReader(ROOT/'corpus/31351.pdf').pages)
        for excerpt in source['excerpts']:
            if excerpt['document_id'] == 'teblig' and glyphs(excerpt['text']) not in glyphs(publication):
                raise ValueError('publication')
        amendment = plain((ROOT/'corpus/4964.html').read_bytes().decode('cp1254'))
        original = re.search(r'ı\) Bu Kanunun 21 ve 22 nci maddelerindeki.*?aşamaz\.', amendment)
        current = re.sub(r'^ı\)\s*\(Ek:[^)]*\)\s*', '', paragraphs['law'][1065])
        if not original or glyphs(current) != glyphs(re.sub(r'^ı\)\s*', '', original[0])):
            raise ValueError('law_chain')
        if 'diğer maddeleri yayımı tarihinde yürürlüğe girer' not in amendment or paragraphs['law'][1433].strip() != '15/8/2003':
            raise ValueError('effectivity')
        for period in source['limit_periods']:
            selected = {e['id']: e for e in source['excerpts'] if e['id'] in period['excerpt_ids']}
            year = period['effective_from'][:4]
            amounts = lambda text: [n.replace('.', '') for n in re.findall(r'(\d[\d.]*)\s*,-TL', text)]
            if amounts(selected[f'limits-{year}-21f']['text'])[-1] != period['negotiated_21f']:
                raise ValueError('21f_amount')
            pairs = amounts(selected[f'limits-{year}-22d']['text'])
            if pairs[1::2] != [period['direct_22d_metropolitan'], period['direct_22d_other']]:
                raise ValueError('22d_amount')
            if f'1/2/{year}' not in selected[f'limits-{year}-effectivity']['text']:
                raise ValueError('limit_effectivity')
    except (OSError, ValueError, KeyError, IndexError) as exc:
        raise CorpusError('annual_budget_source_changed') from exc
    return deepcopy(source)


def limit_at(source, day, location):
    if location not in ('metropolitan', 'other') or not date.fromisoformat(source['effective_from']) <= day <= date.fromisoformat(source['verified_through']):
        return None
    for period in source['limit_periods']:
        if date.fromisoformat(period['effective_from']) <= day and (period['effective_to'] is None or day <= date.fromisoformat(period['effective_to'])):
            return {**period, 'negotiated_21f': Decimal(period['negotiated_21f']),
                    'direct_22d': Decimal(period['direct_22d_'+location])}
    return None
