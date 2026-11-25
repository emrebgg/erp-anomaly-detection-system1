"""Reproduce the persisted diagnostic evidence; never generates or edits reviews."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import urllib.request

import numpy as np

from procurement_desktop import invoice_evaluation as evaluation, invoice_workflow as flow
from procurement_desktop.invoice_workflow_store import Store

ROOT = Path(__file__).resolve().parents[1]


def verify(profile, base, run, output):
    def get(path):
        with urllib.request.urlopen(base+path,timeout=120) as response: return json.load(response)
    store=Store(profile); job=store.archive(run)
    manifest=store.artifacts(run,'sample')[-1]['manifest']; evaluation.validate_selection(manifest,job)
    assert manifest['selected_counts']==dict.fromkeys(('tp','fp','fn','tn'),10)
    assert len({e['record_id'] for e in manifest['entries']})==40
    original=json.loads((ROOT/'output/research/invoice-workflow-v1/original-live-export.json').read_text(encoding='utf-8'))
    assert original['records']==job['records']
    assert np.array_equal(np.asarray([r['score'] for r in original['rows']]),job['values'])
    assert original['state']['summary']==job['state']['summary']
    evidence=[]; full_receipts=[]
    for entry in manifest['entries']:
        dossier=store.get(run,entry['record_id']); receipt=dossier['attempts'][-1]
        flow.validate_receipt(receipt,dossier['packet']); assert receipt['state']=='accepted'
        assert receipt['responses'] and receipt['model_identity']['local'] is True
        assert receipt['model_identity']['model_digest']=='6114515d63c17436a7c0417d82820ac65ad643e2806c5a3c89cb62846436ed0b'
        content=receipt['request']['messages'][-1]['content']
        assert all(key not in content for key in ('source_label','ground_truth','outcome'))
        assert receipt['semantic_validation'] is False and receipt['legal_validation'] is False
        evidence.append({'ordinal':entry['ordinal'],'record_id':entry['record_id'],'outcome':entry['outcome'],
                         'packet_sha256':dossier['packet']['packet_sha256'],'receipt_sha256':receipt['explanation_sha256'],
                         'response_count':len(receipt['responses']),'executed_at':receipt['executed_at'],'elapsed_seconds':receipt['elapsed_seconds']})
        full_receipts.append(receipt)
    for path in (ROOT/'docs/benchmarks/invoice_workflow_v1').glob('local-model-receipt-*.json'):
        old=json.loads(path.read_text(encoding='utf-8')); current=store.get(run,old['packet']['record_id'])
        assert old['packet']==current['packet'] and old['attempts']==current['attempts']
    status=get(f'/api/operator/invoice-dossiers/runs/{run}/evaluation'); summary=store.summary(run)
    assert status['audit_stale'] is False and status['sample']['target_labels_hidden'] is True
    audit=store.artifacts(run,'audit')[0]
    assert audit['checker_sha256']==evaluation.checker_identity() and audit['basis_sha256']==store.evaluation_basis(run)
    assert audit['dossiers_checked']==1571 and audit['actual_model_texts_checked']==43
    assert audit['unavailable_dossiers']==0 and audit['without_accepted_model_text']==1528
    assert summary['model_candidate_dossiers']==1551 and summary['manual_review_dossiers']==20
    assert summary['llm_accepted']==43 and summary['human_complete']==0
    assert not store.artifacts(run,'research_review') and not store.artifacts(run,'reveal')
    assert all(any(c['id']=='score_replay' and c['status']=='passed' for c in r['checks']) for r in audit['records'])
    assert all(any(c['id']=='past_references' and c['status']=='passed' for c in r['checks']) for r in audit['records'])
    legacy=sqlite3.connect((profile/'incelemeler.sqlite3').resolve().as_uri()+'?mode=ro',uri=True);legacy.row_factory=sqlite3.Row
    try: rows={name:[dict(r) for r in legacy.execute('SELECT * FROM '+name+' ORDER BY rowid')] for name in ('cases','events')}
    finally: legacy.close()
    legacy_sha=sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    assert legacy_sha=='67caaf776566a782af7fd9556271943e87b2a00f2670d676ed4dcc64be78b179'
    prior=json.loads((ROOT/'output/research/invoice-workflow-v1/performance-before.json').read_text(encoding='utf-8'))
    current=get('/api/operator/dataset-library/performance')
    # The older snapshot predates a library-specific LLM receipt. Do not claim
    # its mutable call counter is identical; frozen analyses/metrics must be.
    def measurements(value):
        value=json.loads(json.dumps(value))
        for row in value['datasets']:
            row.pop('llm',None); row.get('coverage',{}).pop('llm',None)
        return value
    assert measurements(prior)==measurements(current)
    counter_deltas=[{'source':new['source']['id'],'older_snapshot':old['llm'],'current':new['llm']} for old,new in zip(prior['datasets'],current['datasets']) if old['llm']!=new['llm']]
    flags=[{'record_id':r['record_id'],'checks':[c for c in r['checks'] if c['status'] in ('flagged','needs_review','unavailable')],
            'number_mentions':[n for n in r.get('numeric_details',{}).get('mentions',[]) if n['status']!='value_matched']} for r in audit['records'] if any(c['status'] in ('flagged','needs_review','unavailable') for c in r['checks'])]
    proof={'passed':True,'run_id':run,'protocol_sha256':evaluation.protocol(),'checker_sha256':evaluation.checker_identity(),
           'sample_manifest_sha256':manifest['manifest_sha256'],'groups':dict(Counter(e['outcome'] for e in evidence)),
           'real_sample_receipts':len(evidence),'all_model_requests_exclude_evaluation_labels':True,'old_three_receipts_unchanged':True,
           'original_100k_inputs_scores_metrics_unchanged':True,'library_saved_analysis_and_metrics_unchanged':True,
           'library_llm_counter_differences_from_older_snapshot':counter_deltas,
           'old_legal_store_sha256':legacy_sha,'old_cases':len(rows['cases']),'old_events':len(rows['events']),
           'researcher_forms_complete':0,'expert_identity_verified':False,'semantic_accuracy':None,'legal_accuracy':None,
           'audit':{k:v for k,v in audit.items() if k!='records'},'sample_receipts':evidence,'flagged_records':flags}
    output.mkdir(parents=True,exist_ok=True)
    (output/'execution-proof.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
    (output/'sample-actual-receipts.json').write_text(flow.canonical(full_receipts),encoding='utf-8')
    (output/'sample-manifest.json').write_text(flow.canonical(manifest),encoding='utf-8')
    (output/'automatic-checks.json').write_text(flow.canonical(audit),encoding='utf-8')
    print(json.dumps({'passed':True,'sample':40,'real_sample_receipts':40,'audit_files':1571,'all_real_texts':43,'flags':len(flags),'old_user_data_unchanged':True}))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--profile',required=True,type=Path);parser.add_argument('--base',required=True)
    parser.add_argument('--run-id',required=True);parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();verify(args.profile,args.base,args.run_id,args.output)
