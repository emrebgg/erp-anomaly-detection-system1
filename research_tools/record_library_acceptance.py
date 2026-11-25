"""Archive compact, hash-bound evidence from a completed real browser run."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil

from procurement_desktop.dataset_library.registry import digest


def archive(source, destination):
    accepted = json.loads((source/'acceptance.json').read_text(encoding='utf-8'))
    if accepted['errors'] or accepted['external'] or accepted['user_records_created']:
        raise ValueError('Browser acceptance contains errors or changed user records.')
    summaries = []
    for item in accepted['datasets']:
        identity = item['dataset_id']
        path = source/(identity+'-report.json')
        report = json.loads(path.read_text(encoding='utf-8'))['analysis']
        if digest({k:v for k,v in report.items() if k!='analysis_sha256'}) != report['analysis_sha256']:
            raise ValueError('Report hash mismatch: '+identity)
        if len(report['rows']) != report['counts']['cases']:
            raise ValueError('Missing source rows: '+identity)
        summaries.append({k:v for k,v in report.items() if k!='rows'} | {'export_sha256':sha256(path.read_bytes()).hexdigest()})
    destination.mkdir(parents=True,exist_ok=True)
    for call in accepted['model_calls']:
        filename=call['dataset']+'-model.json'
        receipt=json.loads((source/filename).read_text(encoding='utf-8'))
        if receipt['state']!='accepted' or not receipt.get('response') or not receipt.get('model_identity',{}).get('model_digest'):
            raise ValueError('No accepted actual model response: '+filename)
        if receipt['explanation_sha256']!=call['hash'] or digest({k:v for k,v in receipt.items() if k!='explanation_sha256'})!=call['hash']:
            raise ValueError('Model receipt hash mismatch: '+filename)
        summary=next(s for s in summaries if s['dataset_id']==call['dataset'])
        if summary['analysis_sha256']!=receipt['analysis_sha256']:
            raise ValueError('Model is attached to another analysis: '+filename)
        shutil.copy2(source/filename,destination/filename)
    shutil.copy2(source/'acceptance.json',destination/'acceptance.json')
    (destination/'analyses.json').write_text(json.dumps(summaries,ensure_ascii=False,indent=2),encoding='utf-8')
    return {'packets':len(summaries),'actual_model_calls':len(accepted['model_calls'])}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('source',type=Path);parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    print(json.dumps(archive(args.source,args.destination)))
