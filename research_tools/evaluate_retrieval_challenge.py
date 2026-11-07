"""Developer source-location challenge; never legal-relevance precision/recall."""
import argparse
from copy import deepcopy
from hashlib import sha256
import gzip
import inspect
import json
from pathlib import Path

from payables_system2.protocol import digest
from procurement_legal.corpus import Corpus
from procurement_legal.sources import catalog
from procurement_reasoning.core import PRIMARY_EXCERPTS
from procurement_rag.retrieval import RetrievalRequest, retrieve

ROOT=Path(__file__).resolve().parents[1]
INPUTS=Path(__file__).with_name('retrieval_challenge_inputs_v1.json')
INPUTS_SHA256='4f717148ed0b15a1bcba470ab12f729b88f18d4571a4fe4bd69177923be05c94'


def material_hash(corpus):
    rows=[{'source_id':card['id'],'title':card['title'],'scope':card['scope'],'mapping_limit':card['mapping_limit'],
        'text':[corpus.excerpts[e]['text'] for e in PRIMARY_EXCERPTS.get(card['id'],[]) if e in corpus.excerpts]} for card in catalog(corpus)]
    # The authoring material was frozen as Windows UTF-8/CRLF JSON. Reproduce
    # those formatting bytes explicitly, including on another operating system.
    return sha256(json.dumps(rows,ensure_ascii=False,indent=2).replace('\n','\r\n').encode()).hexdigest()


def load_inputs():
    raw=INPUTS.read_bytes()
    if sha256(raw).hexdigest()!=INPUTS_SHA256:raise ValueError('challenge_inputs_changed')
    return json.loads(raw)


def requests_for(item,plan):
    base={'query':item['query'],'operation':item['operation'],'transaction_date':plan['positive_transaction_date'],'limit':3,
        'context':{'country':'TR','institution_type':'public_hospital','procurement_scope':'included','budget_scope':'included',
            'acceptance_scope':'included','scope_reference':'CHALLENGE developer-authored declaration',
            'acceptance_scope_reference':'CHALLENGE goods declaration','audit_date':plan['audit_date']}}
    rows=[('positive',base)]
    for variant in plan['gate_variants']:
        changed=deepcopy(base)
        if variant=='foreign_country':changed['context']['country']='foreign'
        elif variant=='unknown_operation':changed['operation']='unknown'
        elif variant=='unverified_future_date':
            changed['transaction_date']=plan['future_transaction_date'];changed['context']['audit_date']=plan['future_audit_date']
        else:raise ValueError('unsupported_gate_variant')
        rows.append((variant,changed))
    return rows


def summarize(rows):
    positive=[r for r in rows if r['variant']=='positive'];gates=[r for r in rows if r['variant']!='positive']
    def rank(row):
        return next((i for i,s in enumerate(row['result']['matches'],1) if s['source_id'] in row['expected_source_ids']),None)
    ranks=[rank(r) for r in positive]
    return {'positive_queries':len(positive),'target_hit_at_1':sum(r==1 for r in ranks),'target_hit_at_3':sum(r is not None for r in ranks),
        'target_mrr_at_3':sum(1/r if r else 0 for r in ranks)/len(ranks) if ranks else None,
        'missed_target_ids':[r['id'] for r,k in zip(positive,ranks) if k is None],
        'gate_cases':len(gates),'gate_leak_count':sum(bool(r['result']['matches']) for r in gates),
        'gate_leak_ids':[r['id']+':'+r['variant'] for r in gates if r['result']['matches']],
        'legal_relevance_precision':None,'legal_relevance_recall':None,'independent_legal_gold':False,'real_institution_data':False}


def evaluate(destination,partition='development',retriever=retrieve):
    destination=destination.resolve()
    if not destination.is_relative_to(ROOT/'output'):raise ValueError('challenge_destination_outside_output')
    if destination.exists():raise FileExistsError(destination)
    plan=load_inputs();corpus=Corpus();materials=material_hash(corpus)
    if materials!=plan['source_materials_sha256']:raise ValueError('challenge_selected_materials_changed')
    if partition not in ('development','reserved'):raise ValueError('challenge_partition')
    rows=[]
    for item in plan['items']:
        if item['partition']!=partition:continue
        for variant,body in requests_for(item,plan):
            # The retriever sees the query/context only; expected source IDs stay in scoring.
            result=retriever(RetrievalRequest.model_validate(body),corpus)
            rows.append({'id':item['id'],'variant':variant,'expected_source_ids':item['expected_source_ids'] if variant=='positive' else [],
                'request':body,'result':result})
    methods={r['result']['method'] for r in rows}
    if len(methods)!=1:raise ValueError('mixed_retrieval_methods')
    report={'format':'procurement_retrieval_challenge_report_v1','partition':partition,'inputs_sha256':INPUTS_SHA256,
        'source_materials_sha256':materials,'registry_sha256':corpus.registry_sha256,
        'registry_changed_from_preregistration':corpus.registry_sha256!=plan['preregistered_registry_sha256'],
        'method':next(iter(methods)),'retrieval_implementation_sha256':sha256(Path(inspect.getsourcefile(retriever)).read_bytes()).hexdigest(),
        'evaluator_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),'summary':summarize(rows),
        'expert_validated':False,'exhaustive_relevance_labels':False,'legal_validation':False,'semantic_validation':False,'model_calls':0,
        'combined_accuracy_computed':False,'results_sha256':digest(rows)}
    destination.mkdir(parents=True)
    (destination/'results.json.gz').write_bytes(gzip.compress(json.dumps(rows,ensure_ascii=False,indent=2).encode(),mtime=0))
    (destination/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('destination',type=Path);p.add_argument('--partition',choices=['development','reserved'],default='development')
    a=p.parse_args();print(json.dumps(evaluate(a.destination,a.partition),ensure_ascii=False))
