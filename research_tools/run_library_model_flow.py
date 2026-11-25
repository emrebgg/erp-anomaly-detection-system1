"""Execute selected-case real local drafts; never write saved user reviews."""
import argparse
import json
from pathlib import Path
import time
from urllib.parse import urlparse

import requests

from procurement_desktop.dataset_library.registry import digest


def run(base,storage,output):
    parsed=urlparse(base)
    if parsed.scheme!='http' or parsed.hostname not in ('localhost','127.0.0.1'):
        raise ValueError('Only the explicitly selected local application is allowed')
    if output.exists():raise ValueError('Choose a fresh output directory')
    output.mkdir(parents=True)
    session=requests.Session();session.trust_env=False
    def get(path):
        response=session.get(base+path,timeout=30);response.raise_for_status();return response.json()
    health=get('/api/operator/health')
    if Path(health['storage_path']).resolve()!=storage.resolve():raise ValueError('Wrong application data folder')
    before=get('/api/operator/cases')['total']
    catalog=get('/api/operator/dataset-library');identity=catalog['current_run_id']
    if not identity:raise ValueError('Start a real analysis first')
    deadline=time.monotonic()+1000
    while True:
        job=get('/api/operator/dataset-library/runs/'+identity)
        if job['status']!='running':break
        if time.monotonic()>deadline:raise TimeoutError('Actual analysis did not complete')
        time.sleep(1)
    if job['status']!='completed':raise ValueError('Actual analysis failed: '+str(job.get('error')))
    summaries=[];calls=[]
    for summary in job['datasets']:
        dataset=summary['dataset_id'];prefix=f'/api/operator/dataset-library/runs/{identity}/datasets/{dataset}'
        exported=get(prefix+'/export');report=exported['analysis']
        if digest({k:v for k,v in report.items() if k!='analysis_sha256'})!=report['analysis_sha256']:
            raise ValueError('Actual report hash mismatch')
        (output/(dataset+'-report.json')).write_text(json.dumps(exported,ensure_ascii=False,indent=2),encoding='utf-8')
        summaries.append({k:v for k,v in report.items() if k!='rows'})
        rows=[r for r in report['rows'] if r['status']=='review_candidate']
        if not rows:continue
        selected=[('first',rows[0])]
        if dataset=='eu_cartels':
            for row in rows:
                if not any(f['origin']=='machine_learning' for f in row['findings']):continue
                detail=get(prefix+'/case?case_id='+row['case_id'])
                if detail['rag']['state']=='conditional_context':
                    if row['case_id']!=rows[0]['case_id']:selected.append(('real-ml-law',row))
                    break
        for suffix,row in selected:
            response=session.post(base+prefix+'/explain',json={'case_id':row['case_id'],
                'analysis_sha256':report['analysis_sha256']},headers={'Origin':base},timeout=300)
            response.raise_for_status();receipt=response.json()
            filename=dataset+'-'+suffix+'-model.json'
            (output/filename).write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
            if receipt['state']!='accepted':raise ValueError(dataset+': '+str(receipt.get('failure_code')))
            if not receipt.get('response') or not receipt.get('model_identity',{}).get('model_digest'):
                raise ValueError('Missing actual provider response')
            if receipt['analysis_sha256']!=report['analysis_sha256'] or digest({k:v for k,v in receipt.items() if k!='explanation_sha256'})!=receipt['explanation_sha256']:
                raise ValueError('Explanation provenance mismatch')
            raw=json.loads(receipt['response']['message']['content'])['drafts']
            for draft in receipt['draft']:
                if draft['text']!=next(d['reasoning'] for d in raw if d['finding_id']==draft['finding_id']):
                    raise ValueError('Rendered prose is not the actual model response')
                if receipt['quantitative_restatement_allowed'] is False and any(c.isdecimal() for field in ('text','legal_context','missing_information') for c in draft[field]):
                    raise ValueError('Budget model rewrote a quantity')
            calls.append({'dataset':dataset,'case_id':row['case_id'],'file':filename,
                'explanation_sha256':receipt['explanation_sha256'],'generation_method':receipt['generation_method'],
                'actual_post_attempts':receipt['attempt_count'],
                'quantitative_restatement_allowed':receipt['quantitative_restatement_allowed']})
            print('Actual written model:',dataset,suffix,flush=True)
    if get('/api/operator/cases')['total']!=before:raise ValueError('Saved review count changed')
    result={'run_id':identity,'status':'completed','transport':'actual_local_application_http_api',
        'datasets':summaries,'model_calls':calls,'saved_review_count_before':before,'saved_review_count_after':before,
        'legal_validation':False,'semantic_validation':False,'browser_checks':'separately recorded by browser acceptance'}
    (output/'model-flow.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return {'datasets':len(summaries),'accepted_selected_case_drafts':len(calls),
        'actual_model_post_attempts':sum(c['actual_post_attempts'] for c in calls),'run_id':identity}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--base',required=True);parser.add_argument('--storage',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(run(args.base.rstrip('/'),args.storage,args.output)))
