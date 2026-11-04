"""Predeclared controlled cases; acceptance labels are NOT expert legal labels."""
from copy import deepcopy
from datetime import date,timedelta
from hashlib import sha256
import json
from pathlib import Path
import argparse
from procurement_tender.examples import example
from procurement_tender.core import assemble,validate_review
from procurement_tender.sources import verify

OUT=Path(__file__).resolve().parents[1]/'docs/research/2026-11-02/tender-controls-v1'
ORACLE={5:{-1:'review_candidate',0:'review_candidate',1:'review_candidate',4:'review_candidate',5:'insufficient_evidence',6:'no_signal',9:'no_signal',10:'no_signal',11:'no_signal',15:'no_signal'},
        10:{-1:'review_candidate',0:'review_candidate',1:'review_candidate',4:'review_candidate',5:'review_candidate',6:'review_candidate',9:'review_candidate',10:'insufficient_evidence',11:'no_signal',15:'no_signal'}}


def save(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(path):return sha256(path.read_bytes()).hexdigest()


def cases():
    rows=[]
    for method,minimum in [('open',10),('restricted',10),('negotiated_other',10),('negotiated_21b',5),('negotiated_21c',5)]:
        for elapsed,expected in ORACLE[minimum].items():
            for complete in (True,False):
                data=example();t=data['tenders'][0];t.update(procedure=method,notifications_complete=complete,
                    contract_date=str(date(2026,10,5)+timedelta(days=elapsed)))
                for n in t['notices']:n['notice_date']='2026-10-05'
                rows.append({'id':f'{method}-{elapsed}-{complete}','input':data,'expected_standstill':expected if complete else 'insufficient_evidence'})
    for variant in ('foreign','private','scope_unknown','scope_exempt','scope_reference_missing','direct_22d','direct_22f','special_present','special_unknown','missing_reference','count_mismatch','pending_complaint','after_source_range','before_source_range'):
        data=example();t=data['tenders'][0];expected='insufficient_evidence'
        if variant=='foreign':data['context']['country']='foreign';expected='excluded'
        elif variant=='private':data['context']['institution_type']='private_hospital';expected='excluded'
        elif variant=='scope_unknown':data['context']['procurement_scope']='unknown'
        elif variant=='scope_exempt':data['context']['procurement_scope']='exempt';expected='excluded'
        elif variant=='scope_reference_missing':data['context']['scope_reference']=''
        elif variant.startswith('direct_'):t['procedure']=variant;expected='excluded'
        elif variant=='special_present':t['special_regime']='present';expected='excluded'
        elif variant=='special_unknown':t['special_regime']='unknown'
        elif variant=='missing_reference':t['notices'][0]['reference']=''
        elif variant=='count_mismatch':t['participant_count']=3
        elif variant=='pending_complaint':t['contract_date']='2026-10-25';t['complaint_status']='pending'
        elif variant=='after_source_range':
            data['context']['audit_date']='2026-11-10';t['approval_date']='2026-11-02';t['contract_date']='2026-11-04'
            for n in t['notices']:n['notice_date']='2026-11-03'
        elif variant=='before_source_range':
            t['approval_date']='2009-01-01';t['contract_date']='2009-01-03'
            for n in t['notices']:n['notice_date']='2009-01-02'
        rows.append({'id':variant,'input':data,'expected_standstill':expected})
    return rows


def run():
    if OUT.exists():raise ValueError('Use verify or a fresh versioned run; never overwrite the audit.')
    OUT.mkdir(parents=True)
    rows=cases();save(OUT/'inputs-and-expectations.json',rows)
    save(OUT/'plan.json',{'inputs_sha256':sha(OUT/'inputs-and-expectations.json'),'count':len(rows),
        'oracle':'explicit developer table for conservative calendar lower bounds; not expert legal truth',
        'checks':['strictly-shorter-than-5-or-10','boundary-abstention','missing-records','scope-exclusions','source-date-window','archive-binding'],
        'legal_validation':False,'real_institution_validation':False,'llm_calls_planned':0})
    source=verify();results=[];counts={}
    for row in rows:
        value=assemble(row['input'],'a'*64,source);validate_review(value,'a'*64)
        check=next(c for c in value['checks'] if c['control']=='standstill')
        assert check['status']==row['expected_standstill'],row['id']
        counts[check['status']]=counts.get(check['status'],0)+1
        results.append({'id':row['id'],'status':check['status'],'review':value})
    save(OUT/'results.json',results)
    report={'passed':True,'scenario_count':len(rows),'unique_inputs':len({r['review']['input_sha256'] for r in results}),
        'standstill_counts':counts,'source_verified_through':source['verified_through'],
        'legal_validation':False,'semantic_validation':False,'expert_labels':False,'independent_real_world_test':False}
    save(OUT/'report.json',report)
    save(OUT/'manifest.json',{'code_sha256':sha(Path(__file__)),'files':{p.name:sha(p) for p in OUT.iterdir() if p.name!='manifest.json'}})
    print(json.dumps(report,ensure_ascii=False))


def check():
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    assert sha(Path(__file__))==manifest['code_sha256']
    for name,value in manifest['files'].items():assert Path(name).name==name and sha(OUT/name)==value
    print(json.dumps({'verified':True}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','verify']);args=p.parse_args()
    run() if args.action=='run' else check()
