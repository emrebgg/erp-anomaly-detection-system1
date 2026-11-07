"""Research candidate, not a runtime default. Reuse the frozen scope/date gates."""
from copy import deepcopy
from functools import lru_cache
from importlib.metadata import version

from snowballstemmer.turkish_stemmer import TurkishStemmer
from payables_system2.protocol import digest
from procurement_legal.corpus import Corpus
from procurement_legal.sources import applicability, catalog
from procurement_reasoning.core import PRIMARY_EXCERPTS
from procurement_rag.retrieval import OPERATIONS, rank, tokens

STEMMER_VERSION='3.1.1'
ALIASES={'sınır':'limit'}
FIELD_WEIGHTS={'title':3.0,'body':1.0,'citation':0.3}


@lru_cache(maxsize=8192)
def stem(token):
    # Snowball instances mutate their buffers: never share an instance across requests.
    value=TurkishStemmer().stemWord(token)
    value=value if len(value)>1 else token
    return ALIASES.get(value,value)


def normalized(text):return [stem(t) for t in tokens(text)]


def rank_normalized(query,documents):
    totals={d['source_id']:0.0 for d in documents};terms={d['source_id']:set() for d in documents}
    normalized_query=' '.join(normalized(query))
    # Generic law names occur on many article cards. Score their citation field
    # below the article title and original clause; do not alter scope eligibility.
    for field,weight in FIELD_WEIGHTS.items():
        transformed=[{**d,'search_text':' '.join(normalized(d['field_texts'][field]))} for d in documents]
        for score,identity,matched,_ in rank(normalized_query,transformed):
            totals[identity]+=weight*score;terms[identity].update(matched)
    return sorted([(totals[d['source_id']],d['source_id'],sorted(terms[d['source_id']]),d)
        for d in documents if totals[d['source_id']]>0],key=lambda row:(-row[0],row[1]))


def retrieve(request,corpus=None):
    if version('snowballstemmer')!=STEMMER_VERSION:raise ValueError('candidate_normalizer_version')
    corpus=corpus or Corpus();eligible=[];excluded=[]
    for card in catalog(corpus):
        app=applicability(card,request.context,[request.transaction_date],corpus);reasons=[]
        if request.operation not in OPERATIONS.get(card['id'],set()):reasons.append('operation_not_supported')
        if app['eligibility']!='candidate':reasons.append('institution_'+app['eligibility'])
        if app['temporal_status']!='verified':reasons.append('date_'+app['temporal_status'])
        resolution=app['date_resolutions'][0]
        ids=[e for e in PRIMARY_EXCERPTS.get(card['id'],[]) if e in resolution['excerpt_ids']]
        if not ids or not corpus.proof_valid(ids):reasons.append('no_verified_primary_text')
        if reasons:
            excluded.append({'source_id':card['id'],'reasons':reasons,'applicability':app});continue
        excerpts=[{k:corpus.excerpts[e][k] for k in ('id','text','document_id','text_sha256','document_sha256','locator')} for e in ids]
        eligible.append({'source_id':card['id'],'law':card['law'],'article':card['article'],'title':card['title'],'url':card['url'],
            'mapping_limit':card['mapping_limit'],'version_id':resolution['version_id'],'applicability':app,'excerpts':excerpts,
            'search_text':' '.join([card['title'],card['law'],card['article'],*[e['text'] for e in excerpts]]),
            'field_texts':{'title':card['title'],'body':' '.join(e['text'] for e in excerpts),'citation':card['law']+' '+card['article']}})
    ranked=rank_normalized(request.query,eligible)
    matches=[{**{k:v for k,v in doc.items() if k not in ('search_text','field_texts')},'score':round(score,8),'matched_terms':terms}
        for score,_,terms,doc in ranked[:request.limit]]
    result={'version':'procurement_retrieval_normalization_candidate_v2','method':'bm25_turkish_fields',
        'normalization':{'library':'snowballstemmer','version':STEMMER_VERSION,'algorithm':'turkish','aliases':deepcopy(ALIASES),'field_weights':deepcopy(FIELD_WEIGHTS)},
        'request':request.model_dump(mode='json'),'registry_sha256':corpus.registry_sha256,
        'status':'retrieved' if matches else 'abstained','matches':matches,'eligible_sources':len(eligible),'ranked_sources':len(ranked),
        'excluded':excluded,'legal_validation':False,'semantic_validation':False,'scope_basis':'user_declared_context_and_operation',
        'model_called':False,'limitation':'Ek ve sözcük normalleştirmesi hukuki uygulanabilirlik veya doğruluk değildir. Araştırma adayı; çalışan varsayılan yöntem değiştirilmedi.'}
    result['retrieval_sha256']=digest(result)
    return result
