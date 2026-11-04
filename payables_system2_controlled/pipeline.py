"""Frozen factorial inputs, crash-resumable journals, and evaluation after both providers lock."""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
from pathlib import Path
import argparse
import json
import random
import re
import os
from uuid import uuid4

from payables_system2.adapter import Population,sample_population
from payables_system2.pipeline import read,write,sha
from payables_system2.protocol import canonical,digest
from payables_system2_v2.experiment import evidence_for
from payables_system2_v2.retrieval import Retriever
from payables_system2_v3.protocol import validate
from payables_system2_v3.templates import fallback_verdict
from . import VERSION
from .conditions import ARMS,PROMPTS,payload_for
from .client import Client,Settings,BaseClient,ProviderError
from .metrics import evaluate_rows

PROVIDERS=('ollama','evren')
DEFAULT_MODELS={'ollama':'qwen3.5:9b-q8_0','evren':'deepseek-v4.1-flash'}


def code_hashes():
    root=Path(__file__).resolve().parents[1]
    return {p.relative_to(root).as_posix():sha(p) for folder in
        ['payables_model','payables_model_v2','payables_model_v3','finrca_benchmark',
         'payables_system2','payables_system2_v2','payables_system2_v3','payables_system2_controlled']
        for p in sorted((root/folder).glob('*.py'))}


def folder_for(root,run_id):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,69}',run_id):raise ValueError('Invalid run ID')
    return Path(root).resolve()/'outputs'/VERSION/run_id


def excluded_records(root):
    root=Path(root);excluded=set()
    for family in ['payables_system2_v1','payables_system2_v2',VERSION]:
        for file in (root/'outputs'/family).glob('*/sample.json'):
            excluded.update((r['cohort'],str(r['identity'])) for r in read(file))
    for family in ['payables_system2_v1','payables_system2_v2','payables_system2_v3',VERSION]:
        for file in (root/'outputs'/family/'interactive').glob('*.json'):
            value=read(file);sample=value.get('result',value).get('sample',{})
            if sample.get('cohort') and sample.get('identity'):
                excluded.add((sample['cohort'],str(sample['identity'])))
    return excluded


@contextmanager
def process_lock(folder):
    """OS releases the byte lock on process death; no stale PID deletion or process killing."""
    path=Path(folder)/'.inference.lock'
    with path.open('a+b') as handle:
        handle.seek(0,2)
        if handle.tell()==0:handle.write(b'0');handle.flush()
        handle.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:raise RuntimeError('This provider already has a running worker') from exc
        try:yield
        finally:
            handle.seek(0)
            if os.name=='nt':msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(handle,fcntl.LOCK_UN)


def journal(path,expected):
    """Recover only an interrupted final fragment, preserving it before truncation."""
    path=Path(path);found={}
    if not path.exists():return found
    raw=path.read_bytes();offset=0
    lines=raw.splitlines(keepends=True)
    for index,line in enumerate(lines):
        try:row=json.loads(line.decode('utf-8'))
        except (ValueError,UnicodeError):
            if index==len(lines)-1 and not line.endswith(b'\n'):
                archive=path.with_name('interrupted-tail-'+uuid4().hex+'.bin');archive.write_bytes(raw[offset:])
                with path.open('r+b') as handle:handle.truncate(offset)
                break
            raise ValueError('Malformed completed journal entry')
        key=(row['sample_id'],row['arm'])
        if key not in expected or key in found:raise ValueError('Foreign or duplicate journal entry')
        found[key]=row;offset+=len(line)
    else:
        if raw and not raw.endswith(b'\n'):
            with path.open('ab') as handle:handle.write(b'\n')
    return found


def prepare(root,run_id,size=30,seed=202610283):
    root=Path(root).resolve();folder=folder_for(root,run_id)
    if folder.exists():raise FileExistsError('Use a new run ID; previous inputs are preserved')
    population=Population(root);excluded=excluded_records(root)
    frame=population.rows.loc[[(r.cohort,r.identity) not in excluded for r in population.rows.itertuples()]]
    rows,cells=sample_population(frame,size,seed)
    folder.mkdir(parents=True);write(folder/'sample.json',rows)
    retriever=Retriever();bundles=[];inputs=[]
    for row in rows:
        bundle=evidence_for(population,retriever,row);bundles.append({'sample_id':row['sample_id'],**bundle})
        for arm in ARMS:
            inputs.append({'sample_id':row['sample_id'],'arm':arm,'payload':payload_for(bundle,row,arm)})
        # K0 is a separate non-LLM baseline, not a successful model generation.
        validate(canonical(fallback_verdict(bundle['payload'])),bundle['payload'])
    write(folder/'bundles.json',bundles);write(folder/'inputs.json',inputs)
    jobs=[{'sample_id':r['sample_id'],'arm':arm} for r in rows for arm in ARMS]
    random.Random(seed).shuffle(jobs);write(folder/'jobs.json',jobs)
    plan={'version':VERSION,'run_id':run_id,'created_at':datetime.now(timezone.utc).isoformat(),
        'role':'record_disjoint_exploratory_controlled_test_in_known_synthetic_worlds',
        'records':len(rows),'jobs_per_provider':len(jobs),'providers':list(PROVIDERS),'arms':ARMS,
        'seed':seed,'sampling_cells':cells,'sampling_frame_records':len(frame),'excluded_prior_records':len(excluded),
        'new_world_test':False,'real_company_test':False,'population_exact_llm':False,'semantic_validation':False,
        'baseline_prediction_lock':population.baseline_lock,'code_sha256':code_hashes(),
        'evaluator_files_sha256':{cohort:sha(path/'evaluation_labels.csv') for cohort,path in population.folders.items()},
        'files_sha256':{name:sha(folder/name) for name in ['sample.json','bundles.json','inputs.json','jobs.json']},
        'prompts_sha256':{name:digest(value) for name,value in PROMPTS.items()},
        'decoding':{'temperature':0,'seed':2209,'thinking':False,'local_context_tokens':16384,'max_output_tokens':1800,
                    'maximum_attempts':2,'parallel_requests':{'ollama':1,'evren':4},'timeout_seconds':120},
        'shared_controls':['V3 structured/literal validator','same repair instruction','same decoding and budgets',
                           'same ML hypothesis','source-only fixed method cards','same sampled records and sampling weights'],
        'comparisons':{'prompt':'v2_full vs v3_full; identical evidence and validator',
                       'evidence':'v3_primary vs v3_full; identical instruction, different evidence scope'},
        'fusion':'Existing V2 evidence gate, alarm-preserving rescue_only; exact arm evidence only; not production promotion',
        'limitations':['Prior synthetic worlds were already analyzed; this is not new-world validation.',
            'Primary control excludes all computed facts and linked search counts; it cannot satisfy fact-gated rescue.',
            'Hybrid differences therefore also reflect availability of evidence required by the fixed fusion gate.',
            'Few examples per stratum; weighted ratios are exploratory estimates with no significance claim.',
            'Source-linked literal checks do not establish semantic correctness.'],
        'promotion_rule':{'automatic':False,'exploratory_utility_target':{'maximum_precision_loss':.02,'minimum_recall_gain':.05}}}
    write(folder/'plan.json',plan)
    write(folder/'freeze.json',{'plan_sha256':sha(folder/'plan.json')})
    snapshot=folder/'code_snapshot'
    for relative in plan['code_sha256']:
        dest=snapshot/relative;dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((Path(__file__).resolve().parents[1]/relative).read_bytes())
    return plan


def check(folder):
    plan=read(Path(folder)/'plan.json')
    if read(Path(folder)/'freeze.json')['plan_sha256']!=sha(Path(folder)/'plan.json'):
        raise ValueError('Frozen experiment plan changed')
    if plan['code_sha256']!=code_hashes():raise ValueError('Frozen code changed; prepare another experiment')
    for name,value in plan['files_sha256'].items():
        if sha(Path(folder)/name)!=value:raise ValueError('Frozen experiment input changed')
    return plan


def settings_for(provider):
    if provider not in PROVIDERS:raise ValueError('Unknown provider')
    key=os.environ.get('SYSTEM2_KEY_FILE') or str(Path.home()/'Desktop/evrenkey.txt')
    return Settings(provider,DEFAULT_MODELS[provider],key if provider=='evren' else None,1800)


def run(root,run_id,provider):
    folder=folder_for(root,run_id);plan=check(folder);settings=settings_for(provider)
    dest=folder/provider;dest.mkdir(exist_ok=True)
    with process_lock(dest):
        if (dest/'inference_lock.json').exists():
            verify_provider(folder,provider);return dest
        inputs={(x['sample_id'],x['arm']):x['payload'] for x in read(folder/'inputs.json')}
        expected=set(inputs);answers=journal(dest/'responses.jsonl',expected)
        if set(answers)==expected:
            config=read(dest/'provider.json')
            if config['plan_sha256']!=sha(folder/'plan.json'):raise ValueError('Saved provider plan differs')
            write(dest/'inference_lock.json',{'records':len(answers),'responses_sha256':sha(dest/'responses.jsonl'),
                'provider_sha256':sha(dest/'provider.json'),'plan_sha256':sha(folder/'plan.json')})
            return dest
        probe=BaseClient(settings)
        try:identity=probe.verify_free()
        finally:probe.close()
        config={'settings':{**settings.public(),'parallel_requests':plan['decoding']['parallel_requests'][provider]},
                'provider_identity':identity,'plan_sha256':sha(folder/'plan.json')}
        if (dest/'provider.json').exists():
            if read(dest/'provider.json')!=config:raise ValueError('Provider changed during interrupted run')
        else:write(dest/'provider.json',config)
        write(dest/('resume-'+uuid4().hex+'.json'),{'at':datetime.now(timezone.utc).isoformat(),'completed_before_resume':len(answers)})
        def one(job):
            sid,arm=job['sample_id'],job['arm'];client=None
            try:
                client=Client(settings,identity);answer=client.infer(inputs[(sid,arm)],arm)
            except (ProviderError,OSError) as exc:
                answer={'status':'template_fallback','verdict':fallback_verdict(inputs[(sid,arm)]),
                    'audit':{'passed':False,'errors':[{'code':type(exc).__name__}],'semantic_validation':False},
                    'attempts':[],'usage':{},'elapsed_seconds':0}
            finally:
                if client:client.close()
            return {'sample_id':sid,'arm':arm,**answer}
        jobs=[j for j in read(folder/'jobs.json') if (j['sample_id'],j['arm']) not in answers]
        with (dest/'responses.jsonl').open('a',encoding='utf-8') as handle,ThreadPoolExecutor(
                max_workers=config['settings']['parallel_requests']) as pool:
            for future in as_completed([pool.submit(one,job) for job in jobs]):
                answer=future.result();answers[(answer['sample_id'],answer['arm'])]=answer
                handle.write(canonical(answer)+'\n');handle.flush()
                print(provider,len(answers),'/',len(expected),sum(a['status']=='validated_llm' for a in answers.values()),'validated',flush=True)
        if set(answers)!=expected:raise ValueError('Incomplete provider journal')
        write(dest/'inference_lock.json',{'records':len(answers),'responses_sha256':sha(dest/'responses.jsonl'),
              'provider_sha256':sha(dest/'provider.json'),'plan_sha256':sha(folder/'plan.json')})
    return dest


def verify_provider(folder,provider):
    folder=Path(folder);dest=folder/provider;lock=read(dest/'inference_lock.json')
    for key,file in [('responses_sha256',dest/'responses.jsonl'),('provider_sha256',dest/'provider.json'),
                     ('plan_sha256',folder/'plan.json')]:
        if lock[key]!=sha(file):raise ValueError('Provider inference lock changed')
    expected={(x['sample_id'],x['arm']) for x in read(folder/'inputs.json')}
    answers={}
    for row in map(json.loads,(dest/'responses.jsonl').read_text(encoding='utf-8').splitlines()):
        key=row['sample_id'],row['arm']
        if key in answers or key not in expected:raise ValueError('Foreign or duplicate locked response')
        answers[key]=row
    if set(answers)!=expected or lock['records']!=len(expected):raise ValueError('Incomplete locked provider')
    return answers


def evaluate(root,run_id):
    folder=folder_for(root,run_id);plan=check(folder)
    # Both providers must finish before ANY evaluator label is read.
    providers={provider:verify_provider(folder,provider) for provider in plan['providers']}
    if (folder/'evaluation_lock.json').exists():
        lock=read(folder/'evaluation_lock.json')
        for name,value in lock['artifacts'].items():
            if sha(folder/name)!=value:raise ValueError('Evaluated artifacts changed')
        return {p:read(folder/p/'report.json') for p in plan['providers']}
    rows=read(folder/'sample.json')
    bundles={b['sample_id']:b for b in read(folder/'bundles.json')}
    inputs={(x['sample_id'],x['arm']):x['payload'] for x in read(folder/'inputs.json')}
    population=Population(root)
    if population.baseline_lock!=plan['baseline_prediction_lock']:raise ValueError('Baseline ML changed')
    for cohort,expected in plan['evaluator_files_sha256'].items():
        if sha(population.folders[cohort]/'evaluation_labels.csv')!=expected:raise ValueError('Evaluator file changed')
    labels=population.labels();reports={};artifacts={}
    for provider,answers in providers.items():
        sources,cases=evaluate_rows(rows,bundles,inputs,answers,labels)
        report={'version':VERSION,'id':run_id+'-'+provider,'run_id':run_id,'provider':provider,
            'model':DEFAULT_MODELS[provider],'records':len(rows),'arms':ARMS,'sources':sources,
            'role':plan['role'],'new_world_test':False,'population_exact_llm':False,'semantic_validation':False,
            'classification_promoted':False,'comparisons':plan['comparisons'],'limitations':plan['limitations'],
            'sampling_cells':plan['sampling_cells'],'sampling_frame_records':plan['sampling_frame_records'],
            'plan_sha256':sha(folder/'plan.json'),
            'usage':{'input_tokens':sum((a.get('usage') or {}).get('input_tokens',0) for a in answers.values()),
                     'output_tokens':sum((a.get('usage') or {}).get('output_tokens',0) for a in answers.values())}}
        for name,value in [('report.json',report),('cases.json',cases)]:
            path=folder/provider/name
            if path.exists():
                if read(path)!=value:raise ValueError('Interrupted evaluation artifact differs')
            else:write(path,value)
        reports[provider]=report
        for name in ['report.json','cases.json','inference_lock.json']:artifacts[provider+'/'+name]=sha(folder/provider/name)
    write(folder/'evaluation_lock.json',{'artifacts':artifacts,'plan_sha256':sha(folder/'plan.json')})
    return reports


def publish(root,run_id):
    folder=folder_for(root,run_id);check(folder);lock=read(folder/'evaluation_lock.json')
    for name,value in lock['artifacts'].items():
        if sha(folder/name)!=value:raise ValueError('Evaluated artifacts changed')
    public=Path(root).resolve()/'docs/benchmarks'/VERSION;public.mkdir(parents=True,exist_ok=True)
    index=read(public/'index.json') if (public/'index.json').exists() else {'version':VERSION,'reports':[]}
    for provider in PROVIDERS:
        report=read(folder/provider/'report.json');name=report['id']+'.json';path=public/name
        if path.exists():
            if sha(path)!=sha(folder/provider/'report.json'):raise ValueError('Published report already differs')
        else:path.write_bytes((folder/provider/'report.json').read_bytes())
        index['reports']=[e for e in index['reports'] if e['id']!=report['id']]
        index['reports'].append({'id':report['id'],'run_id':run_id,'provider':provider,'file':name,
            'sha256':sha(path),'cases_sha256':sha(folder/provider/'cases.json')})
    temp=public/('index-'+uuid4().hex+'.tmp');temp.write_text(canonical(index)+'\n',encoding='utf-8');temp.replace(public/'index.json')
    return public


def main():
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['prepare','run','evaluate','publish'])
    p.add_argument('--root',default='.');p.add_argument('--run-id',default='controlled-20261028-a')
    p.add_argument('--size',type=int,default=30);p.add_argument('--seed',type=int,default=202610283)
    p.add_argument('--provider',choices=PROVIDERS,default='ollama');a=p.parse_args()
    if a.phase=='prepare':
        x=prepare(a.root,a.run_id,a.size,a.seed);print(canonical({'run_id':a.run_id,'records':x['records'],'jobs_per_provider':x['jobs_per_provider']}))
    elif a.phase=='run':print(run(a.root,a.run_id,a.provider))
    elif a.phase=='evaluate':
        reports=evaluate(a.root,a.run_id);print(canonical({p:{s:{arm:r['sample']['hybrid'] for arm,r in x['arms'].items()} for s,x in report['sources'].items()} for p,report in reports.items()}))
    else:print(publish(a.root,a.run_id))


if __name__=='__main__':main()
