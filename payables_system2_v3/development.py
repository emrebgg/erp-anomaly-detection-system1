"""Known-case smoke checks and post-hoc mechanical audits; no new detection P/R claim."""
import argparse
import json
from pathlib import Path
import hashlib
from datetime import datetime,timezone

from payables_system2.pipeline import read,write,sha
from payables_system2_v2.experiment import inference_payload,check as check_v2
from .client import Client,Settings,ProviderError
from .protocol import fingerprint,validate,audit_verdict
from .templates import fallback_verdict


def prepare(root,run_id):
    if not run_id.replace('-','').replace('_','').isalnum():raise ValueError('Invalid run ID')
    root=Path(root).resolve();folder=root/'outputs/payables_system2_v3'/run_id
    if folder.exists():raise FileExistsError('Preserve earlier runs; use a new ID')
    previous=root/'outputs/payables_system2_v2/v2-dev-20261028-c'
    check_v2(previous)
    wanted={'05070bb6e91faaa6717d357a','05989be6909ff97d28d83acd','236dd81483c5dcb5b4e2ef31'}
    rows={r['sample_id']:r for r in read(previous/'sample.json')}
    bundles=[json.loads(l) for l in (previous/'inputs.jsonl').read_text(encoding='utf-8').splitlines()]
    inputs=[{'sample_id':b['sample_id'],'payload':inference_payload(b,rows[b['sample_id']],'assisted')}
            for b in bundles if b['sample_id'] in wanted]
    if len(inputs)!=3:raise ValueError('Known development cases missing')
    folder.mkdir(parents=True);write(folder/'inputs.json',inputs)
    write(folder/'plan.json',{'role':'known_development_cases_not_holdout','new_world_test':False,
        'created_at':datetime.now(timezone.utc).isoformat(),'records':3,'protocol':fingerprint(),
        'inputs_sha256':sha(folder/'inputs.json'),'parent_inputs_sha256':sha(previous/'inputs.jsonl'),
        'classes_and_evaluator_labels_not_loaded':True,'detection_precision_recall_claim':False})
    snapshot=folder/'code_snapshot';snapshot.mkdir()
    for file in Path(__file__).parent.glob('*.py'):(snapshot/file.name).write_bytes(file.read_bytes())
    return folder


def run(root,run_id,provider):
    folder=Path(root).resolve()/'outputs/payables_system2_v3'/run_id
    plan=read(folder/'plan.json')
    if plan['protocol']!=fingerprint() or plan['inputs_sha256']!=sha(folder/'inputs.json'):raise ValueError('Frozen V3 protocol changed')
    model='qwen3.5:9b-q8_0' if provider=='ollama' else 'deepseek-v4.1-flash'
    settings=Settings(provider,model,str(Path.home()/'Desktop/evrenkey.txt') if provider=='evren' else None,1800)
    dest=folder/provider;dest.mkdir()
    client=Client(settings)
    try:
        identity=client.verify_free();write(dest/'provider.json',{'identity':identity,'settings':settings.public()})
        with (dest/'responses.jsonl').open('x',encoding='utf-8') as handle:
            for row in read(folder/'inputs.json'):
                answer=client.infer(row['payload'])
                handle.write(json.dumps({'sample_id':row['sample_id'],**answer},ensure_ascii=False)+'\n');handle.flush()
                print(provider,row['sample_id'],answer['status'],len(answer['attempts']),flush=True)
        write(dest/'inference_lock.json',{'responses_sha256':sha(dest/'responses.jsonl'),'protocol':fingerprint(),'records':3})
    finally:client.close()


def replay(root,run_id='v3-replay-20261028'):
    root=Path(root).resolve();source=root/'outputs/payables_system2_v2/v2-holdout-20261028-a'
    check_v2(source)
    bundles={x['sample_id']:x for x in map(json.loads,(source/'inputs.jsonl').read_text(encoding='utf-8').splitlines())}
    results={}
    template_pass=0
    for bundle in bundles.values():
        validate(json.dumps(fallback_verdict(bundle['payload'])),bundle['payload']);template_pass+=1
    for provider in ['ollama','evren']:
        dest=next(source.glob(provider+'-assisted-*'))
        lock=read(dest/'inference_lock.json')
        if lock['responses_sha256']!=sha(dest/'responses.jsonl'):raise ValueError('Frozen responses changed')
        rows=[json.loads(l) for l in (dest/'responses.jsonl').read_text(encoding='utf-8').splitlines()]
        checks=[];errors={}
        for row in rows:
            if row['status']!='ok':continue
            payload=bundles[row['sample_id']]['payload'];audit=audit_verdict(row['verdict'],payload)
            checks.append({'sample_id':row['sample_id'],**audit})
            for item in audit['errors']:errors[item['code']]=errors.get(item['code'],0)+1
        results[provider]={'original_records':len(rows),'original_structural_pass':len(checks),
            'additional_mechanical_pass':sum(x['passed'] for x in checks),'original_technical_failures':len(rows)-len(checks),
            'error_counts':errors,'cases':checks}
    folder=root/'outputs/payables_system2_v3'/run_id;folder.mkdir(parents=True,exist_ok=False)
    report={'role':'posthoc_replay_of_seen_records','protocol':fingerprint(),'records':len(bundles),
        'template_contract_pass':template_pass,'providers':results,'new_model_calls':0,
        'semantic_validation':False,'detection_precision_recall_claim':False}
    write(folder/'report.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='providers'}))
    print(json.dumps({p:{k:v for k,v in x.items() if k!='cases'} for p,x in results.items()}))
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['prepare','run','replay']);p.add_argument('--root',default='.')
    p.add_argument('--run-id',default='v3-dev-20261028-a');p.add_argument('--provider',choices=['ollama','evren'],default='ollama')
    args=p.parse_args()
    if args.phase=='prepare':print(prepare(args.root,args.run_id))
    elif args.phase=='run':run(args.root,args.run_id,args.provider)
    else:replay(args.root,args.run_id)


if __name__=='__main__':main()
