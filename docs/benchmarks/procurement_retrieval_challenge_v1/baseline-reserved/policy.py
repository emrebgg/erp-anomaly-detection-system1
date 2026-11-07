"""Lexical retrieval with independent date, institution and product-scope gates.

Scores rank words, not legal applicability or legal truth. No learned embedding
model or external request is used. Source statements remain curated scope gates.
"""
from collections import Counter
from datetime import date
from math import log
import re
import unicodedata
from typing import Literal

from pydantic import Field, field_validator, model_validator

from payables_system2.protocol import digest
from procurement_legal.corpus import Corpus
from procurement_legal.schemas import Context, Record
from procurement_legal.sources import applicability, catalog
from procurement_reasoning.core import PRIMARY_EXCERPTS
from . import VERSION


Operation = Literal['invoice', 'payment', 'goods_tender', 'direct_22d', 'direct_22f', 'procurement', 'unknown']
# Product routing only. This does not prove the legal classification of a record.
OPERATIONS = {
    'TR-213-230': {'invoice'},
    'TR-5018-33': {'payment'},
    'TR-5018-71': {'payment'},
    'TR-GOODS-ACCEPTANCE': {'goods_tender'},
    'TR-GOODS-COMMITTEE-6': {'goods_tender'},
    'TR-GOODS-COMMITTEE-7B': {'goods_tender'},
    'TR-4734-22F': {'direct_22f'},
    'TR-4734-5': {'procurement', 'goods_tender', 'direct_22d', 'direct_22f'},
    'TR-DT-14': {'direct_22d'},
    'TR-DT-4': {'direct_22d', 'direct_22f'},
    'TR-LIMIT-22D': {'direct_22d'},
}
STOP_WORDS = set('ve veya ile için bir bu şu o da de olan olarak göre ancak mi mı mu mü ne nasıl neden hangi ilgili verilen'.split())


class RetrievalRequest(Record):
    query: str = Field(min_length=3, max_length=2000)
    context: Context
    transaction_date: date
    operation: Operation = 'unknown'
    limit: int = Field(default=3, ge=1, le=5, strict=True)

    @field_validator('transaction_date', mode='before')
    @classmethod
    def explicit_calendar_date(cls, value):
        if type(value) is not date and (type(value) is not str or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value)):
            raise ValueError('İşlem tarihi YYYY-MM-DD biçiminde olmalı.')
        return value

    @model_validator(mode='after')
    def transaction_before_audit(self):
        if self.transaction_date > self.context.audit_date:
            raise ValueError('İşlem tarihi inceleme tarihinden sonra olamaz.')
        return self


def tokens(text):
    text = unicodedata.normalize('NFKC', text).replace('I', 'ı').replace('İ', 'i').casefold()
    return [t for t in re.findall(r'[^\W_]+', text) if len(t) > 1 and t not in STOP_WORDS]


def rank(query, documents):
    """BM25, k1=1.5/b=.75; deterministic ties, no confidence interpretation."""
    terms = set(tokens(query))
    if not terms or not documents:
        return []
    counts = [Counter(tokens(d['search_text'])) for d in documents]
    lengths = [sum(c.values()) for c in counts]
    average = sum(lengths) / len(counts) or 1
    frequency = {t: sum(t in c for c in counts) for t in terms}
    ranked = []
    for document, counter, length in zip(documents, counts, lengths):
        matched = sorted(terms & counter.keys())
        score = sum(log(1 + (len(counts) - frequency[t] + .5) / (frequency[t] + .5))
                    * counter[t] * 2.5 / (counter[t] + 1.5 * (.25 + .75 * length / average)) for t in matched)
        if score > 0:
            ranked.append((score, document['source_id'], matched, document))
    return sorted(ranked, key=lambda row: (-row[0], row[1]))


def retrieve(request: RetrievalRequest, corpus=None):
    corpus = corpus or Corpus()
    eligible, excluded = [], []
    for card in catalog(corpus):
        app = applicability(card, request.context, [request.transaction_date], corpus)
        reasons = []
        if request.operation not in OPERATIONS.get(card['id'], set()):
            reasons.append('operation_not_supported')
        if app['eligibility'] != 'candidate':
            reasons.append('institution_' + app['eligibility'])
        if app['temporal_status'] != 'verified':
            reasons.append('date_' + app['temporal_status'])
        resolution = app['date_resolutions'][0]
        ids = [eid for eid in PRIMARY_EXCERPTS.get(card['id'], []) if eid in resolution['excerpt_ids']]
        if not ids or not corpus.proof_valid(ids):
            reasons.append('no_verified_primary_text')
        if reasons:
            excluded.append({'source_id': card['id'], 'reasons': reasons, 'applicability': app})
            continue
        excerpts = [{k: corpus.excerpts[eid][k] for k in ('id', 'text', 'document_id', 'text_sha256', 'document_sha256', 'locator')}
                    for eid in ids]
        eligible.append({'source_id': card['id'], 'law': card['law'], 'article': card['article'],
                         'title': card['title'], 'url': card['url'], 'mapping_limit': card['mapping_limit'],
                         'version_id': resolution['version_id'], 'applicability': app, 'excerpts': excerpts,
                         'search_text': ' '.join([card['title'], card['law'], card['article'], *[e['text'] for e in excerpts]])})
    rows = rank(request.query, eligible)
    matches = [{**{k: v for k, v in document.items() if k != 'search_text'},
                'score': round(score, 8), 'matched_terms': matched}
               for score, _, matched, document in rows[:request.limit]]
    result = {'version': VERSION, 'method': 'bm25_words', 'request': request.model_dump(mode='json'),
              'registry_sha256': corpus.registry_sha256, 'status': 'retrieved' if matches else 'abstained',
              'matches': matches, 'eligible_sources': len(eligible), 'ranked_sources': len(rows),
              'excluded': excluded, 'legal_validation': False, 'semantic_validation': False,
              'scope_basis': 'user_declared_context_and_operation', 'model_called': False,
              'limitation': 'Sözcük benzerliği hukuki uygulanabilirlik veya doğruluk puanı değildir. '
                            'Yalnız kayıtlı seçili hükümler aranır; bulunamayan kaynak, mevzuatta hüküm bulunmadığını göstermez.'}
    result['retrieval_sha256'] = digest(result)
    return result
