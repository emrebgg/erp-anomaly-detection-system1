"""Read-only V2 evidence, paired error analysis and truthful model contributions."""
from pathlib import Path
from typing import Literal
import json

import numpy as np
import pandas as pd
from catboost import Pool
from fastapi import APIRouter, HTTPException, Query, Path as ApiPath
from scipy.special import softmax
from threadpoolctl import threadpool_limits

from finrca_benchmark.core import read, sha
from payables_model import core as old_core, metrics as decisions, evidence
from payables_pilot.core import digest
from . import core, pipeline

CLASSES=old_core.CLASSES
OUTCOMES=['all','alarms','tp','normal_fp','outside_alarm','fn','wrong_family','gained','lost','gained_type','lost_type']


def context(root,cohort):
    root=Path(root).resolve();allowed={f'{k}_{s}':k for k,s in core.cohorts('test')}
    if cohort not in allowed:raise LookupError('Ağ V2 testinde bulunmuyor.')
    report=pipeline.verify(root);out=root/'outputs'/core.VERSION;folder=out/'worlds'/cohort
    pub=read(root/'docs/benchmarks'/core.VERSION/'publication.json')
    for path in [folder/'predictions.parquet',folder/'generation.json',out/'matrices'/cohort/'features.parquet']:
        if sha(path)!=pub['local_artifacts'][path.relative_to(out).as_posix()]:raise ValueError('V2 local evidence differs')
    pipeline.v1.check_files(folder,read(folder/'generation.json')['files_sha256'])
    return root,out,folder,allowed[cohort],report


def listing(root,source='synb2b',family='all',outcome='alarms',page=1,limit=8):
    if source not in core.KINDS or family not in ['all',*CLASSES,'insufficient_evidence'] or outcome not in OUTCOMES:raise ValueError('Invalid V2 filter')
    if page<1 or not 1<=limit<=100:raise ValueError('Invalid V2 page')
    frames=[]
    for kind,seed in core.cohorts('test'):
        if kind!=source:continue
        cohort=f'{kind}_{seed}';root,out,folder,_,report=context(root,cohort)
        selected=report['selected_profile'];frozen=read(out/'freeze.json')
        info=frozen['fits'][core.fit_name(selected,11,kind)]
        p=pd.read_parquet(folder/'predictions.parquet')
        def decode(profile,cut):
            values=p[[f'{profile}_11__'+c for c in CLASSES]].to_numpy(float)
            return decisions.decode(values,np.repeat(kind,len(p)),cut)
        d=decode(selected,info['operating_points'][kind]['threshold'])
        reference_info=read(root/'outputs'/old_core.VERSION/'freeze.json')['fits']['context_catboost_11']
        ref=decode('v1_context_catboost',reference_info['threshold'])
        y,raw=pipeline.v1.target_labels(folder,p.index,kind)
        target=(y>=1)&(y<=4)
        masks={'all':np.ones(len(y),bool),'alarms':d['alarm'],'tp':target&d['alarm'],
            'normal_fp':(y==0)&d['alarm'],'outside_alarm':(y==5)&d['alarm'],'fn':target&~d['alarm'],
            'wrong_family':target&d['alarm']&(d['decision']!=y),'gained':target&d['alarm']&~ref['alarm'],
            'lost':target&~d['alarm']&ref['alarm'],'gained_type':target&(d['decision']==y)&(ref['decision']!=y),
            'lost_type':target&(d['decision']!=y)&(ref['decision']==y)}
        rows=pd.DataFrame({'cohort':cohort,'case_id':p.index,'score':d['score'],'alarm':d['alarm'],'available':d['available'],
            'predicted_class':[CLASSES[i] if i>=0 else 'insufficient_evidence' for i in d['decision']],
            'actual_class':[CLASSES[i] for i in y],'actual_type':raw.type.to_numpy(),
            'previous_class':[CLASSES[i] if i>=0 else 'insufficient_evidence' for i in ref['decision']],
            'previous_alarm':ref['alarm']})
        mask=masks[outcome]
        if family!='all':mask&=rows.predicted_class.eq(family).to_numpy()
        frames.append(rows.loc[mask])
    selected_rows=pd.concat(frames).sort_values(['score','cohort','case_id'],ascending=[False,True,True],kind='stable')
    return {'version':core.VERSION,'model_predicts_family':True,'selected_profile':report['selected_profile'],
        'prediction_lock_sha256':report['prediction_lock_sha256'],'page':page,'limit':limit,'total':len(selected_rows),
        'rows':json.loads(selected_rows.iloc[(page-1)*limit:page*limit].to_json(orient='records',double_precision=15))}


def contributions(model,x,info,p,predicted):
    classes=np.asarray(model.classes_,int)
    explained=predicted if predicted>=0 else int(p.argmax())
    alternative=int(max([c for c in classes if c!=explained],key=lambda c:p[c]))
    a,b=list(classes).index(explained),list(classes).index(alternative)
    if info['learner']=='catboost':
        raw=np.asarray(model.predict(x,prediction_type='RawFormulaVal',thread_count=4))[0]
        values=np.asarray(model.get_feature_importance(Pool(x),type='ShapValues',thread_count=4))[0]
        if values.shape!=(len(classes),len(x.columns)+1) or not np.allclose(values[:,:-1].sum(axis=1)+values[:,-1],raw,atol=1e-7):raise ValueError('Native SHAP reconstruction failed')
        difference=values[a]-values[b];base=float(difference[-1]);terms=difference[:-1]
        raw_margin=float(raw[a]-raw[b]);method='native_tree_shap'
    else:
        reference=np.array([np.nan if v is None else v for v in info['reference_medians']],float)
        if reference.shape!=(len(x.columns),):raise ValueError('Path reference schema differs')
        paths=np.tile(reference,(len(x.columns)+1,1));current=x.iloc[0].to_numpy(float)
        for i in range(len(x.columns)):paths[i+1:,i]=current[i]
        with threadpool_limits(limits=4):raw_steps=np.asarray(model.decision_function(pd.DataFrame(paths,columns=x.columns)))
        raw=raw_steps[-1];margins=raw_steps[:,a]-raw_steps[:,b]
        base=float(margins[0]);terms=np.diff(margins);raw_margin=float(margins[-1]);method='ordered_feature_path'
    if not np.allclose(softmax(raw),p[classes],atol=1e-7):raise ValueError('Native scores differ from frozen probabilities')
    error=abs(float(base+terms.sum()-raw_margin))
    if error>1e-7:raise ValueError('Contribution additivity failed')
    return {'method':method,'explained_class':CLASSES[explained],'alternative_class':CLASSES[alternative],
        'base_margin_difference':base,'raw_margin_difference':raw_margin,'additivity_error':error,
        'explains':'class_margin_difference_not_target_score_or_cause',
        'limits':'Native TreeSHAP; not causal.' if method=='native_tree_shap' else 'Training-median reference and fixed registry order; order-dependent path contributions, NOT SHAP or causal.',
        'features':sorted([{'feature':name,'value':float(current) if pd.notna(current) else None,'contribution':float(terms[i])}
            for i,(name,current) in enumerate(x.iloc[0].items())],key=lambda v:abs(v['contribution']),reverse=True)}


def packet(root,cohort,identity):
    root,out,folder,kind,report=context(root,cohort);frozen=read(out/'freeze.json')
    profile=report['selected_profile'];info=frozen['fits'][core.fit_name(profile,11,kind)]
    saved=pd.read_parquet(folder/'predictions.parquet')
    if identity not in saved.index:raise LookupError('Kayıt V2 testinde bulunamadı.')
    x=pd.read_parquet(out/'matrices'/cohort/'features.parquet').loc[[identity],info['features']]
    model=pipeline.load_model(out,info)
    with threadpool_limits(limits=4):p=pipeline.probabilities(model,x)[0]
    expected=saved.loc[identity,[f'{profile}_11__'+c for c in CLASSES]].to_numpy(float)
    if not np.allclose(p,expected,atol=1e-7,rtol=0):raise ValueError('V2 frozen prediction differs')
    cut=info['operating_points'][kind]['threshold'];d=decisions.decode(p[None,:],[kind],cut);predicted=int(d['decision'][0])
    if kind=='synb2b':
        records,truncated=evidence.syn_records(folder,identity);route={'primary_entity_type':'invoice','primary_entity_id':identity}
    else:
        matched=[r for r in read(folder/'routes.json') if r['case_id']==identity]
        if len(matched)!=1:raise ValueError('Unique route required')
        route={k:matched[0][k] for k in ['primary_entity_type','primary_entity_id']}
        records,truncated=evidence.fin_records(folder,route)
    from joint_finance_v2.service import observations
    result={'version':core.VERSION,'packet_id':digest({'model':info['model_sha256'],'cohort':cohort,'primary':route}),
        'purpose':'system2_interpretation_input_without_evaluator_answers','system2_used':False,
        'provenance':{'synthetic':True,'model_sha256':info['model_sha256'],'prediction_lock_sha256':report['prediction_lock_sha256']},
        'primary_record':route,'system1':{'predicted_class':CLASSES[predicted] if predicted>=0 else 'insufficient_evidence',
            'selected_profile':profile,'target_score':float(d['score'][0]),'threshold':cut,'target_alarm':bool(d['alarm'][0]),
            'evidence_available':bool(d['available'][0]),'class_scores':{c:float(p[i]) for i,c in enumerate(CLASSES)}},
        'observed_signals':observations(x.iloc[0]),'records':records,
        'retrieval':{'strategy':'bounded_operational_links_and_same_vendor_candidates','truncated':truncated,'complete_required_evidence_verified':False},
        'numeric_explanation':contributions(model,x,info,p,predicted),
        'limits':['Synthetic producer evaluation; no real-company or legal validation.','Predicted family is a hypothesis, not a confirmed cause.',
            'Bounded retrieved records may be incomplete.','LLM and legislative justification are deferred to System2.']}
    evidence.assert_no_answers(result)
    return result


def router(root):
    api=APIRouter(prefix='/api/payables-model-v2')
    def serve(fn,*args):
        try:return fn(root,*args)
        except KeyError as exc:raise HTTPException(503,'V2 rapor yapısı doğrulanamadı.') from exc
        except LookupError as exc:raise HTTPException(404,str(exc)) from exc
        except (OSError,ValueError,TypeError) as exc:raise HTTPException(503,'V2 model veya kanıtları doğrulanamadı.') from exc
    @api.get('/report')
    def report():return serve(pipeline.verify)
    @api.get('/cases')
    def cases(source:Literal['synb2b','finrca']='synb2b',
              family:Literal['all','normal','invoice_repeat','payment_validity','payment_balance','account_matching','outside','insufficient_evidence']='all',
              outcome:Literal['all','alarms','tp','normal_fp','outside_alarm','fn','wrong_family','gained','lost','gained_type','lost_type']='alarms',
              page:int=Query(1,ge=1,le=10000),limit:int=Query(8,ge=1,le=100)):
        return serve(listing,source,family,outcome,page,limit)
    @api.get('/system2-packet/{cohort}/{identity}')
    def handoff(cohort:str=ApiPath(...,max_length=40),identity:str=ApiPath(...,max_length=120)):
        return serve(packet,cohort,identity)
    return api
