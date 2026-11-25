"""Archived official EU competition context, never an infringement decision.

This narrow route uses disclosed country/year, not publisher cartel labels.
The 2012 reference edition does not establish transaction-specific historical
applicability; that missing proof stays visible even when context is retrieved.
"""
import gzip
from hashlib import sha256
from html.parser import HTMLParser
import json

from procurement_rag.retrieval import rank
from . import registry

BUNDLE_SHA256='b0907268759b93ab39e54fe40ea09c92cf7dd89f882a4f0766ab4cafb771360b'
COUNTRIES=frozenset({'BG','FR','HU','LV','PT','ES','SE'})
MISSING=[
    'Teşebbüsler arası anlaşma veya uyumlu eylem ve rekabeti kısıtlayan amaç/etki kanıtı.',
    'Üye devletler arasındaki ticaretin etkilenebileceğine ilişkin somut inceleme.',
    '101(3) koşulları ve muafiyetlerin değerlendirilmesi.',
    'Özgün ihale dosyası, işlem tarihleri ve o tarihte uygulanabilir hukuk sürümü.',
]


class Paragraphs(HTMLParser):
    def __init__(self):super().__init__();self.items=[];self.inside=False;self.buf=[]
    def handle_starttag(self,tag,attrs):
        if tag=='p':self.inside=True;self.buf=[]
    def handle_data(self,data):
        if self.inside:self.buf.append(data)
    def handle_endtag(self,tag):
        if tag=='p' and self.inside:
            self.items.append(' '.join(''.join(self.buf).split()));self.inside=False


def source():
    folder=registry.INDEX.parent/'law'
    raw=(folder/'tfeu-101.json').read_bytes()
    if sha256(raw).hexdigest()!=BUNDLE_SHA256:raise ValueError('AB mevzuat paketi doğrulanamadı.')
    value=json.loads(raw);archive=(folder/'tfeu-2012.html.gz').read_bytes()
    if sha256(archive).hexdigest()!=value['archive_sha256']:raise ValueError('AB özgün kaynak arşivi değişti.')
    with gzip.open(folder/'tfeu-2012.html.gz','rb') as stream:document=stream.read(2*1024*1024+1)
    if len(document)>2*1024*1024 or sha256(document).hexdigest()!=value['document_sha256']:
        raise ValueError('AB özgün belge kimliği doğrulanamadı.')
    parser=Paragraphs();parser.feed(document.decode('utf-8'))
    start=parser.items.index('Article 101');end=parser.items.index('Article 102',start+1)
    if parser.items[start+2:end]!=value['paragraphs']:raise ValueError('AB madde aktarımı özgün belgeyle eşleşmedi.')
    return value


def packet(case):
    values=case.get('values',{});country=values.get('country');year=values.get('tender_year')
    if country not in COUNTRIES or type(year) is not int or not 2013<=year<=2022:
        return {'state':'scope_abstention','matches':[],'legal_verdict_allowed':False,
            'reason':'Bu dar kaynak güzergâhı yalnız BG/FR/HU/LV/PT/ES/SE ülkeleri ve tam sayı olarak verilen 2013–2022 ihale yılı için açılır. Diğer ülke/dönem için hüküm ayrıca doğrulanmalı.'}
    verified=source();paragraphs=verified['paragraphs']
    # Paragraphs 1 and 3 must travel together: a competition concern must not
    # lose the statutory exceptions simply because BM25 ranks them lower.
    sections=[('1',' '.join(paragraphs[:6])),('2',paragraphs[6]),('3',' '.join(paragraphs[7:]))]
    documents=[{'source_id':'EU-TFEU-101-'+section,'law':'AB İşleyişi Hakkında Antlaşma (TFEU)',
        'article':'101('+section+')','source_url':verified['source_url'],'canonical_url':verified['canonical_url'],
        'document_sha256':verified['document_sha256'],'edition':verified['edition'],
        'scope_state':'conditional_context','historical_applicability_verified':False,
        'search_text':text,
        'excerpt':{'text':text,'verified':True,'locator':'Article 101 paragraph '+section}}
        for section,text in sections]
    query='public procurement bid competition agreements prices '+str(country)+' '+str(year)
    ranked=rank(query,documents)
    matches=[{**r[3],'score':format(r[0],'.12g'),'matched_terms':r[2],
        'retrieval_role':'ranked_context' if r[3]['article']=='101(1)' else 'required_statutory_context'} for r in ranked]
    result={'state':'conditional_context','matches':matches,'queries':[query],
        'method':'scoped_bm25_with_required_statutory_context','legal_verdict_allowed':False,
        'applicability_proven':False,'missing_predicates':MISSING,
        'scope_basis':{'country':country,'source_tender_year':year,
            'exact_transaction_date_known':False,'historical_applicability_verified':False},
        'reason':'AB rekabet hukuku için koşullu bağlam getirildi. Ülke ve yıl tek başına 101. madde ihlalini '
            'veya uygulanabilirliğini kanıtlamaz. 2012 kaynak baskısı, işlem tarihindeki hukuk sürümü '
            'doğrulamasının yerine geçmez. Anlaşma, ticaret etkisi ve muafiyetler incelenmelidir.'}
    result['packet_sha256']=registry.digest(result)
    return result
