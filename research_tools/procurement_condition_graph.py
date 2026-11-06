"""Research: model-assigned factual predicates, explicit sourced rule evaluation.

Resolving a premise ID proves text identity, never entailment. The registry is authored
by the developer, not independently validated legislation or autonomous retrieval.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import time

from payables_system2.client import Settings
from payables_system2.protocol import canonical, digest
from .procurement_source_review import client_for, safe_error
from .procurement_statute_reasoning import unique, validate_payload

VERSION = 'procurement_condition_graph_research_v2'
MODELS = {
    'gemma4:12b-it-q4_K_M': '6114515d63c17436a7c0417d82820ac65ad643e2806c5a3c89cb62846436ed0b',
    'qwen3.5:9b-q8_0': '441ec31e4d2aedceb97dd834b036db104d943fbe3dbc1e5c8ac95eeaa9141c77',
}
VALUES = ('true', 'false', 'unknown', 'conflict')
ATOM_SPECS = [
    ('M0', 'medical_medicines', 'Alımın bildirilen yöntemi 22/f bendidir.', 'S01', ['4734-22f']),
    ('M1', 'medical_medicines', 'Alım konusu ilaç, aşı, serum, anti-serum, kan veya kan ürünü grubundadır; diğer hasta-özgü/test sarf grubu değildir.', 'S01', ['4734-22f']),
    ('M2', 'medical_medicines', 'Ürünün özelliği ve belli süre içinde kullanılma zorunluluğu nedeniyle stoklanması ekonomik değildir.', 'S01', ['4734-22f']),
    ('M3', 'medical_medicines', 'Alım konusu ürünün acil durumda kullanım gereği vardır.', 'S01', ['4734-22f']),
    ('A0', 'annual_budget', 'İncelenen bağlam idarenin aynı alım türündeki yıllık 21/f ve 22/d harcama/ödenek karşılaştırmasıdır.', 'S04', ['62i-4-2','62i-4-3']),
    ('A1', 'annual_budget', 'Verilen yıllık harcama/ödenek oranı yüzde ondan büyüktür; bildirilen oranı yeniden hesaplanmış sayma.', 'S03', ['4734-62i']),
    ('A2', 'annual_budget', 'Oranın bütçe sahibi, alım türü, yıllık kapsam, ödenek paydası ve hesaba giren giderler bakımından hesap temeli doğru verilmiştir.', 'S04', ['62i-4-2','62i-4-3']),
    ('A3', 'annual_budget', 'Bu karşılaştırmada düşük ödenek istisnalarının uygulanmadığı verilmiştir.', 'S04', ['62i-4-4','62i-4-5','62i-4-6']),
    ('A4', 'annual_budget', 'Aşımdan önce verilmiş, aynı takvim yılını ve bu harcamaları kapsayan geçerli Kurul uygun görüşü vardır.', 'S04', ['62i-4-2','62i-6-4']),
    ('S0', 'splitting', 'Bağlam mal/hizmet alımı veya yapım ihtiyacına ilişkin ayrı alımlar/parçalama incelemesidir.', 'S02', ['4734-5p3']),
    ('S1', 'splitting', 'Ayrı işlemler tek bir alım ihtiyacına aittir.', 'S02', ['4734-5p3']),
    ('S2', 'splitting', 'Tek bir alım ihtiyacı ayrı alımlara bölünmüştür; bağımsız ihtiyaçlar sırf yakın tarihli diye bölünme değildir.', 'S02', ['4734-5p3']),
    ('S3', 'splitting', 'Bölmenin eşik değer altında kalmak amacıyla yapıldığı verilmiştir; yakın tarih veya aynı firma tek başına bu amacı göstermez.', 'S02', ['4734-5p3']),
]
RULES = [
    {'id':'medical_medicines','title':'22/f · ilaç ve benzeri ilk ürün grubu',
     'source_ids':['S01'],'scope':['and','M0','M1'],
     'concern':['not',['or','M2','M3']],
     'limit':'Yalnız hükmün ilaç/aşı/serum/anti-serum/kan/kan ürünü kolu; hasta-özgü ve test/tetkik sarfı bu grafikle karara bağlanmaz.'},
    {'id':'annual_budget','title':'Yıllık parasal limitli harcama · verilen oran',
     'source_ids':['S03','S04'],'scope':'A0',
     'concern':['and','A1','A2','A3',['not','A4']],
     'limit':'Bildirilen oran kullanılır; eksik tutarlardan yeniden hesaplanmaz. Başka bütçe/ihale kuralları hakkında uygunluk sonucu değildir.'},
    {'id':'splitting','title':'Eşik altında kalma amaçlı ihtiyaç bölünmesi',
     'source_ids':['S02'],'scope':'S0','concern':['and','S1','S2','S3'],
     'limit':'Tedarikçinin aynı olması veya tarih yakınlığı ayrıca zorunlu yasal koşul diye eklenmez; diğer ihale hükümlerine genellenmez.'},
]
ATOM_IDS = [x[0] for x in ATOM_SPECS]
RULE_IDS = [r['id'] for r in RULES]
INSTRUCTION = '''Verilen satın alma öncüllerini kayıtlı hüküm koşullarıyla eşleştir. Hukuki sonuç veya serbest gerekçe yazma.
case.facts görevde verilmiş öncüllerdir; gerçek dünyada asıl belgeyi doğruladığın anlamına gelmez. case.party_claims yalnız taraf beyanıdır. case.unknowns ve hiç söylenmeyen koşullar bilinmiyor kalır. Kayıt eksikliği veya bir koşulun araştırılmaması onun yanlış olduğu anlamına gelmez.
selected_rules: yalnız olayın konusu olan kayıtlı kural kimlikleri; hepsini doldurmak zorunda değilsin, ilgisiz vakada boş liste. İlgili her kuralın TÜM koşullarını değerlendir; seçilmeyen kuralların koşulları unknown ve evidence_ids boş olsun.
Her atomun tanımı değerlendirilecek önermedir. true: öncül bu önermeyi açıkça destekler. false: öncül tersini açıkça verir. unknown: verilmemiş, yalnız beyan edilmiş veya karar verilemiyor. conflict: facts içinde önermenin hem kendisi hem tersi açıkça verilmiş. Çelişkiyi çözme, son cümleyi tercih etme.
true/false için yalnız facts kimliğini evidence_ids içinde seç. conflict için en az iki farklı facts kimliği seç. unknown ise evidence_ids boş olabilir; yalnız party_claims beyanı biliniyorsa unknown ile onun kimliğini koruyabilirsin. Unknown bir atom için başka bir facts kimliğini zorunlu doldurma.
Olgu metnini kopyalama, alıntı veya yeni olgu üretme. Uygulama seçtiğin kimlikten özgün tam metni ve beyan/öncül ayrımını kendisi getirir. unknowns satırları kanıt değildir.
Örnek cevap veya vaka etiketi verilmez. Atom tanımındaki olumsuzluğu koru: stoklamanın ekonomik olması, stoklamanın ekonomik olmaması önermesini false yapar. Acil kullanım ile ekonomik stoklama ayrı koşullardır. Birlikte ele alınacakları grafikte zaten tanımlıdır.
Tek ürüne ilişkin 22/f alımından yıllık 21/f–22/d bütçe kuralına geçme. Gelecek yıl başvurma niyeti mevcut yılın önceden verilmiş uygun görüşü değildir. Aynı gizlenmiş firma etiketi kimlik kanıtı değildir.
Yalnız şemadaki JSON'u döndür: selected_rules ve bütün atomları içeren atoms. Her atomda yalnız value ve evidence_ids bulunur.'''


def registry(provisions):
    sources = {p['id']:p for p in provisions}
    atoms = []
    for atom_id, rule, text, source_id, excerpt_ids in ATOM_SPECS:
        source = sources[source_id]
        refs = [{k:e[k] for k in ('id','text','text_sha256')} for e in source['excerpts'] if e['id'] in excerpt_ids]
        if {e['id'] for e in refs} != set(excerpt_ids):
            raise ValueError('condition_source_missing')
        for ref in refs:
            if sha256(ref['text'].encode('utf8')).hexdigest() != ref['text_sha256']:
                raise ValueError('condition_source_changed')
        atoms.append({'id':atom_id,'rule_id':rule,'predicate':text,'source_id':source_id,'excerpts':refs})
    return {'version':VERSION,'author':'developer; not independent legal validation',
            'atoms':atoms,'rules':deepcopy(RULES),'legal_verdict_allowed':False}


def payload(case_payload):
    return {'case':deepcopy(case_payload['case']), 'provisions':deepcopy(case_payload['provisions']),
            'condition_registry':registry(case_payload['provisions']),'legal_verdict_allowed':False}


def schema(context):
    validate_context(context)
    ids = [f['id'] for kind in ('facts','party_claims') for f in context['case'][kind]]
    atom = {'type':'object','additionalProperties':False,'required':['value','evidence_ids'],'properties':{
        'value':{'type':'string','enum':list(VALUES)},
        'evidence_ids':{'type':'array','minItems':0,'maxItems':3,'uniqueItems':True,
                        'items':{'type':'string','enum':ids}}}}
    return {'type':'object','additionalProperties':False,'required':['selected_rules','atoms'],'properties':{
        'selected_rules':{'type':'array','minItems':0,'maxItems':3,'uniqueItems':True,
                          'items':{'type':'string','enum':RULE_IDS}},
        'atoms':{'type':'object','additionalProperties':False,'required':ATOM_IDS,
                 'properties':{key:deepcopy(atom) for key in ATOM_IDS}}}}


def validate_context(context):
    if type(context) is not dict or set(context)!={'case','provisions','condition_registry','legal_verdict_allowed'}:
        raise ValueError('condition_payload_shape')
    validate_payload({k:context[k] for k in ('case','provisions','legal_verdict_allowed')})
    if context['condition_registry']!=registry(context['provisions']):
        raise ValueError('condition_registry_changed')
    return context


def validate(raw, context):
    validate_context(context)
    if type(raw) is not str or len(raw)>32000:raise ValueError('condition_reply_size')
    result=json.loads(raw,object_pairs_hook=unique)
    if type(result) is not dict or set(result)!={'selected_rules','atoms'}:raise ValueError('condition_fields')
    rules=result['selected_rules'];atoms=result['atoms']
    if (type(rules) is not list or len(rules)>3 or any(type(r) is not str or r not in RULE_IDS for r in rules)
            or len(set(rules))!=len(rules)):raise ValueError('condition_rules')
    if type(atoms) is not dict or set(atoms)!=set(ATOM_IDS):raise ValueError('condition_atoms')
    premises={f['id']:(kind,f['text']) for kind in ('facts','party_claims') for f in context['case'][kind]}
    if len(premises)!=sum(len(context['case'][k]) for k in ('facts','party_claims')):
        raise ValueError('condition_duplicate_premise_id')
    owners={spec[0]:spec[1] for spec in ATOM_SPECS}
    for atom_id, row in atoms.items():
        if type(row) is not dict or set(row)!={'value','evidence_ids'} or type(row['value']) is not str or row['value'] not in VALUES:
            raise ValueError('condition_atom_shape')
        refs=row['evidence_ids'];value=row['value']
        if type(refs) is not list or len(refs)>3:raise ValueError('condition_evidence')
        seen=set()
        for ref in refs:
            if type(ref) is not str or ref not in premises:
                raise ValueError('condition_evidence_id')
            kind,_=premises[ref]
            if ref in seen:raise ValueError('condition_evidence_duplicate')
            seen.add(ref)
            if value!='unknown' and kind!='facts':raise ValueError('condition_claim_promoted')
        if (value in ('true','false') and not refs) or (value=='conflict' and len(refs)<2):
            raise ValueError('condition_missing_evidence')
        if owners[atom_id] not in rules and (value!='unknown' or refs):
            raise ValueError('condition_foreign_rule_atom')
    # This binds premise IDs, provenance and registry membership, not entailment.
    return result


def truth(expression, values):
    if type(expression) is str:
        value=values[expression]
        if value not in VALUES:raise ValueError('condition_truth_value')
        return 'unknown' if value=='conflict' else value
    op,*children=expression
    result=[truth(x,values) for x in children]
    if op=='not' and len(result)==1:return {'true':'false','false':'true','unknown':'unknown'}[result[0]]
    if op=='and' and result:return 'false' if 'false' in result else 'true' if all(x=='true' for x in result) else 'unknown'
    if op=='or' and result:return 'true' if 'true' in result else 'false' if all(x=='false' for x in result) else 'unknown'
    raise ValueError('condition_operator')


def evaluate(answer, context):
    validate(canonical(answer),context)
    values={key:row['value'] for key,row in answer['atoms'].items()};resolved=[]
    premises={f['id']:{**deepcopy(f),'kind':kind} for kind in ('facts','party_claims') for f in context['case'][kind]}
    for rule in RULES:
        if rule['id'] not in answer['selected_rules']:continue
        scope=truth(rule['scope'],values);concern=truth(rule['concern'],values)
        state=('out_of_registered_scope' if scope=='false' else 'insufficient_basis' if scope=='unknown'
               else {'true':'conditional_concern','false':'no_concern_in_given_scope','unknown':'insufficient_basis'}[concern])
        selected=[atom for atom in context['condition_registry']['atoms'] if atom['rule_id']==rule['id']]
        resolved.append({'rule_id':rule['id'],'source_ids':rule['source_ids'],'scope_value':scope,
            'concern_value':concern,'state':state,'scope_limit':rule['limit'],
            'predicates':[{**deepcopy(atom),'model_assignment':deepcopy(answer['atoms'][atom['id']]),
                'resolved_evidence':[deepcopy(premises[key]) for key in answer['atoms'][atom['id']]['evidence_ids']]} for atom in selected],
            'unresolved_atoms':[atom['id'] for atom in selected if values[atom['id']] in ('unknown','conflict')],
            'conflicting_atoms':[atom['id'] for atom in selected if values[atom['id']]=='conflict']})
    return {'rules':resolved,'no_rule_selected':not bool(resolved),
            'legal_validation':False,'semantic_validation':False,'premise_id_binding_only':True,'model_quote_generation':False}


def request(context, model):
    if model not in MODELS:raise ValueError('condition_unplanned_model')
    return {'model':model,'stream':False,'think':False,'format':schema(context),
        'messages':[{'role':'system','content':INSTRUCTION},{'role':'user','content':canonical(context)}],
        'options':{'temperature':0,'seed':20261105,'num_ctx':16384,'num_predict':3000},'keep_alive':'60s'}


def generate(context,model,client_factory=client_for):
    body=request(context,model);start=None;client=None
    out={'model':model,'request':body,'request_sha256':digest(body),'payload_sha256':digest(context),
         'attempts':0,'mode':'unavailable','answer':None,'resolved':None,'failure_code':None,
         'legal_validation':False,'semantic_validation':False}
    try:
        client=client_factory(Settings('ollama',model,None,3000,180.))
        identity=client.verify_free();out['verified_identity']=identity
        if identity.get('provider')!='ollama' or identity.get('model')!=model or identity.get('model_digest')!=MODELS[model]:
            raise ValueError('condition_model_identity')
        out['attempts']=1;start=time.monotonic();data=client.request('POST','/api/chat',json=body)
        out['elapsed_seconds']=round(time.monotonic()-start,4)
        raw=(data.get('message') or {}).get('content');out['raw_reply']=raw
        out['raw_reply_sha256']=sha256(raw.encode()).hexdigest() if type(raw) is str else None
        out['response']={k:data.get(k) for k in ('model','done','done_reason','prompt_eval_count','eval_count','load_duration','eval_duration')}
        if data.get('model')!=model or data.get('done') is not True or data.get('done_reason')!='stop':
            raise ValueError('condition_incomplete_or_model')
        out['answer']=validate(raw,context);out['resolved']=evaluate(out['answer'],context);out['mode']='bound_graph'
    except Exception as exc:
        out['failure_code']=safe_error(exc);out['answer']=None;out['resolved']=None
    finally:
        if start is not None and 'elapsed_seconds' not in out:out['elapsed_seconds']=round(time.monotonic()-start,4)
        if client is not None:
            try:client.close()
            except Exception as exc:out['close_failure_code']=safe_error(exc)
    return out


def policy_hash():
    return sha256(Path(__file__).read_bytes()).hexdigest()
