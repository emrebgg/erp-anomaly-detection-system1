"""Separate development inspection from final evaluation of the pinned corpus."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import threading

from procurement_desktop.dataset_library import analysis,registry
from procurement_desktop.dataset_library.learning import fit_select


def run(folder,index_path,output,evaluate=False):
    catalog=json.loads(index_path.read_text(encoding='utf-8'))
    output.mkdir(parents=True,exist_ok=True)
    entries=[e for e in catalog['datasets'] if e.get('learning',{}).get('enabled')]
    def load(entry,labels=False):
        field='labels_file' if labels else 'input_file'
        raw=(folder/entry[field]).read_bytes()
        assert sha256(raw).hexdigest()==entry['labels_sha256' if labels else 'input_sha256']
        return json.loads(gzip.decompress(raw))
    summaries=[]
    for entry in entries:
        cases=load(entry)['cases'];labels=load(entry,True);splits=analysis.group_split(cases,entry)
        if evaluate:
            original=registry.load
            registry.load=lambda e,labels=False:load(e,labels)
            try:report=analysis.run(entry,lambda *a:None,threading.Event())
            finally:registry.load=original
            (output/(entry['id']+'-analysis.json')).write_text(json.dumps(report,ensure_ascii=False),encoding='utf-8')
            summary={k:v for k,v in report.items() if k!='rows'}
            print(entry['id'],json.dumps(summary['evaluation']),flush=True)
        else:
            development={cases[i]['id']:labels[cases[i]['id']] for s in ('train','calibration') for i in splits[s] if labels.get(cases[i]['id']) is not None}
            selected,_=fit_select(cases,entry,{**splits,'evaluation':[]},development,threading.Event())
            summary={'dataset_id':entry['id'],'model':analysis.wire(selected),'evaluation_inspected':False,
                     'input_sha256':entry['input_sha256']}
            print(entry['id'],selected['state'],selected.get('method'),selected.get('selection'),flush=True)
        summaries.append(summary)
    (output/'summary.json').write_text(json.dumps(summaries,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--folder',type=Path,required=True)
    parser.add_argument('--index',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--evaluate',action='store_true')
    args=parser.parse_args();run(args.folder,args.index,args.output,args.evaluate)
