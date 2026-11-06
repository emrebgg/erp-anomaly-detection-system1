"""Development probe: preselected family, one factual predicate per request.

The family comes from developer references; this cannot measure legal routing.
Reference values and expected premise links remain outside model requests.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import statistics
import time

from payables_system2.client import Settings
from payables_system2.protocol import canonical, digest
from . import procurement_condition_graph as graph
from . import procurement_condition_cases as cases_module
from . import procurement_source_review as transport
from . import procurement_statute_reasoning as validator
from payables_system2 import client as client_module, protocol

MODEL='gemma4:12b-it-q4_K_M'
NAMES=('medical_report','split_report','split_purpose','split_separate_needs',
       'medical_emergency','annual_opinion_claim_only')
# Developer-authored literal premise links, frozen before this probe. These
# check ID relevance in addition to value; they are not independent legal gold.
EVIDENCE={
 'medical_report':{'M0':['F1'],'M1':['F1'],'M2':[],'M3':['C1']},
 'split_report':{'S0':['F1'],'S1':[],'S2':[],'S3':[]},
 'split_purpose':{'S0':['F2'],'S1':['F1'],'S2':['F2'],'S3':['F2']},
 'split_separate_needs':{'S0':['F1'],'S1':['F2'],'S2':['F2'],'S3':['F2']},
 'medical_emergency':{'M0':['F1'],'M1':['F1'],'M2':['F2'],'M3':['F2']},
 'annual_opinion_claim_only':{'A0':['F1'],'A1':['F1'],'A2':['F2'],'A3':['F2'],'A4':['C1']},
}
INSTRUCTION='''Yalnız verilen TEK önermeyi, olgulara göre değerlendir. Hukuki sonuç veya serbest açıklama yazma.
predicate tanımı değerlendirilecek önermedir; onun doğru olduğunu varsayma. case.facts bu görevin açık öncülleridir; gerçek dünyada belgeyi doğruladığın anlamına gelmez. case.party_claims yalnız beyan, case.unknowns eksik bilgidir.
true: facts önermeyi destekler. false: facts önermenin tersini açıkça söyler. unknown: konu söylenmiyor, karar verilemiyor veya yalnız party_claims beyanı var. conflict: facts içinde hem önerme hem tersi açıkça verilmiş. Yokluğu söylenmeyen olguya false deme; araştırılmamış koşulu yanlış sayma. Çelişkide son cümleyi seçme.
Tek koşulu değerlendir; başka koşulun eksikliğini buna taşıma. Belirli olmayan ayrıntılar, önermede sorulmayan konularsa, açık öncülü bilinmiyor yapmaz. Tedarikçi veya tarih yakınlığı tek ihtiyaç/amaç kanıtı değildir.
evidence_ids yalnız aynı girdideki kimliklerden seçilir. true/false için destekleyen veya tersini söyleyen facts kimliğini seç; conflict için en az iki karşıt facts seç. unknown için boş liste veya yalnız beyanın kimliği olabilir. Metni kopyalama; uygulama seçilen kimlikten özgün metni getirir.
Yalnız value ve evidence_ids alanlarını içeren JSON döndür.'''


def make_items():
    out=[]
    for case in cases_module.cases():
        if case['name'] not in NAMES:continue
        family=case['reference']['selected_rules'][0]
        for atom in case['payload']['condition_registry']['atoms']:
            if atom['rule_id']!=family:continue
            context={'case':case['payload']['case'],'predicate':atom,
                'family_given_by_developer':family,'legal_verdict_allowed':False}
            value=case['reference']['values'][atom['id']]
            out.append({'id':case['id']+'-'+atom['id'],'case_id':case['id'],'name':case['name'],
                'origin':case['origin'],'payload':context,
                'reference':{'value':value,'required_evidence_ids':EVIDENCE[case['name']][atom['id']],
                    'evidence_policy':'For unknown: empty or referenced claim IDs. For definite values: '
                       'at least the listed literal supporting premise; extra given fact IDs do not alone fail, '
                       'but need manual review. For scope S0, eitherF1orF2may establish purchase context.'}})
    return out


def request(context):
    ids=[f['id'] for k in ('facts','party_claims') for f in context['case'][k]]
    schema={'type':'object','additionalProperties':False,'required':['value','evidence_ids'],'properties':{
        'value':{'type':'string','enum':list(graph.VALUES)},
        'evidence_ids':{'type':'array','minItems':0,'maxItems':3,'uniqueItems':True,
                        'items':{'type':'string','enum':ids}}}}
    return {'model':MODEL,'stream':False,'think':False,'format':schema,
        'messages':[{'role':'system','content':INSTRUCTION},{'role':'user','content':canonical(context)}],
        'options':{'temperature':0,'seed':2026110601,'num_ctx':8192,'num_predict':300},'keep_alive':'60s'}


def validate(raw,context):
    value=json.loads(raw,object_pairs_hook=validator.unique)
    if type(value) is not dict or set(value)!={'value','evidence_ids'} or value['value'] not in graph.VALUES:
        raise ValueError('single_condition_shape')
    refs=value['evidence_ids'];premises={f['id']:(kind,f) for kind in ('facts','party_claims') for f in context['case'][kind]}
    if type(refs) is not list or len(refs)>3 or any(type(r) is not str or r not in premises for r in refs) or len(set(refs))!=len(refs):
        raise ValueError('single_condition_premise_ids')
    if value['value'] in ('true','false') and not refs or value['value']=='conflict' and len(refs)<2:
        raise ValueError('single_condition_missing_premise')
    if value['value']!='unknown' and any(premises[r][0]!='facts' for r in refs):
        raise ValueError('single_condition_claim_promoted')
    return value


def modules():
    return {name:Path(module.__file__) for name,module in {'graph':graph,'cases':cases_module,
        'transport':transport,'validator':validator,'client':client_module,'protocol':protocol}.items()}|{'probe':Path(__file__)}


def write(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def prepare(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    if any(folder.iterdir()):raise ValueError('single_condition_plan_exists')
    items=make_items()
    assert len(items)==25
    plan={'version':'procurement_single_condition_probe_v1','created_at':datetime.now(timezone.utc).isoformat(),
        'items':items,'items_sha256':digest(items),'model':MODEL,'model_digest':graph.MODELS[MODEL],
        'scope':'Six already seen development cases; developer supplies the relevant rule family and '
            'individual predicate. Does not test retrieval/routing, independent legal validity, real ERP '
            'accuracy or fresh blind generalization. Prompt/task/input/context/output budget changed '
            'from the joint study; not a one-factor causal comparison.',
        'gate':'All25 complete and structurally bound; all values match developer references and each '
            'definite value binds the required literal supporting premise. Unknown must be empty or '
            'cite claims. Also manually review extra definite evidenceIDs. Even passing only permits '
            'considering a wider separate trial, no automatic product change or legal approval.',
        'attempts_per_item':1,'retries':0,'repair':False,'automatic_promotion':False,
        'frozen_modules':{name:sha256(path.read_bytes()).hexdigest() for name,path in modules().items()},
        'legal_validation':False,'semantic_validation':False}
    plan['plan_sha256']=digest(plan)
    for name,path in modules().items():(folder/(name+'-frozen.py')).write_bytes(path.read_bytes())
    write(folder/'plan.json',plan);return plan


def load(folder):
    folder=Path(folder);plan=json.loads((folder/'plan.json').read_text(encoding='utf8'));checksum=plan.pop('plan_sha256')
    if digest(plan)!=checksum or digest(plan['items'])!=plan['items_sha256']:raise ValueError('single_condition_plan_changed')
    for name,path in modules().items():
        if sha256(path.read_bytes()).hexdigest()!=plan['frozen_modules'][name] or sha256((folder/(name+'-frozen.py')).read_bytes()).hexdigest()!=plan['frozen_modules'][name]:
            raise ValueError('single_condition_policy_changed')
    return {**plan,'plan_sha256':checksum}


def run(folder):
    folder=Path(folder);plan=load(folder);target=folder/'records';target.mkdir(exist_ok=False)
    client=transport.client_for(Settings('ollama',MODEL,None,300,90.))
    try:
        identity=client.verify_free()
        if identity.get('provider')!='ollama' or identity.get('model')!=MODEL or identity['model_digest']!=plan['model_digest']:raise ValueError('single_condition_model_identity')
        for item in plan['items']:
            body=request(item['payload']);start=time.monotonic()
            out={'item_id':item['id'],'plan_sha256':plan['plan_sha256'],'request':body,'request_sha256':digest(body),
                'attempts':1,'mode':'unavailable','failure_code':None,'answer':None,'model_identity':identity}
            try:
                data=client.request('POST','/api/chat',json=body);out['response']={k:data.get(k) for k in ('model','done','done_reason','load_duration','eval_count','prompt_eval_count')}
                raw=(data.get('message') or {}).get('content');out['raw_reply']=raw
                if data.get('model')!=MODEL or data.get('done') is not True or data.get('done_reason')!='stop':raise ValueError('single_condition_incomplete')
                out['answer']=validate(raw,item['payload']);out['mode']='bound_predicate'
            except Exception as exc:out['failure_code']=transport.safe_error(exc)
            out['elapsed_seconds']=round(time.monotonic()-start,4);write(target/(item['id']+'.json'),out)
            print(json.dumps({k:out[k] for k in ('item_id','mode','failure_code','elapsed_seconds')},ensure_ascii=True),flush=True)
    finally:client.close()


def screen(answer,item):
    reference=item['reference'];refs=set(answer['evidence_ids']);required=set(reference['required_evidence_ids'])
    if answer['value']=='unknown':
        claims={f['id'] for f in item['payload']['case']['party_claims']};link_ok=refs<=claims
    elif item['payload']['predicate']['id']=='S0':link_ok=bool(refs & {'F1','F2'})
    else:link_ok=required<=refs
    return {'value_exact':answer['value']==reference['value'],'literal_premise_link_passed':link_ok,
        'extra_definite_ids_need_review':sorted(refs-required) if answer['value']!='unknown' else [],
        'not_independent_legal_validation':True}


def report(folder):
    folder=Path(folder);plan=load(folder);rows=[]
    for item in plan['items']:
        path=folder/'records'/(item['id']+'.json')
        if not path.exists():continue
        row=json.loads(path.read_text(encoding='utf8'))
        if row['plan_sha256']!=plan['plan_sha256'] or row['item_id']!=item['id'] or row['request']!=request(item['payload']) or row['request_sha256']!=digest(row['request']):raise ValueError('single_condition_record_changed')
        if row['mode']=='bound_predicate':
            if row['attempts']!=1 or row['failure_code'] is not None or row['model_identity'].get('provider')!='ollama' or row['model_identity'].get('model')!=MODEL or row['model_identity']['model_digest']!=plan['model_digest'] or row['response']['model']!=MODEL or row['response']['done'] is not True or row['response']['done_reason']!='stop' or validate(row['raw_reply'],item['payload'])!=row['answer']:raise ValueError('single_condition_answer_changed')
            row['screen']=screen(row['answer'],item)
        elif row['mode']!='unavailable' or row['answer'] is not None or not row['failure_code']:raise ValueError('single_condition_failed_record')
        rows.append({**row,'name':item['name'],'origin':item['origin'],'raw_record_sha256':sha256(path.read_bytes()).hexdigest()})
    bound=[r for r in rows if r['mode']=='bound_predicate']
    passed=[r for r in bound if r['screen']['value_exact'] and r['screen']['literal_premise_link_passed']]
    extra=[{'item_id':r['item_id'],'ids':r['screen']['extra_definite_ids_need_review']}
           for r in bound if r['screen']['extra_definite_ids_need_review']]
    return {'version':plan['version'],'plan_sha256':plan['plan_sha256'],'planned':25,'recorded':len(rows),
        'bound_predicates':len(bound),'value_exact':sum(r['screen']['value_exact'] for r in bound),
        'value_and_literal_link_exact':len(passed),'automated_value_id_screen_met':len(passed)==25,
        'manual_extra_evidence_review_required':extra,
        'research_screen_met':len(passed)==25 and not extra,
        'median_seconds':statistics.median([r['elapsed_seconds'] for r in rows]) if rows else None,
        'legal_validation':False,'semantic_validation':False,'production_changed':False,'automatic_promotion':False,'rows':rows}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=('prepare','run','report'))
    parser.add_argument('folder',type=Path);parser.add_argument('--output',type=Path);args=parser.parse_args()
    if args.command=='prepare':
        p=prepare(args.folder);print(json.dumps({'plan_sha256':p['plan_sha256'],'planned':25}))
    elif args.command=='run':run(args.folder)
    else:
        if not args.output:parser.error('--output required')
        r=report(args.folder);write(args.output,r);print(json.dumps({k:v for k,v in r.items() if k!='rows'}))
