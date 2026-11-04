"""Pinned official DOCX, selected paragraphs and amendment evidence."""
from copy import deepcopy
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from procurement_legal.corpus import CorpusError

ROOT = Path(__file__).parent
REGISTRY_SHA256 = 'b09b620112ee8aec9aae22f667453938ac082c0e6b6e33c0955dbd475f19eefc'


def definition():
    try:
        raw = (ROOT / 'source_registry.json').read_bytes()
        if sha256(raw).hexdigest() != REGISTRY_SHA256:
            raise ValueError('registry_changed')
        return json.loads(raw)
    except (OSError, ValueError) as exc:
        raise CorpusError('contract_registry_changed') from exc


def verify():
    source = definition()
    try:
        for doc in source['documents'].values():
            if sha256((ROOT / 'corpus' / doc['file']).read_bytes()).hexdigest() != doc['sha256']:
                raise ValueError('document_changed')
        with ZipFile(ROOT / 'corpus/4735.docx') as z:
            root = ET.fromstring(z.read('word/document.xml'))
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        paragraphs = [''.join(t.text or '' for t in p.findall('.//w:t', ns))
                      for p in root.findall('.//w:body/w:p', ns)]
        for e in source['excerpts']:
            actual = paragraphs[e['paragraph_index']]
            if actual != e['text'] or sha256(actual.encode()).hexdigest() != e['text_sha256']:
                raise ValueError('excerpt_changed')
    except (OSError, ValueError, KeyError, ET.ParseError) as exc:
        raise CorpusError('contract_document_changed') from exc
    return deepcopy(source)


def at_dates(source, dates):
    return bool(dates) and all(date.fromisoformat(source['effective_from']) <= d <= date.fromisoformat(source['verified_through']) for d in dates)
