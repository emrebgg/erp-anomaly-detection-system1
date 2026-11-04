"""Reproducible scope/contract audit. Developer scenarios are NOT legal truth labels."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_grounding.study_data import case
from procurement_reasoning.core import assemble, floor, packet, validate_dossier
from procurement_reasoning.coverage import coverage
from procurement_reasoning.runtime import reason
from procurement_desktop.app import local_model_client

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/research/2026-11-02/procurement-topic-acceptance-v1'


def write(path,value): path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def checksum(path): return sha256(path.read_bytes()).hexdigest()


def inputs():
    items=[]
    variants={'original':{},'private':{'institution_type':'private_hospital','procurement_scope':'exempt','budget_scope':'exempt','acceptance_scope':'exempt'},
              'foreign':{'country':'foreign'},'unknown':{'country':'unknown','procurement_scope':'unknown','budget_scope':'unknown','acceptance_scope':'unknown'},
              'future_transaction':{'audit_date':'2027-01-01'}}
    for sample in examples()['items']:
        for variant,changes in variants.items():
            data=deepcopy(sample['payload']); data['context'].update(changes)
            if variant=='future_transaction':
                for table in ('orders','invoices','payments','receipts'):
                    for record in data.get(table,[]): record['date']='2027-01-01'
            items.append({'id':sample['id']+':'+variant,'input':ReviewRequest.model_validate(data).model_dump(mode='json',exclude_none=True),
                          'origin':'derived_existing_developer_example','variant':variant})
    for i,variant in enumerate(['approval_missing','research_missing','both_missing','documents_complete','documents_partial','research_before','same_day']):
        data=case(variant,i%6)[0]
        items.append({'id':'document:'+variant,'input':data,'origin':'reused_grounding_developer_scenario','variant':'document_boundary'})
    blocked=deepcopy(examples()['items'][0]['payload']); blocked['invoices']=blocked['invoices'][:1]
    for order in blocked['orders']: order['method']='other'
    items.append({'id':'blocked_5018_only','input':blocked,'origin':'derived_existing_developer_example','variant':'blocked'})
    return items


def prepare():
    if OUT.exists() and any(OUT.iterdir()): raise ValueError('Audit directory exists; use --verify or a separately versioned run.')
    OUT.mkdir(parents=True,exist_ok=True)
    items=inputs(); write(OUT/'inputs.json',items)
    plan={'created_at':datetime.now(timezone.utc).isoformat(),'input_sha256':checksum(OUT/'inputs.json'),
        'input_count':len(items),'scenario_role':'developer_contract_regression_not_independent_test',
        'legal_validation':False,'real_institution_validation':False,
        'checks':['one_dossier_per_finding','facts_records_and_sources_linked','no_final_verdict',
                  'context_is_not_norm_violation','date_scope_eligible_sources_only_in_llm_packet','5018_not_promoted',
                  'all_missing_elements_and_counterpoints_retained'],
        'live_cases':['approval_sequence:original','medical_22f_review:original','public_signals:original','blocked_5018_only'],
        'live_method':'single_local_call_per_eligible_case_no_retries_no_paid_or_remote_provider',
        'live_outcome':'selection_contract_acceptance_only_not_semantic_or_legal_accuracy'}
    write(OUT/'plan.json',plan)
    corpus=Corpus(); rows=[]; controls=set(); fingerprints=set()
    for item in items:
        result=analyze(ReviewRequest.model_validate(item['input']),corpus=corpus); dossier=assemble(result)
        validate_dossier(dossier,result)
        controls.update(f['control'] for f in result['findings']); fingerprints.add(result['engine_sha256'])
        assert all(e['legal_verdict']=='not_determined' for e in dossier['entries'])
        payload=packet(floor(result)); text=json.dumps(payload,ensure_ascii=False)
        assert 'TR-5018-33' not in text
        if item['variant'] in ('foreign','unknown','future_transaction','blocked'): assert not payload['entries']
        if item['variant']=='private': assert all(a['source_id']=='TR-213-230' for e in payload['entries'] for a in e['arguments'])
        rows.append({'id':item['id'],'case_sha256':result['case_sha256'],'analysis_sha256':result['analysis_sha256'],
                     'dossier':dossier,'llm_eligible_findings':len(payload['entries'])})
    write(OUT/'contract-results.json',rows)
    report={'passed':True,'scenario_count':len(rows),'unique_inputs':len({r['case_sha256'] for r in rows}),
        'findings':sum(len(r['dossier']['entries']) for r in rows),'controls_with_findings':sorted(controls),
        'engine_fingerprints':sorted(fingerprints),'registry_sha256':corpus.registry_sha256,
        'coverage':coverage(),'legal_validation':False,'semantic_validation':False,'independent_evaluation':False,
        'plan_sha256':checksum(OUT/'plan.json')}
    write(OUT/'report.json',report); seal()
    print(json.dumps({k:report[k] for k in ('passed','scenario_count','unique_inputs','findings','controls_with_findings')},ensure_ascii=False))


def seal():
    write(OUT/'manifest.json',{'files':{p.name:checksum(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.name!='manifest.json'}})


def verify():
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    for name,value in manifest['files'].items():
        assert Path(name).name==name and checksum(OUT/name)==value,(name,'changed')
    for row in json.loads((OUT/'contract-results.json').read_text(encoding='utf-8')):
        assert row['dossier']['legal_validation'] is False and row['dossier']['semantic_validation'] is False
    return True


def run_llm():
    verify()
    if (OUT/'live-results.json').exists() or (OUT/'live-in-progress.json').exists(): raise ValueError('Live run already started; do not overwrite model evidence.')
    plan=json.loads((OUT/'plan.json').read_text(encoding='utf-8'))
    assert checksum(OUT/'inputs.json')==plan['input_sha256']
    lookup={r['id']:r for r in json.loads((OUT/'inputs.json').read_text(encoding='utf-8'))}
    write(OUT/'live-in-progress.json',{'started_at':datetime.now(timezone.utc).isoformat(),'plan_sha256':checksum(OUT/'plan.json')})
    rows=[]; corpus=Corpus()
    for name in plan['live_cases']:
        requests=[]
        class Recorded:
            def __init__(self,settings): self.client=local_model_client(settings)
            def verify_free(self): return self.client.verify_free()
            def close(self): self.client.close()
            def request(self,method,path,**kwargs):
                record={'method':method,'path':path,'body':kwargs.get('json')}; requests.append(record)
                response=self.client.request(method,path,**kwargs); record['response']=response
                return response
        result=analyze(ReviewRequest.model_validate(lookup[name]['input']),corpus=corpus)
        dossier=reason(result,'ollama',Recorded)
        validate_dossier(dossier,result)
        row={'id':name,'analysis_sha256':result['analysis_sha256'],'dossier':dossier,'actual_posts':len(requests)}
        rows.append(row)
        write(OUT/(name.replace(':','-')+'-requests.json'),requests)
        write(OUT/'live-progress.json',rows)
        print(json.dumps({'id':name,'mode':dossier['mode'],'actual_posts':len(requests)},ensure_ascii=False),flush=True)
    report={'cases':rows,'actual_model_posts':sum(r['actual_posts'] for r in rows),
        'accepted_selection_cases':sum(r['dossier']['mode']=='llm_selection' for r in rows),
        'fallback_cases':sum(r['dossier']['mode']=='fallback' for r in rows),
        'no_call_cases':sum(r['actual_posts']==0 for r in rows),'legal_validation':False,'semantic_validation':False,
        'contract_acceptance_is_not_legal_accuracy':True}
    write(OUT/'live-results.json',report); seal(); verify()
    print(json.dumps({k:v for k,v in report.items() if k!='cases'},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['prepare','run-llm','verify'])
    action=parser.parse_args().action
    if action=='prepare': prepare()
    elif action=='run-llm': run_llm()
    else: print(json.dumps({'verified':verify()}))
