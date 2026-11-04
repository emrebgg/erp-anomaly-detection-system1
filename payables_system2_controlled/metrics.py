from payables_system2.metrics import summary
from payables_system2.protocol import TARGETS
from payables_system2_v2.fusion import combine
from payables_system2_v3.templates import fallback_verdict
from .conditions import ARMS,bundle_for


def evaluate_rows(rows,bundles,inputs,responses,labels):
    expected={(r['sample_id'],arm) for r in rows for arm in ARMS}
    if set(responses)!=expected:raise ValueError('Retain every selected record/arm, including failures')
    cases=[];sources={}
    for row in rows:
        sid=row['sample_id'];actual=labels[(row['cohort'],row['identity'])]
        for arm in ARMS:
            answer=responses[(sid,arm)];payload=inputs[(sid,arm)]
            bundle=bundle_for(bundles[sid],payload,arm)
            valid=answer['status']=='validated_llm'
            adapted={'status':'ok' if valid else 'error','verdict':answer['verdict']}
            fused=combine(row,adapted,bundle,rescue_only=True)
            sample={k:row[k] for k in ['sample_id','source','cohort','identity','baseline_class','weight']}
            sample.update(actual_class=actual,llm_class=answer['verdict']['classification'] if valid else 'insufficient_evidence',
                hybrid_class=fused['classification'],changed=fused['changed'],explanation_available=valid)
            cases.append({'sample':sample,'arm':arm,'verdict':answer['verdict'],'fusion':fused,
                'mode':answer['status'],'audit':answer['audit'],'attempt_count':len(answer.get('attempts',[])),
                'evidence':{'records':bundle['canonical_records'],'computed_facts':payload['computed_facts'],
                    'policy_cards':payload['policy_cards'],'search_coverage':payload['search_coverage']}})
    for source in sorted({r['source'] for r in rows}):
        selected=[r for r in rows if r['source']==source];truth=[labels[(r['cohort'],r['identity'])] for r in selected]
        weights=[r['weight'] for r in selected];baseline=[r['baseline_class'] for r in selected]
        record={}
        for arm in ARMS:
            chosen=[c for c in cases if c['arm']==arm and c['sample']['source']==source]
            decisions={name:[c['sample'][field] for c in chosen] for name,field in [('llm','llm_class'),('hybrid','hybrid_class')]}
            methods={'ml':baseline,**decisions}
            changes={'recovered_targets':0,'lost_targets':0,'new_false_alarms':0,'removed_false_alarms':0}
            for c in chosen:
                s=c['sample'];target=s['actual_class'] in TARGETS;before=s['baseline_class'] in TARGETS;after=s['hybrid_class'] in TARGETS
                if target and not before and after:changes['recovered_targets']+=1
                if target and before and not after:changes['lost_targets']+=1
                if not target and not before and after:changes['new_false_alarms']+=1
                if not target and before and not after:changes['removed_false_alarms']+=1
            valid=[c for c in chosen if c['mode']=='validated_llm']
            record[arm]={'sample':{m:summary(truth,p) for m,p in methods.items()},
                'population_estimates':{m:summary(truth,p,weights) for m,p in methods.items()},'changes':changes,
                'quality':{'records':len(chosen),'validated_llm':len(valid),'template_fallback':len(chosen)-len(valid),
                    'abstentions':sum(c['sample']['llm_class']=='insufficient_evidence' for c in valid),
                    'semantic_validation':False,'human_review_completed':False}}
        sources[source]={'records':len(selected),'target_counts':{family:truth.count(family) for family in TARGETS},
            'arms':record,'template_baseline':{'records':len(selected),'model_calls':0,
                'classification':'ML unchanged; source observations are not LLM decisions'}}
    return sources,cases
