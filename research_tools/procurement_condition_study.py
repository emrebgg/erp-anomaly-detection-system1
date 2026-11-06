"""Frozen paired local-model study of sourced atomic premise assignments."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import statistics

from payables_system2 import client as client_module, protocol
from payables_system2.client import Settings
from payables_system2.protocol import canonical, digest
from . import procurement_condition_graph as graph
from . import procurement_condition_cases as case_module
from . import procurement_statute_cases as source_module
from . import procurement_statute_reasoning as shared_validator
from . import procurement_source_review as transport


def read(path):return json.loads(Path(path).read_text(encoding='utf8'))
def write(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def modules():
    return {name:Path(module.__file__) for name,module in {
        'graph':graph,'cases':case_module,'sources':source_module,'shared_validator':shared_validator,
        'transport':transport,'client':client_module,'protocol':protocol}.items()} | {'runner':Path(__file__)}


def prepare(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    if any(folder.iterdir()):raise ValueError('condition_study_folder_not_empty')
    cases=case_module.cases()
    for row in cases:
        graph.validate_context(row['payload']);row['payload_sha256']=digest(row['payload'])
        for model in graph.MODELS:graph.request(row['payload'],model)
    preflight=[]
    for model,checksum in graph.MODELS.items():
        client=graph.client_for(Settings('ollama',model,None,3000,15.))
        try:
            identity=client.verify_free()
            if identity['model_digest']!=checksum:raise ValueError('condition_preflight_model')
            preflight.append(identity)
        finally:client.close()
    plan={'version':'procurement_condition_study_v2','created_at':datetime.now(timezone.utc).isoformat(),
        'cases':cases,'cases_sha256':digest(cases),'source':source_module.source_receipt(),
        'models':graph.MODELS,'preflight':preflight,'case_count':18,'generation_attempts_planned':36,
        'schedule':'Gemma then Qwen, each case list order, serial requests on one GPU.',
        'scope':'Developer-authored predicate registry over selected primary provisions. Three reused public audit '
            'narrative projections, seven previously seen synthetic cases, eight new developer controls. '
            'Not independent ERP labels, blind legal retrieval, autonomous legislation formalization, or expert legal gold.',
        'architecture_difference':'Model assigns predicates and fact/claim IDs; application resolves original full text and developer-authored graph '
            'computes a scoped state. It does not freely write legal reasons. Cannot infer improvement causally '
            'against the previous free-writing study: prompt, task, rules, output and cases changed.',
        'relationship_to_v1':'Separately frozen revision after18Gemma pilot calls. V1A4 cited only6/4; V2also '
            'binds4/2 for prior approval. V2chooses premiseIDs and resolves text instead of model quote copying. '
            'Same18seen cases and developer references, changed prompt/format/source bindings; not a blind test '
            'or one-factor causal experiment. V1Qwen arm was not run; original18Gemma replies remain unchanged.',
        'gate':'Each model separately: all18 complete and structurally bound; selected-rule sets exact; all13 '
            'predicate values equal developer references in each case, and all scoped states equal references. '
            'Separate exact-match results for active rule predicates and irrelevant unknown predicates. '
            'Even passing is only a research screen, never automatic integration or legal certification.',
        'legal_validation':False,'semantic_validation':False,'production_changed':False,
        'automatic_promotion':False,'trials_per_case_model':1,'retries':0,'repair':False,
        'frozen_modules':{name:sha256(path.read_bytes()).hexdigest() for name,path in modules().items()}}
    plan['plan_sha256']=digest(plan)
    for name,path in modules().items():(folder/(name+'-frozen.py')).write_bytes(path.read_bytes())
    (folder/'admission-frozen.json').write_bytes(source_module.ADMISSION.read_bytes())
    write(folder/'plan.json',plan)
    return plan


def load(folder):
    folder=Path(folder);plan=read(folder/'plan.json');checksum=plan.pop('plan_sha256')
    if digest(plan)!=checksum or digest(plan['cases'])!=plan['cases_sha256']:
        raise ValueError('condition_plan_changed')
    for name,path in modules().items():
        if (sha256(path.read_bytes()).hexdigest()!=plan['frozen_modules'][name]
                or sha256((folder/(name+'-frozen.py')).read_bytes()).hexdigest()!=plan['frozen_modules'][name]):
            raise ValueError('condition_study_policy_changed')
    if sha256((folder/'admission-frozen.json').read_bytes()).hexdigest()!=plan['source']['admission_sha256']:
        raise ValueError('condition_admission_changed')
    for row in plan['cases']:
        if digest(row['payload'])!=row['payload_sha256']:raise ValueError('condition_payload_changed')
        graph.validate_context(row['payload'])
    return {**plan,'plan_sha256':checksum}


def arm_path(folder,model):return Path(folder)/model.replace(':','-')


def run(folder,model):
    plan=load(folder)
    if model not in plan['models']:raise ValueError('condition_unplanned_arm')
    target=arm_path(folder,model);target.mkdir(exist_ok=False)
    for case in plan['cases']:
        row=graph.generate(case['payload'],model)
        row.update(case_id=case['id'],plan_sha256=plan['plan_sha256'])
        write(target/(case['id']+'.json'),row)
        print(json.dumps({k:row.get(k) for k in ('case_id','model','mode','failure_code','elapsed_seconds')},ensure_ascii=True),flush=True)


def screen(answer, resolved, case):
    reference=case['reference'];chosen=answer['selected_rules']
    active={a[0] for a in graph.ATOM_SPECS if a[1] in reference['selected_rules']}
    errors=[key for key in graph.ATOM_IDS if answer['atoms'][key]['value']!=reference['values'][key]]
    expected=reference['states'];states={r['rule_id']:r['state'] for r in resolved['rules']}
    return {'routing_exact':set(chosen)==set(reference['selected_rules']),
        'all_atom_values_exact':not errors,'active_rule_atom_errors':[k for k in errors if k in active],
        'irrelevant_atom_errors':[k for k in errors if k not in active],
        'active_atom_denominator':len(active),'irrelevant_atom_denominator':len(graph.ATOM_IDS)-len(active),
        'state_exact':states==expected,'errors':errors,'computed_states':states,
        'reference_states':expected,'not_independent_legal_accuracy':True}


def report(folder):
    folder=Path(folder);plan=load(folder);arms=[]
    for model in plan['models']:
        rows=[]
        for case in plan['cases']:
            path=arm_path(folder,model)/(case['id']+'.json')
            if not path.exists():continue
            row=read(path);body=graph.request(case['payload'],model)
            if (row['plan_sha256']!=plan['plan_sha256'] or row['case_id']!=case['id']
                    or row['model']!=model or row['payload_sha256']!=case['payload_sha256']
                    or row['request']!=body or row['request_sha256']!=digest(body)
                    or row['legal_validation'] is not False or row['semantic_validation'] is not False):
                raise ValueError('condition_record_changed')
            if row['mode']=='bound_graph':
                response=row['response']
                if (row['attempts']!=1 or row['failure_code'] is not None
                        or row['verified_identity']['model_digest']!=plan['models'][model]
                        or response['model']!=model or response['done'] is not True or response['done_reason']!='stop'
                        or sha256(row['raw_reply'].encode()).hexdigest()!=row['raw_reply_sha256']
                        or graph.validate(row['raw_reply'],case['payload'])!=row['answer']
                        or graph.evaluate(row['answer'],case['payload'])!=row['resolved']):
                    raise ValueError('condition_bound_record_changed')
                row['screen']=screen(row['answer'],row['resolved'],case)
            elif row['mode']!='unavailable' or row['answer'] is not None or row['resolved'] is not None or not row['failure_code']:
                raise ValueError('condition_failed_record_changed')
            row.update(name=case['name'],origin=case['origin'],raw_record_sha256=sha256(path.read_bytes()).hexdigest())
            rows.append(row)
        bound=[r for r in rows if r['mode']=='bound_graph']
        passed=[r for r in bound if all(r['screen'][key] for key in ('routing_exact','all_atom_values_exact','state_exact'))]
        arms.append({'model':model,'planned':18,'recorded':len(rows),'attempts':sum(r['attempts'] for r in rows),
            'bound_graphs':len(bound),'routing_exact':sum(r['screen']['routing_exact'] for r in bound),
            'all_atoms_and_states_exact_cases':len(passed),'state_exact':sum(r['screen']['state_exact'] for r in bound),
            'active_atom_errors':sum(len(r['screen']['active_rule_atom_errors']) for r in bound),
            'active_atom_denominator_bound_only':sum(r['screen']['active_atom_denominator'] for r in bound),
            'technical_failures':dict(Counter(r['failure_code'] for r in rows if r['mode']!='bound_graph')),
            'median_seconds':statistics.median([r['elapsed_seconds'] for r in rows]) if rows else None,
            'research_gate_met':len(rows)==18 and len(passed)==18,'rows':rows})
    return {'version':plan['version'],'plan_sha256':plan['plan_sha256'],'scope':plan['scope'],'arms':arms,
            'legal_validation':False,'semantic_validation':False,'production_changed':False,'automatic_promotion':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','run','report'));parser.add_argument('folder',type=Path)
    parser.add_argument('--model');parser.add_argument('--output',type=Path);args=parser.parse_args()
    if args.command=='prepare':
        result=prepare(args.folder);print(json.dumps({'plan_sha256':result['plan_sha256'],'cases':18,'planned_calls':36}))
    elif args.command=='run':run(args.folder,args.model)
    else:
        if not args.output:parser.error('--output required')
        result=report(args.folder);write(args.output,result)
        print(json.dumps([{k:v for k,v in a.items() if k!='rows'} for a in result['arms']],ensure_ascii=True))
