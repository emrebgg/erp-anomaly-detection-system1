"""Fact → provision → conditional application. Never a confirmed legal verdict."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from payables_system2.protocol import digest
from . import VERSION

APPLICATIONS = {
    'goods_committee_formation': 'İhale sonucu mal alımı kapsamı, duyuru/görevlendirme tarihleri ve asıl komisyon kayıtları doğrulanıp sayı, başkan/uzman/yedek veya tüm üyelerin ara denetim personelinden olması yönündeki bildirilen eksiklik sabit olursa m.6/1–2 bakımından aykırılık şüphesi incelenebilir. Referans ve kullanıcı beyanı belge doğrulaması değildir; ceza veya kamu zararı sonucu kurulmaz.',
    'goods_committee_attendance': 'İlgili muayenede görevli asıl veya usulüne uygun yedek üyeler ve fiilî katılım kayıtları doğrulanıp bir üyenin dahi hazır olmadığı belirlenirse m.7(b) yönünden aykırılık şüphesi incelenebilir. İmza veya kabul onayı fiilî katılım yerine geçmez; teknik kalite, ceza veya kamu zararı sonucu kurulmaz.',
    'split_purchase': 'Alımların tek ihtiyacın parçaları olduğu ve eşik değerin altında kalma amacı asıl dosyalarla doğrulanırsa bölünme yasağı bakımından aykırılık şüphesi incelenebilir. Tarih yakınlığı ve toplam tutar, amaç unsurunu tek başına kanıtlamaz.',
    'direct_22d_limit': 'İşlem tarihindeki standart limit, adına alım yapılan idare, KDV hariç tutar ve özel limit bulunmadığı asıl dosyayla doğrulanırsa parasal sınır karşısında yöntem seçimi incelenebilir. Tutar karşılaştırması tek başına bütün usul şartlarının değerlendirilmesi değildir.',
    'direct_documents': 'Aktarımın tamlığına ek olarak asıl dosyada gerekli onay veya fiyat araştırması dayanağının bulunmadığı doğrulanırsa belge düzeni bakımından aykırılık şüphesi incelenebilir. Boş ERP referansı, belgenin gerçekte bulunmadığını tek başına kanıtlamaz.',
    'approval_research_sequence': 'Bildirilen tarihler asıl onay ve fiyat araştırması belgeleriyle doğrulanırsa onaydan sonra araştırma yapılması koşuluyla çelişki şüphesi incelenebilir. Aynı gün için saat ve işlem sırası ayrıca gerekir.',
    'medical_22f_basis': 'Somut ürünün niteliği ve alım gerekçesi asıl dosyada doğrulanıp seçilen bentteki koşulları karşılamadığı görülürse 22/f dayanağı bakımından aykırılık şüphesi incelenebilir. Bir üst veri sınıfı veya tıbbi ürün adı tek başına kapsam kararı değildir.',
    'line_acceptance': 'İhale/sözleşme rejimi, kısmi kabul koşulu ve asıl kabul belgeleri doğrulanırsa bildirilen ödeme miktarı ile kabul dayanağının ilişkisi incelenebilir. Miktar eşleşmesi teknik kalite veya yetkili kabul kararı yerine geçmez.',
    'payment_repeat': 'Ayrı banka işlemleri, aynı fatura/borç bağlantısı, hak sahibi ve avans/mahsup belgeleri doğrulanıp farkın usulüne uygun gerçekleştirilmiş başka bir gidere ait olmadığı belirlenirse, bildirilen fazla ödeme m.33/1 giderin gerçekleştirilmesi zinciri bakımından aykırılık şüphesi olarak incelenebilir. Fatura tutarı farkı tek başına hukuki aykırılık veya kamu zararı kararı değildir.',
    'acceptance_before_payment': 'Ödemenin avans veya özel usul olmadığı, asıl teslim/kabul dosyasının tamlığı ve yetkili onay/gerçekleştirme belgeleri doğrulanıp ödeme dayanağının bulunmadığı belirlenirse m.33/1 koşulları yönünden aykırılık şüphesi incelenebilir. ERP kabul referansının boş olması gerçek belgenin yokluğunu tek başına kanıtlamaz.',
}
PRIMARY_EXCERPTS = {
    'TR-GOODS-COMMITTEE-6': ['goods-2', 'goods-6p1', 'goods-6p2', 'goods-2005-transition'],
    'TR-GOODS-COMMITTEE-7B': ['goods-2', 'goods-7b'],
    'TR-5018-71': ['5018-71p1', '5018-71p2a', '5018-71p2b'],
    'TR-213-230': ['vuk-230-identity'], 'TR-5018-33': ['5018-33p1-current'],
    'TR-4734-5': ['4734-5p3'], 'TR-DT-4': ['dt-4p2'],
    'TR-DT-14': ['dt-14p3','dt-14p4','dt-14p5'],
    'TR-4734-22F': ['4734-22f'], 'TR-GOODS-ACCEPTANCE': ['goods-2','goods-24'],
    'TR-LIMIT-22D': ['limit-2025-22d','limit-2026-22d'],
}
STATES = {'conditional_concern','context_only','insufficient_basis','no_legal_basis'}
PUBLIC_LOSS_APPLICATIONS = {
    'payment_repeat': 'Aynı borç için hak sahibine yapılmış ayrı gerçek banka ödemeleri ve belirlenen karşılık doğrulanıp avans, mahsup ve başka borca dağıtım dışlanırsa m.71/2(a) fazla ödeme ölçütü yönünden şüphe incelenebilir. Kamu zararı sonucu için m.71/1 kapsamında kusur/ihmal, mevzuata aykırı fiil, nedensellik ve gerçek kamu kaynağı kaybı ayrıca kanıtlanmalıdır. ERP tutar farkı bu koşulları tek başına sağlamaz.',
    'acceptance_before_payment': 'Mal veya hizmetin fiilen alınmadan ödeme yapıldığı asıl belgelerle doğrulanıp izinli avans/özel usul dışlanırsa m.71/2(b) yönünden şüphe incelenebilir. M.71/1 kusur/ihmal, hukuka aykırılık, nedensellik ve kamu kaynağı kaybı koşulları ayrıca kanıtlanmalıdır. Eksik veya daha geç tarihli ERP kabul kaydı, fiilen teslim yapılmadığını tek başına kanıtlamaz.',
}


def rules_fingerprint():
    return sha256(Path(__file__).read_bytes()).hexdigest()


def floor(result):
    """Use trusted engine output. Retain every omitted element and alternative."""
    facts={f['id']:f for f in result['facts']}; sources={s['id']:s for s in result['sources']}
    evidence={e['id']:e for e in result['evidence']}
    entries=[]
    for finding in result['findings']:
        linked=[deepcopy(facts[f]) for f in finding['fact_ids']]
        eids=list(dict.fromkeys(e for f in linked for e in f['evidence_ids']))
        if any(e not in evidence for e in eids): raise ValueError('missing_evidence_record')
        questions=[{'id':f'{finding["id"]}:Q{i+1}','text':text} for i,text in enumerate(finding['missing_information'])]
        counters=[{'id':f'{finding["id"]}:C{i+1}','text':text} for i,text in enumerate(finding['alternative_explanations'])]
        arguments=[]
        for ref in finding['legal_references']:
            source=sources[ref['source_id']]; app=ref['applicability']
            permitted=(app['eligibility']=='candidate' and app['temporal_status']=='verified'
                       and source['source_integrity']=='verified' and app['legal_conclusion_allowed'] is False)
            role='identity_context' if source['id']=='TR-213-230' else 'normative_condition'
            state=('insufficient_basis' if not permitted or finding['status']=='insufficient_evidence'
                   else 'context_only' if role=='identity_context' else 'conditional_concern')
            resolved={eid for d in app['date_resolutions'] if d['status']=='verified' for eid in d.get('excerpt_ids',[])}
            excerpts=[deepcopy(e) for e in source['source_excerpts'] if e['verified']
                      and e['id'] in PRIMARY_EXCERPTS.get(source['id'],[]) and (e['id'] in resolved if permitted else True)]
            if source['id'] == 'TR-5018-71':
                branch = {'payment_repeat': '5018-71p2a', 'acceptance_before_payment': '5018-71p2b'}.get(finding['control'])
                excerpts = [e for e in excerpts if e['id'] in ('5018-71p1', branch)]
            if permitted and not excerpts: state='insufficient_basis'
            application=('Bu hüküm fatura kimliğini açıklayan bağlamdır. ERP tekrarından bu maddenin ihlal edildiği çıkarılmadı.' if role=='identity_context'
                         else APPLICATIONS.get(finding['control'],'Somut belge ve kurum kapsamı doğrulanmadan hukuki aykırılık sonucu çıkarılmadı.'))
            if source['id'] == 'TR-5018-71':
                application = PUBLIC_LOSS_APPLICATIONS[finding['control']]
            if state=='insufficient_basis': application='Bu hüküm için tarih, kapsam veya somut kanıt dayanağı tamamlanmadı. Aykırılık iddiası bu kaynağa dayandırılmadı; kaynak ve somut belgeler tamamlanmadan bu hüküm uygulanamaz.'
            arguments.append({'id':finding['id']+':'+source['id'],'source_id':source['id'],'role':role,'state':state,
                'law':source['law'],'article':source['article'],'url':source['url'],
                'norm_paraphrase':source['summary'],'rule_connection':ref['connection'],
                'conditional_application':application,'mapping_limit':source['mapping_limit'],
                'applicability':deepcopy(app),'source_excerpts':excerpts,
                'fact_ids':list(finding['fact_ids']),'legal_verdict':'not_determined'})
        state=('conditional_concern' if any(a['state']=='conditional_concern' for a in arguments)
               else 'context_only' if any(a['state']=='context_only' for a in arguments)
               else 'insufficient_basis' if arguments else 'no_legal_basis')
        entries.append({'finding_id':finding['id'],'control':finding['control'],'state':state,
            'observation':finding['observation'],'facts':linked,'evidence_ids':eids,
            'arguments':arguments,'questions':questions,'counterpoints':counters,
            'unmapped_reason':None if arguments else 'Bu bulgu için belirli bir mevzuat hükmüne yeterli bağlantı kurulmadı. Sözleşmesel veya veri kaynaklı fark, kendiliğinden kanun ihlali değildir.',
            'legal_verdict':'not_determined'})
    return entries


def packet(entries):
    """Only date/scope-eligible provisions go to the optional local model."""
    selected=[]
    for entry in entries:
        arguments=[a for a in entry['arguments'] if a['state'] in ('conditional_concern','context_only')]
        if not arguments: continue
        selected.append({'finding_id':entry['finding_id'],'observation':entry['observation'],
            'facts':[{k:f[k] for k in ('id','label','value')} for f in entry['facts']],
            'arguments':[{k:a[k] for k in ('id','source_id','role','state','law','article','norm_paraphrase','rule_connection','conditional_application')}
                         | {'official_texts':[{'id':e['id'],'text':e['text']} for e in a['source_excerpts']]} for a in arguments],
            'questions':entry['questions'],'counterpoints':entry['counterpoints']})
    return {'entries':selected,'legal_verdict_allowed':False}


def default_selection(payload):
    return {'selections':[{'finding_id':e['finding_id'],'argument_ids':[a['id'] for a in e['arguments']],
        'fact_ids':[f['id'] for f in e['facts']],'question_ids':[q['id'] for q in e['questions'][:2]],
        'counterpoint_ids':[c['id'] for c in e['counterpoints'][:1]],'stance':'abstain'} for e in payload['entries']]}


def schema(payload):
    def array(values): return {'type':'array','items':{'type':'string','enum':sorted(set(values))},'uniqueItems':True}
    entries=payload['entries']
    fields={'finding_id':{'type':'string','enum':[e['finding_id'] for e in entries]},
        'argument_ids':array(a['id'] for e in entries for a in e['arguments']),
        'fact_ids':array(f['id'] for e in entries for f in e['facts']),
        'question_ids':array(q['id'] for e in entries for q in e['questions']),
        'counterpoint_ids':array(c['id'] for e in entries for c in e['counterpoints']),
        'stance':{'type':'string','enum':['conditional_concern','context_only','abstain']}}
    # Empty enum arrays still permit []; validators handle an empty collection.
    return {'type':'object','additionalProperties':False,'required':['selections'],'properties':{
        'selections':{'type':'array','minItems':len(entries),'maxItems':len(entries),
            'items':{'type':'object','additionalProperties':False,'required':list(fields),'properties':fields}}}}


def validate_selection(raw,payload):
    def unique(pairs):
        output={}
        for k,v in pairs:
            if k in output: raise ValueError('duplicate_key')
            output[k]=v
        return output
    selection=json.loads(raw,object_pairs_hook=unique) if isinstance(raw,str) else deepcopy(raw)
    if type(selection) is not dict or set(selection)!= {'selections'} or type(selection['selections']) is not list: raise ValueError('selection_shape')
    expected={e['finding_id']:e for e in payload['entries']}; seen=set()
    if len(selection['selections'])!=len(expected): raise ValueError('finding_count')
    for row in selection['selections']:
        if type(row) is not dict or set(row)!={'finding_id','argument_ids','fact_ids','question_ids','counterpoint_ids','stance'}: raise ValueError('selection_fields')
        fid=row['finding_id']
        if not isinstance(fid,str) or fid not in expected or fid in seen: raise ValueError('finding_identity')
        seen.add(fid); entry=expected[fid]
        for key,collection in [('argument_ids','arguments'),('fact_ids','facts'),('question_ids','questions'),('counterpoint_ids','counterpoints')]:
            values=row[key]; allowed={v['id'] for v in entry[collection]}
            if not isinstance(values,list) or any(not isinstance(v,str) for v in values) or len(set(values))!=len(values) or not set(values)<=allowed: raise ValueError('unlinked_'+key)
        if set(row['fact_ids'])!={f['id'] for f in entry['facts']}: raise ValueError('omitted_facts')
        if row['stance'] not in ('conditional_concern','context_only','abstain'): raise ValueError('legal_promotion')
        selected=[a for a in entry['arguments'] if a['id'] in row['argument_ids']]
        if row['stance']!='abstain' and not selected: raise ValueError('missing_argument')
        if row['stance']=='conditional_concern' and not any(a['state']=='conditional_concern' for a in selected): raise ValueError('context_promoted')
        if row['stance']=='context_only' and any(a['state']!='context_only' for a in selected): raise ValueError('wrong_role')
    return selection


def assemble(result,selection=None,*,mode='template',attempts=0,failure_code=None,telemetry=None):
    if mode not in ('template','llm_selection','fallback','no_eligible_basis') or type(attempts) is not int or attempts not in (0,1): raise ValueError('generation_metadata')
    if mode=='llm_selection' and attempts!=1: raise ValueError('llm_attempt_required')
    entries=floor(result); payload=packet(entries)
    selected=validate_selection(selection or default_selection(payload),payload)
    by_id={s['finding_id']:s for s in selected['selections']}
    for entry in entries: entry['selection']=by_id.get(entry['finding_id'])
    answer={'version':VERSION,'analysis_sha256':result['analysis_sha256'],'case_sha256':result['case_sha256'],
        'engine_sha256':result['engine_sha256'],'registry_sha256':result['source_verification']['registry_sha256'],
        'rules_sha256':rules_fingerprint(),'mode':mode,'attempts':attempts,'failure_code':failure_code,'telemetry':telemetry,
        'entries':entries,'legal_validation':False,'semantic_validation':False,'confirmed_violation_count':None,
        'selection_validation':True,'llm_role':'provision_and_follow_up_selection',
        'coverage':{s:sum(e['state']==s for e in entries) for s in sorted(STATES)}}
    return {**answer,'rationale_sha256':digest(answer)}


def validate_dossier(dossier,result):
    if type(dossier) is not dict or dossier.get('version')!=VERSION: raise ValueError('dossier_version')
    expected=assemble(result,{ 'selections':[e['selection'] for e in dossier['entries'] if e['selection'] is not None]},
        mode=dossier['mode'],attempts=dossier['attempts'],failure_code=dossier['failure_code'],telemetry=dossier['telemetry'])
    if dossier!=expected: raise ValueError('dossier_changed')
    return dossier
