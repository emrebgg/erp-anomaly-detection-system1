"""Paired decisions and separately scoped explanation provenance diagnostics."""
from payables_system2.metrics import summary
from payables_system2.protocol import TARGETS
from .fusion import combine
from .protocol import explanation_quality


def evaluate_cases(rows,bundles,responses,labels):
    if set(responses)!={r['sample_id'] for r in rows}:
        raise ValueError('Every selected record must retain a response or technical failure')
    cases=[]
    for row in rows:
        sid=row['sample_id'];answer=responses[sid];bundle=bundles[sid]
        fused=combine(row,answer,bundle);rescue=combine(row,answer,bundle,rescue_only=True)
        predicted=answer['verdict']['classification'] if answer['status']=='ok' else 'insufficient_evidence'
        sample={k:row[k] for k in ['sample_id','source','cohort','identity','baseline_class','weight']}
        sample.update(actual_class=labels[(row['cohort'],row['identity'])],llm_class=predicted,
                      hybrid_class=fused['classification'],rescue_only_class=rescue['classification'],
                      changed=fused['changed'],explanation_available=answer['status']=='ok')
        cases.append({'sample':sample,'verdict':answer.get('verdict') if answer['status']=='ok' else None,
            'fusion':fused,'quality':explanation_quality(answer['verdict'],bundle['payload']) if answer['status']=='ok' else None,
            'evidence':{'records':bundle['canonical_records'],'computed_facts':bundle['payload']['computed_facts'],
                        'search_coverage':bundle['payload']['search_coverage'],'policy_cards':bundle['payload']['policy_cards']},
            'error_type':answer.get('error_type')})
    sources={}
    for source in sorted({r['source'] for r in rows}):
        selected=[c for c in cases if c['sample']['source']==source]
        truth=[c['sample']['actual_class'] for c in selected]
        weights=[c['sample']['weight'] for c in selected]
        methods={name:[c['sample'][field] for c in selected] for name,field in [
            ('ml','baseline_class'),('llm','llm_class'),('hybrid','hybrid_class'),('rescue_only','rescue_only_class')]}
        sample={name:summary(truth,pred) for name,pred in methods.items()}
        estimated={name:summary(truth,pred,weights) for name,pred in methods.items()}
        changes={'recovered_targets':0,'lost_targets':0,'removed_false_alarms':0,'new_false_alarms':0}
        for c in selected:
            s=c['sample'];target=s['actual_class'] in TARGETS;b=s['baseline_class'] in TARGETS;a=s['hybrid_class'] in TARGETS
            if target and not b and a:changes['recovered_targets']+=1
            if target and b and not a:changes['lost_targets']+=1
            if not target and b and not a:changes['removed_false_alarms']+=1
            if not target and not b and a:changes['new_false_alarms']+=1
        qualities=[c['quality'] for c in selected if c['quality'] is not None]
        quality={'valid_answers':len(qualities),'technical_failures':len(selected)-len(qualities),
            'abstentions':sum(c['sample']['llm_class']=='insufficient_evidence' and c['quality'] is not None for c in selected),
            'claims':sum(q['claim_count'] for q in qualities),'fact_linked_claims':sum(q['fact_linked_claims'] for q in qualities),
            'referenced_records':sum(q['supported_reference_count'] for q in qualities),
            'semantic_validation':False,'legal_validation':False}
        sources[source]={'sample':sample,'population_estimates':estimated,'changes':changes,
                          'sample_records':len(selected),'explanation_quality':quality}
    return sources,cases
