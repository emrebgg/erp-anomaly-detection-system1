from copy import deepcopy
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from procurement_legal.corpus import Corpus, CorpusError

REGISTRY_SHA256='5a473b7616ecb710f61aa08453948b448558c13b73932c85e9af100203562d94'
REGISTRY=Path(__file__).with_name('source_registry.json')


def definition():
    raw=REGISTRY.read_bytes()
    if sha256(raw).hexdigest()!=REGISTRY_SHA256: raise CorpusError('tender_registry_changed')
    return json.loads(raw)


def verify(corpus=None):
    source=definition(); corpus=corpus or Corpus()
    for key,doc in source['documents'].items():
        actual=corpus.documents[key]
        if not actual['verified'] or actual['sha256']!=doc['sha256']: raise CorpusError('tender_document_changed')
    for excerpt in source['excerpts']:
        text=corpus.documents['kik-4734']['paragraphs'][excerpt['paragraph_index']]
        if text!=excerpt['text'] or sha256(text.encode()).hexdigest()!=excerpt['text_sha256']: raise CorpusError('tender_excerpt_changed')
    return deepcopy(source)


def at_dates(source,dates):
    return bool(dates) and all(date.fromisoformat(source['effective_from'])<=d<=date.fromisoformat(source['verified_through']) for d in dates)
