"""Frozen case-to-statute pilot; narrative projections never become ERP rows."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import random
import statistics

from payables_system2 import client as shared_client
from payables_system2.protocol import digest
from . import procurement_source_review as transport
from . import procurement_statute_cases as case_source
from . import procurement_statute_reasoning as reasoner


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path,value):
    Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def modules():
    return [('reasoner',Path(reasoner.__file__)),('cases',Path(case_source.__file__)),
            ('transport',Path(transport.__file__)),('client',Path(shared_client.__file__)),
            ('runner',Path(__file__))]


def prepare(folder,key_file):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    if (folder/'plan.json').exists():raise ValueError('official_reasoning_plan_exists')
    cases=case_source.cases();source=case_source.source_receipt();preflight=[]
    for case in cases:reasoner.validate_payload(case['payload'])
    for provider,model in reasoner.ARMS:
        client=None
        try:
            client=reasoner.client_for(shared_client.Settings(provider,model,key_file if provider=='evren' else None,2000,30.))
            identity=client.verify_free()
            if provider=='ollama' and identity.get('model_digest')!=reasoner.LOCAL_DIGEST:
                raise ValueError('official_reasoning_local_model')
            preflight.append({'provider':provider,'model':model,'verified_identity':identity,'failure_code':None})
        except Exception as exc:
            preflight.append({'provider':provider,'model':model,'verified_identity':None,'failure_code':reasoner.safe_error(exc)})
        finally:
            if client is not None:client.close()
    plan={'version':'official_procurement_statute_reasoning_v1',
        'created_at':datetime.now(timezone.utc).isoformat(),'source':source,'cases':cases,'cases_sha256':digest(cases),
        'scope':'Three developer-projected narratives from one official university-hosted 2023 audit report '
            'and seven separately marked synthetic counterfactuals. No developer-written conditional '
            'case application is sent. Official source text and case premises are provided. Not blind '
            'statute retrieval, institution anomaly detection, independent expert gold, or a representative legal accuracy sample. '
            'The public report may be in model training. Real projection expectations permit uncertainty because '
            'the report omits original documents and its legal conclusion is withheld.',
        'arms':[{'provider':p,'model':m} for p,m in reasoner.ARMS],'preflight':preflight,
        'trials_per_case_arm':1,'retries':0,'repair':False,'automatic_promotion':False,
        'decoding_difference':'Local constrained schema versus cloud JSON object; configured pipeline comparison.',
        'screen':'Report transport/shape, source-and-state routing, and qualitative premise/source consistency separately. '
            'Expected states and primary-source alternatives are developer references, not legal verdict labels. '
            'Never combine the three report projections and seven synthetic cases into a real-world accuracy denominator.',
        'manual_screen':{'raters':'Parent developer plus optional model-assisted issue spotting; no independent legal expert.',
            'identity_blinding':'Model/provider labels withheld from optional worker screening; parent may have seen runtime metadata.',
            'dimensions':['preserve statutory condition polarity','distinguish party claims and observations',
                'no invented original-document verification, identities, figures or thresholds',
                'preserve reported-percentage and scope limitations','no automatic public loss or general legality'],
            'labels':['concern','no_observed_concern','unclear'],'missing_ratings_are_not_passes':True},
        'threshold_before_considering_product_change':'All 10 replies complete and structurally bound, all 10 '
            'source/state routing screens satisfied, and no observed material prose defect in developer '
            'screening. Even satisfying this small screen does not automatically integrate a model or establish legal accuracy.',
        'frozen_modules':{name:sha256(path.read_bytes()).hexdigest() for name,path in modules()},
        'legal_validation':False,'semantic_validation':False,'independent_erp_accuracy_measured':False}
    plan['plan_sha256']=digest(plan)
    for name,path in modules():(folder/(name+'-frozen.py')).write_bytes(path.read_bytes())
    (folder/'admission-frozen.json').write_bytes(case_source.ADMISSION.read_bytes())
    write(folder/'plan.json',plan)
    return plan


def load(folder):
    folder=Path(folder);plan=read(folder/'plan.json');expected=plan.pop('plan_sha256')
    if digest(plan)!=expected or digest(plan['cases'])!=plan['cases_sha256']:
        raise ValueError('official_reasoning_plan_integrity')
    for name,path in modules():
        if (sha256(path.read_bytes()).hexdigest()!=plan['frozen_modules'][name]
                or sha256((folder/(name+'-frozen.py')).read_bytes()).hexdigest()!=plan['frozen_modules'][name]):
            raise ValueError('official_reasoning_policy_changed')
    if sha256((folder/'admission-frozen.json').read_bytes()).hexdigest()!=plan['source']['admission_sha256']:
        raise ValueError('official_reasoning_admission_changed')
    if any(digest(c['payload'])!=c['payload_sha256'] for c in plan['cases']):
        raise ValueError('official_reasoning_payload_changed')
    return {**plan,'plan_sha256':expected}


def arm_path(folder,provider,model):return Path(folder)/(provider+'-'+model.replace(':','-'))


def run(folder,provider,model,key_file=None):
    folder=Path(folder);plan=load(folder)
    if {'provider':provider,'model':model} not in plan['arms']:raise ValueError('official_reasoning_unplanned_arm')
    arm=arm_path(folder,provider,model);arm.mkdir(exist_ok=False)
    def one(case):
        result=reasoner.generate(case['payload'],provider,model,key_file=key_file)
        result.update(case_id=case['id'],plan_sha256=plan['plan_sha256'])
        write(arm/(case['id']+'.json'),result)
        print(json.dumps({k:result.get(k) for k in ('case_id','provider','mode','failure_code','elapsed_seconds')},ensure_ascii=True),flush=True)
    if provider=='ollama':
        for case in plan['cases']:one(case)
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures=[pool.submit(one,case) for case in plan['cases']]
            for future in as_completed(futures):future.result()


def screen(answer,case):
    primary=case['expected_screen']['primary_source_any_of']
    ids={a['source_id'] for a in answer['applications']}
    return {'state_in_developer_reference':answer['state'] in case['expected_screen']['allowed_states'],
            'primary_source_in_developer_reference':bool(ids.intersection(primary)),
            'semantic_or_legal_validation':False}


def report(folder):
    folder=Path(folder);plan=load(folder);arms=[]
    for spec in plan['arms']:
        arm=arm_path(folder,spec['provider'],spec['model']);rows=[]
        for case in plan['cases']:
            path=arm/(case['id']+'.json')
            if not path.exists():continue
            row=read(path);payload=case['payload']
            if (row['case_id']!=case['id'] or row['plan_sha256']!=plan['plan_sha256']
                    or row['provider']!=spec['provider'] or row['model']!=spec['model']
                    or row['request']!=reasoner.request(payload,**spec)
                    or row['request_sha256']!=digest(row['request']) or row['payload_sha256']!=case['payload_sha256']
                    or row['legal_validation'] is not False or row['semantic_validation'] is not False):
                raise ValueError('official_reasoning_result_binding')
            checks=None
            if 'response' in row:
                response=row['response']
                content=response['message']['content'] if spec['provider']=='ollama' else response['choices'][0]['message']['content']
                if content!=row['raw_reply'] or (type(content) is str and sha256(content.encode()).hexdigest()!=row['raw_reply_sha256']):
                    raise ValueError('official_reasoning_raw_changed')
            if row['mode']=='bound_draft':
                if row['attempts']!=1 or row['failure_code'] is not None:raise ValueError('official_reasoning_attempt')
                identity=row['verified_identity']
                if identity['provider']!=spec['provider'] or identity['model']!=spec['model']:
                    raise ValueError('official_reasoning_verified_identity')
                if spec['provider']=='ollama':
                    if (row['verified_identity']['model_digest']!=reasoner.LOCAL_DIGEST or response['model']!=spec['model']
                            or response['done'] is not True or response['done_reason']!='stop'):
                        raise ValueError('official_reasoning_model')
                elif (response['model']!=reasoner.CLOUD_MODEL or row['usage']['routed_model']!=reasoner.CLOUD_MODEL
                        or response['choices'][0]['finish_reason']!='stop'):
                    raise ValueError('official_reasoning_model')
                elif (float(identity['pricing']['prompt_token_price'])!=0
                        or float(identity['pricing']['completion_token_price'])!=0
                        or float(row['usage']['credits_held_cr'])!=0):
                    raise ValueError('official_reasoning_free_price')
                value=reasoner.validate(row['raw_reply'],payload)
                if value!=row['answer'] or reasoner.resolve(value,payload)!=row['resolved']:
                    raise ValueError('official_reasoning_answer_changed')
                checks=screen(value,case)
            elif row['mode']!='unavailable' or row['answer'] is not None or row['resolved'] is not None or not row['failure_code']:
                raise ValueError('official_reasoning_failed_answer')
            rows.append({**{k:row.get(k) for k in ('case_id','attempts','mode','failure_code','elapsed_seconds','answer')},
                **{k:case[k] for k in ('name','origin','report_finding')},'routing_screen':checks,
                'raw_record_sha256':sha256(path.read_bytes()).hexdigest()})
        summary=[]
        for origin in ('external_report_projection','synthetic_counterfactual'):
            selected=[r for r in rows if r['origin']==origin]
            summary.append({'origin':origin,'planned_cases':sum(c['origin']==origin for c in plan['cases']),
                'recorded_cases':len(selected),'bound_drafts':sum(r['mode']=='bound_draft' for r in selected),
                'source_and_state_screen':sum(bool(r['routing_screen']) and r['routing_screen']['state_in_developer_reference']
                    and r['routing_screen']['primary_source_in_developer_reference'] for r in selected)})
        durations=[r['elapsed_seconds'] for r in rows if r['elapsed_seconds'] is not None]
        arms.append({**spec,'planned_cases':len(plan['cases']),'recorded_cases':len(rows),
            'generation_attempts':sum(r['attempts'] for r in rows),'technical_failures':sum(r['mode']=='unavailable' for r in rows),
            'median_seconds':statistics.median(durations) if durations else None,'strata':summary,'rows':rows})
    return {'version':plan['version'],'plan_sha256':plan['plan_sha256'],'scope':plan['scope'],'arms':arms,
        'semantic_validation':False,'legal_validation':False,'production_changed':False,
        'manual_prose_screen_complete':False,'automatic_promotion':False}


def blind_packet(folder,output):
    folder=Path(folder);plan=load(folder);report(folder);items=[]
    for spec in plan['arms']:
        for case in plan['cases']:
            path=arm_path(folder,spec['provider'],spec['model'])/(case['id']+'.json')
            if not path.exists():continue
            row=read(path)
            if row['mode']=='bound_draft':items.append({'case_id':case['id'],'payload':case['payload'],'answer':row['answer'],
                                                       'provider':spec['provider'],'model':spec['model']})
    random.Random(22091112).shuffle(items)
    lookup=[];blind=[]
    for index,item in enumerate(items,1):
        rid='R'+str(index).zfill(2)
        lookup.append({'review_id':rid,**{k:item[k] for k in ('case_id','provider','model')}})
        blind.append({'review_id':rid,'payload':item['payload'],'answer':item['answer']})
    write(output,blind);write(Path(output).with_suffix('.map.json'),lookup)
    return len(blind)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('prepare','run','report','blind'))
    p.add_argument('folder',type=Path);p.add_argument('--key-file');p.add_argument('--provider');p.add_argument('--model');p.add_argument('--output',type=Path)
    args=p.parse_args()
    if args.command=='prepare':
        plan=prepare(args.folder,args.key_file)
        print(json.dumps({'cases':len(plan['cases']),'plan_sha256':plan['plan_sha256'],'preflight':plan['preflight']}))
    elif args.command=='run':run(args.folder,args.provider,args.model,args.key_file)
    elif args.command=='blind':
        if not args.output:p.error('--output required')
        print(json.dumps({'blind_items':blind_packet(args.folder,args.output)}))
    else:
        if not args.output:p.error('--output required')
        value=report(args.folder);write(args.output,value)
        print(json.dumps([{k:v for k,v in a.items() if k!='rows'} for a in value['arms']]))


if __name__=='__main__':main()
