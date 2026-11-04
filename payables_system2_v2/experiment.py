"""Immutable evidence preparation, free inference, evaluation and local publication."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
import json
from pathlib import Path
import re

from payables_system2.adapter import Population,sample_population
from payables_system2.pipeline import sha,read,write,exclusive
from payables_system2.protocol import canonical,digest
from . import VERSION
from .client import Client,Settings,ProviderError
from .retrieval import Retriever
from .protocol import validate,INSTRUCTION,schema_for
from .metrics import evaluate_cases


def hashes():
    return {p.name:sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))}


def dependency_hashes():
    root=Path(__file__).resolve().parents[1]
    files=list((root/'payables_system2').glob('*.py'))+[root/'payables_model/evidence.py']
    return {p.relative_to(root).as_posix():sha(p) for p in sorted(files)}


def folder_for(root,run_id):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,70}',run_id):raise ValueError('Invalid run name')
    return Path(root).resolve()/'outputs'/VERSION/run_id


def old_ids(root):
    excluded=set()
    for p in (Path(root)/'outputs/payables_system2_v1').glob('*/sample.json'):
        excluded.update((r['cohort'],r['identity']) for r in read(p))
    return excluded


def evidence_for(population,retriever,row):
    folder=population.folders[row['cohort']]
    if row['source']=='synb2b':return retriever.syn(folder,row['identity'])
    routes={r['case_id']:r for r in read(folder/'routes.json')}
    return retriever.financial(folder,routes[row['identity']])


def prepare(root,run_id,role='record_holdout',size=100,seed=20261028):
    root=Path(root).resolve();folder=folder_for(root,run_id)
    if folder.exists():raise FileExistsError('Preserve previous runs; choose a new name')
    population=Population(root)
    excluded=old_ids(root)
    if role=='development':
        chosen=read(root/'outputs/system2_v2_dev_smoke_20261028/inputs.json')
        known=read(root/'outputs/payables_system2_v1/pilot-20261028-b/sample.json')
        ids={r['sample_id'] for r in chosen}
        rows=[r for r in known if r['sample_id'] in ids]
        cells=[];frame_records=len(rows)
    elif role=='record_holdout':
        for p in (root/'outputs'/VERSION).glob('*/plan.json'):
            if read(p).get('role') in ['development','record_holdout']:
                excluded.update((r['cohort'],r['identity']) for r in read(p.parent/'sample.json'))
        frame=population.rows.loc[[(r.cohort,r.identity) not in excluded for r in population.rows.itertuples()]]
        rows,cells=sample_population(frame,size,seed);frame_records=len(frame)
    else:raise ValueError('Unknown evaluation role')
    folder.mkdir(parents=True)
    write(folder/'sample.json',rows)
    retriever=Retriever()
    with (folder/'inputs.jsonl').open('x',encoding='utf-8') as handle:
        for i,row in enumerate(rows,1):
            bundle=evidence_for(population,retriever,row)
            handle.write(canonical({'sample_id':row['sample_id'],**bundle})+'\n')
            if i%10==0 or i==len(rows):print(f'V2 evidence {i}/{len(rows)}',flush=True)
    plan={'version':VERSION,'run_id':run_id,'role':role,'created_at':datetime.now(timezone.utc).isoformat(),
          'sample_size':len(rows),'sampling_seed':seed,'sampling_cells':cells,'sampling_frame_records':frame_records,
          'excluded_earlier_records':len(excluded),'record_disjoint_from_v1':role=='record_holdout',
          'new_world_test':False,'population_exact_llm':False,'synthetic':True,
          'baseline_prediction_lock':population.baseline_lock,'code_sha256':hashes(),'dependency_sha256':dependency_hashes(),
          'sample_sha256':sha(folder/'sample.json'),'inputs_sha256':sha(folder/'inputs.jsonl'),
          'instruction_sha256':digest(INSTRUCTION),
          'candidate_scope':{'recent_days':14,'relative_amount_difference_pct':3,'history_candidates_days':90},
          'fusion':'Keep ML alarms unless verified same-currency complete invoice-allocation counterevidence supports a payment_balance downgrade. Rescue only with routed, cited positive computed facts.',
          'limits':['Record holdout is from previously analyzed synthetic worlds; not a new-world or real-company test.',
                    'Weighted ratios estimate the remaining sampling frame; LLM did not process every population record.',
                    'Reference and arithmetic validation do not prove semantic explanation correctness or legal validity.',
                    'Prompt and retrieval are changed together; this run does not isolate either change alone.']}
    write(folder/'plan.json',plan)
    # Preserve exact sources to make development revisions inspectable.
    snapshot=folder/'code_snapshot';snapshot.mkdir()
    for p in Path(__file__).parent.glob('*.py'):(snapshot/p.name).write_bytes(p.read_bytes())
    return plan


def check(folder):
    plan=read(folder/'plan.json')
    if plan['code_sha256']!=hashes() or plan['dependency_sha256']!=dependency_hashes() or plan['sample_sha256']!=sha(folder/'sample.json') or plan['inputs_sha256']!=sha(folder/'inputs.jsonl'):
        raise ValueError('Frozen V2 code or evidence changed; prepare a new run')
    return plan


def variant(settings,arm):
    if arm not in ['blind','assisted']:raise ValueError('Unknown arm')
    return settings.provider+'-'+arm+'-'+digest(settings.public())[:10]


def inference_payload(bundle,row,arm):
    payload=dict(bundle['payload'])
    if arm=='assisted':
        payload['ml_hypothesis']={'predicted_class':row['baseline_class'],'score':row['score'],
            'threshold':row['threshold'],'alarm':row['baseline_alarm'],'status':'unverified_model_hypothesis_not_calibrated_fraud_probability'}
    return payload


def run(root,run_id,settings,arm='assisted'):
    folder=folder_for(root,run_id);plan=check(folder);name=variant(settings,arm);dest=folder/name;dest.mkdir(exist_ok=True)
    if (dest/'inference_lock.json').exists():raise FileExistsError('Inference already locked')
    bundles={b['sample_id']:b for b in map(json.loads,(folder/'inputs.jsonl').read_text(encoding='utf-8').splitlines())}
    rows={r['sample_id']:r for r in read(folder/'sample.json')}
    client=Client(settings)
    try:
        verified=client.verify_free()
        config={'settings':{**settings.public(),'parallel_requests':2 if settings.provider=='evren' else 1},
                'arm':arm,'provider_identity':verified,'plan_sha256':sha(folder/'plan.json')}
        if (dest/'provider.json').exists():
            if read(dest/'provider.json')!=config:raise ValueError('Provider identity changed on resume')
        else:write(dest/'provider.json',config)
        with exclusive(dest):
            path=dest/'responses.jsonl';existing={}
            if path.exists():
                for row in map(json.loads,path.read_text(encoding='utf-8').splitlines()):
                    if row['sample_id'] in existing:raise ValueError('Duplicate response')
                    existing[row['sample_id']]=row
            if not set(existing)<=set(rows):raise ValueError('Foreign response')
            def one(sid):
                result={'sample_id':sid,'status':'error','verdict':None}
                try:
                    payload=inference_payload(bundles[sid],rows[sid],arm)
                    answer=client.infer(payload);result.update(answer)
                    result['verdict']=validate(answer['text'],payload);result['status']='ok'
                except (ProviderError,ValueError,TypeError,KeyError,IndexError) as exc:
                    result['error_type']=type(exc).__name__
                    if isinstance(exc,ProviderError):result['error_code']=str(exc)
                    elif isinstance(exc,ValueError):result['validation_note']=str(exc).split('\n')[0][:200]
                return result
            with path.open('a',encoding='utf-8') as handle,ThreadPoolExecutor(max_workers=config['settings']['parallel_requests']) as pool:
                futures=[pool.submit(one,sid) for sid in rows if sid not in existing]
                for future in as_completed(futures):
                    answer=future.result();existing[answer['sample_id']]=answer;handle.write(canonical(answer)+'\n');handle.flush()
                    print(f'{settings.provider}/{arm}: {len(existing)}/{len(rows)}; {sum(r["status"]=="ok" for r in existing.values())} valid',flush=True)
            write(dest/'inference_lock.json',{'responses_sha256':sha(path),'provider_sha256':sha(dest/'provider.json'),
                'plan_sha256':sha(folder/'plan.json'),'records':len(existing),'valid_answers':sum(r['status']=='ok' for r in existing.values())})
        return dest
    finally:client.close()


def evaluate(root,run_id,settings,arm='assisted'):
    folder=folder_for(root,run_id);plan=check(folder);name=variant(settings,arm);dest=folder/name
    lock=read(dest/'inference_lock.json')
    for field,p in [('responses_sha256',dest/'responses.jsonl'),('provider_sha256',dest/'provider.json'),('plan_sha256',folder/'plan.json')]:
        if sha(p)!=lock[field]:raise ValueError('Inference lock differs')
    rows=read(folder/'sample.json')
    bundles={b['sample_id']:b for b in map(json.loads,(folder/'inputs.jsonl').read_text(encoding='utf-8').splitlines())}
    responses={r['sample_id']:r for r in map(json.loads,(dest/'responses.jsonl').read_text(encoding='utf-8').splitlines())}
    population=Population(root)
    if population.baseline_lock!=plan['baseline_prediction_lock']:raise ValueError('ML baseline differs')
    labels=population.labels()
    sources,cases=evaluate_cases(rows,bundles,responses,labels)
    config=read(dest/'provider.json')
    report={'version':VERSION,'id':run_id+'-'+name,'run_id':run_id,'variant':name,'role':plan['role'],
        'provider':settings.provider,'model':settings.model,'arm':arm,'sample_size':len(rows),'valid_answers':lock['valid_answers'],
        'status':'completed' if lock['valid_answers']==len(rows) else 'partial' if lock['valid_answers'] else 'failed',
        'synthetic':True,'new_world_test':False,'population_exact_llm':False,'sources':sources,
        'settings':config['settings'],'model_identity':config['provider_identity'],
        'record_disjoint_from_v1':plan['record_disjoint_from_v1'],'sampling_frame_records':plan['sampling_frame_records'],
        'sampling_cells':plan['sampling_cells'],'limits':plan['limits'],'semantic_validation':False,'legal_validation':False,
        'plan_sha256':sha(folder/'plan.json'),'inference_lock_sha256':sha(dest/'inference_lock.json'),
        'usage':{'input_tokens':sum((r.get('usage') or {}).get('input_tokens',(r.get('usage') or {}).get('prompt_tokens',0)) or 0 for r in responses.values()),
                 'output_tokens':sum((r.get('usage') or {}).get('output_tokens',(r.get('usage') or {}).get('completion_tokens',0)) or 0 for r in responses.values()),
                 'elapsed_seconds':sum(r.get('elapsed_seconds',0) for r in responses.values())}}
    write(dest/'evaluated_cases.json',cases);write(dest/'report.json',report)
    write(dest/'evaluation_lock.json',{'report_sha256':sha(dest/'report.json'),'cases_sha256':sha(dest/'evaluated_cases.json'),
          'inference_lock_sha256':sha(dest/'inference_lock.json')})
    return report


def publish(root,run_id,settings,arm='assisted'):
    folder=folder_for(root,run_id);check(folder);name=variant(settings,arm);dest=folder/name
    lock=read(dest/'evaluation_lock.json')
    if sha(dest/'report.json')!=lock['report_sha256'] or sha(dest/'evaluated_cases.json')!=lock['cases_sha256'] or sha(dest/'inference_lock.json')!=lock['inference_lock_sha256']:
        raise ValueError('Evaluated result changed')
    report=read(dest/'report.json');public=Path(root).resolve()/'docs/benchmarks'/VERSION;public.mkdir(parents=True,exist_ok=True)
    file=report['id']+'.json';write(public/file,report)
    entries=read(public/'index.json')['reports'] if (public/'index.json').exists() else []
    entries=[entry for entry in entries if entry['id']!=report['id']]
    entries.append({'id':report['id'],'file':file,'sha256':sha(public/file),'run_id':run_id,'variant':name,'cases_sha256':lock['cases_sha256']})
    temporary=public/'index.tmp';temporary.write_text(canonical({'version':VERSION,'reports':entries})+'\n',encoding='utf-8');temporary.replace(public/'index.json')
    return public/file


def main():
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['prepare','run','evaluate','publish','probe'])
    p.add_argument('--root',default='.');p.add_argument('--run-id',default='v2-holdout-20261028')
    p.add_argument('--role',choices=['development','record_holdout'],default='record_holdout');p.add_argument('--size',type=int,default=100)
    p.add_argument('--seed',type=int,default=20261028);p.add_argument('--provider',choices=['ollama','evren'],default='ollama')
    p.add_argument('--model');p.add_argument('--key-file');p.add_argument('--arm',choices=['blind','assisted'],default='assisted')
    args=p.parse_args();model=args.model or ('qwen3.5:9b-q8_0' if args.provider=='ollama' else 'deepseek-v4.1-flash')
    settings=Settings(args.provider,model,args.key_file,1800)
    if args.phase=='prepare':print(canonical(prepare(args.root,args.run_id,args.role,args.size,args.seed)))
    elif args.phase=='probe':
        c=Client(settings)
        try:print(canonical(c.verify_free()))
        finally:c.close()
    elif args.phase=='run':print(run(args.root,args.run_id,settings,args.arm))
    elif args.phase=='evaluate':
        r=evaluate(args.root,args.run_id,settings,args.arm);print(canonical({'status':r['status'],'valid_answers':r['valid_answers'],'sources':{s:d['sample'] for s,d in r['sources'].items()}}))
    else:print(publish(args.root,args.run_id,settings,args.arm))


if __name__=='__main__':main()
