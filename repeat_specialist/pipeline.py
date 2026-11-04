"""Register -> six binary fits -> model lock -> calibration -> freeze -> tests -> prediction lock -> evaluation."""
import argparse
from datetime import datetime,timezone
import importlib.util
import importlib.metadata
from pathlib import Path
import time

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from finrca_benchmark.core import read,sha,write_once
from finrca_benchmark import source
from invoice_benchmark.features import RAW_FIELDS
from joint_finance_v2 import features as context
from payables_model import pipeline as v1,features as local
from payables_model_v3 import pipeline as previous
from payables_model_v2.preprocessing import EmptyColumnFiller
from . import core,metrics

OWN_CODE=['repeat_specialist/'+name+'.py' for name in ('__init__','core','metrics','pipeline')]


def paths(root):
    root=Path(root).resolve(); return root,root/'outputs'/core.VERSION


def prepare(root):
    root,out=paths(root)
    if out.exists(): raise FileExistsError('preserve_registered_experiment')
    previous.verify(root)
    old=read(root/'outputs/payables_model_v3/plan.json')
    training=root/'outputs/payables_model_v3/training.parquet'
    tm=read(training.with_suffix('.json'))
    if sha(training)!=tm['sha256'] or tm['rows']!=360000: raise ValueError('training_snapshot_mismatch')
    reused={}
    for seed in core.SEEDS:
        for learner in ('catboost','hgb'):
            info=read(root/'outputs/payables_model_v3/fits'/f'rhythm_{learner}_{seed}.json')
            if len(info['features'])!=264: raise ValueError('matched_feature_budget_mismatch')
            previous.load(root,info); reused[f'multiclass_{learner}_{seed}']=info
        info=previous.control(root,'v1_hgb_fixed',seed)
        model=previous.load(root,info)
        if list(map(int,model.classes_))!=list(range(6)): raise ValueError('legacy_reference_class_order_mismatch')
        info['classes']=list(range(6)); reused[f'reference_v1_hgb_{seed}']=info
    for seed in core.CALIBRATION+core.TEST:
        if list((root/'outputs').glob(f'*/worlds/synb2b_{seed}')): raise ValueError('world_seed_already_used')
    sources={str(p.relative_to(root)).replace('\\','/'):sha(p) for p in [training,training.with_suffix('.json'),
        root/'outputs/payables_model_v3/plan.json',root/'outputs/payables_model_v3/freeze.json']}
    sources.update({info['path']:info['model_sha256'] for info in reused.values()})
    codes={**old['code_sha256'],**{name:sha(root/name) for name in OWN_CODE}}
    write_once(out/'plan.json',{'version':core.VERSION,'created_at':datetime.now(timezone.utc).isoformat(),
        'code_sha256':codes,'source_sha256':sources,'reused':reused,'features':old['features'],
        'training_rows':360000,'fits':list(core.fits()),'parameters':core.PARAMETERS,
        'training_seeds':core.SEEDS,'calibration_seeds':core.CALIBRATION,'test_seeds':core.TEST,
        'world_rows':core.WORLD_ROWS,'fraud_rate':core.FRAUD_RATE,
        'generator_sha256':old['synb2b_generator_sha256'],
        'primary_contrast':'binary_catboost minus matched multiclass_catboost repeat-vs-rest AP; all runs retained',
        'secondary_contrast':'binary_hgb minus matched multiclass_hgb; V1 HGB is a different-capacity/training reference',
        'training':'Same360000 rows,264 numeric columns and cohort weights as V3; binary target original class==1. All other classes, including outside and account_matching, remain negatives. No raw IDs, answer metadata, new features, oversampling, class weights, search or early stopping. Six new fits; three seeds. Binary and multiclass losses have different capacity/compute; not an equal-compute comparison.',
        'calibration':'After every model fixed:3 fresh50000-row networks. Each model gets one >= cutoff maximizing equal-world repeat recall subject to repeat precision>=.90 and>=10TP in EVERY calibration world; tie mean precision then higher cutoff. No feasible point -> null cutoff and no alerts, no relaxed F1 fallback. This is threshold choice, not probability calibration.',
        'gates':'Every model locked before calibration generation; all thresholds frozen before fresh tests; all15 score vectors in all5 worlds locked before test labels parsed. Local process discipline, not external or OS blinding.',
        'acceptance':'All required for primary binaryCat: positive paired AP95% lower; positive paired recall95% lower; mean repeat recall>=.80; precision>=.90 in every test world after averaging training seeds. No automatic promotion, all failures retained.',
        'uncertainty':'Average3 training seeds within each world, then paired10000-draw percentile bootstrap5 world means. Primary AP contrast and descriptive secondary contrasts; no multiple-testing adjustment. Unique250000 test rows, not750000 independent rows.',
        'scope':'Synthetic SynB2B repeat-versus-rest only. Fresh50000-row networks differ in size from older100000-row tests. Same producer, not real hospital, unseen producer, independent institution, legal reasoning or whole ERP validation. Existing V1/V2/V3 models, thresholds and reports remain unchanged. New procurement-control V2 dataset is not mixed into this ML task.',
        'versions':{name:importlib.metadata.version(name) for name in ('numpy','pandas','catboost','scikit-learn')}})
    print('Registered six binary fits; fresh calibration and tests closed',flush=True)


def registered(root):
    root,out=paths(root); plan=read(out/'plan.json')
    v1.check_files(root,plan['code_sha256']); v1.check_files(root,plan['source_sha256'])
    return root,out,plan


def train(root,seed):
    root,out,plan=registered(root)
    if seed not in core.SEEDS: raise ValueError('unregistered_training_seed')
    if (out/'models_lock.json').exists(): raise ValueError('models_already_locked')
    lock=out/f'worker-{seed}.lock'
    with lock.open('x',encoding='utf-8') as handle: handle.write(str(seed))
    try:
        data=pd.read_parquet(root/'outputs/payables_model_v3/training.parquet')
        x=data[plan['features']]; original=data['_target'].to_numpy(int); y=(original==1).astype(int); weights=data['_weight'].to_numpy(float)
        if len(x)!=360000 or set(original)!={0,1,4,5} or not np.isfinite(weights).all() or (weights<=0).any(): raise ValueError('training_budget_or_target_mismatch')
        for name,learner,s in core.fits():
            if s!=seed: continue
            meta=out/'fits'/f'{name}.json'; path=out/'models'/(name+('.cbm' if learner=='catboost' else '.joblib'))
            if meta.exists():
                info=read(meta)
                if info['model_sha256']!=sha(path) or info['plan_sha256']!=sha(out/'plan.json'): raise ValueError('completed_fit_mismatch')
                print('Reused verified completed fit',name,flush=True); continue
            if path.exists(): raise FileExistsError('preserve_partial_model')
            params={**core.PARAMETERS[learner],'random_seed' if learner=='catboost' else 'random_state':seed}
            model=CatBoostClassifier(**params) if learner=='catboost' else Pipeline([('empty',EmptyColumnFiller()),('model',HistGradientBoostingClassifier(**params))])
            print('Training',name,flush=True); started=time.perf_counter()
            with threadpool_limits(limits=4):
                model.fit(x,y,sample_weight=weights) if learner=='catboost' else model.fit(x,y,model__sample_weight=weights)
            path.parent.mkdir(parents=True,exist_ok=True)
            model.save_model(path) if learner=='catboost' else joblib.dump(model,path)
            info={'name':name,'learner':learner,'seed':seed,'features':list(x),'parameters':params,'path':path.relative_to(root).as_posix(),
                'model_sha256':sha(path),'plan_sha256':sha(out/'plan.json'),'classes':list(map(int,model.classes_)),
                'rows':len(x),'repeat_rows':int(y.sum()),'seconds':round(time.perf_counter()-started,3)}
            write_once(meta,info); print('Completed',name,info['seconds'],'seconds',flush=True)
    finally: lock.unlink()


def lock_models(root):
    root,out,plan=registered(root); fits=dict(plan['reused'])
    for name,_,_ in core.fits():
        info=read(out/'fits'/f'{name}.json')
        if info['plan_sha256']!=sha(out/'plan.json') or sha(root/info['path'])!=info['model_sha256']: raise ValueError('fit_or_plan_mismatch')
        fits[name]=info
    write_once(out/'models_lock.json',{'plan_sha256':sha(out/'plan.json'),'fits':fits,
        'fit_metadata':{p.relative_to(root).as_posix():sha(p) for p in sorted((out/'fits').glob('*.json'))},'fresh_worlds_generated':False})
    print('All15 models locked before calibration generation',flush=True)


def models_locked(root):
    root,out,plan=registered(root); locked=read(out/'models_lock.json')
    if locked['plan_sha256']!=sha(out/'plan.json'): raise ValueError('model_lock_plan_mismatch')
    v1.check_files(root,locked['fit_metadata']); v1.check_files(root,{info['path']:info['model_sha256'] for info in locked['fits'].values()})
    return root,out,plan,locked


def generate_world(root,seed,role):
    root,out,plan,locked=models_locked(root)
    allowed=core.CALIBRATION if role=='calibration' else core.TEST if role=='test' else []
    if seed not in allowed: raise ValueError('unregistered_world_role')
    if role=='calibration' and (out/'freeze.json').exists(): raise ValueError('calibration_closed')
    freeze=sha(out/'freeze.json') if role=='test' else None
    folder=out/'worlds'/f'synb2b_{seed}'
    if folder.exists():
        verify_world(root,seed,role); print('Verified existing world',seed,flush=True); return
    generator=root/'data/synb2b/raw/generate_synb2b_fraud.py'
    if sha(generator)!=plan['generator_sha256']: raise ValueError('producer_code_mismatch')
    spec=importlib.util.spec_from_file_location('repeat_specialist_producer',generator); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    raw=module.generate(core.WORLD_ROWS,core.FRAUD_RATE,seed,540,datetime(2024,1,1,tzinfo=timezone.utc))
    if len(raw)!=core.WORLD_ROWS or int(raw.fraud_injected.sum())!=750: raise ValueError('world_generation_budget_mismatch')
    folder.mkdir(parents=True)
    raw[['transaction_id',*RAW_FIELDS]].to_parquet(folder/'operational.parquet',index=False)
    raw[['transaction_id','fraud_injected','fraud_topology']].rename(columns={'transaction_id':'case_id','fraud_injected':'y','fraud_topology':'type'}).to_csv(folder/'evaluation_labels.csv',index=False)
    write_once(folder/'generation.json',{'role':role,'seed':seed,'rows':len(raw),'plan_sha256':sha(out/'plan.json'),
        'models_lock_sha256':sha(out/'models_lock.json'),'freeze_sha256':freeze,
        'files':{name:sha(folder/name) for name in ('operational.parquet','evaluation_labels.csv')}})
    print('Generated',role,seed,len(raw),flush=True)


def verify_world(root,seed,role):
    root,out,_,_=models_locked(root); folder=out/'worlds'/f'synb2b_{seed}'; record=read(folder/'generation.json')
    if record['role']!=role or record['seed']!=seed or record['plan_sha256']!=sha(out/'plan.json') or record['models_lock_sha256']!=sha(out/'models_lock.json'):
        raise ValueError('world_role_or_lock_mismatch')
    if role=='test' and record['freeze_sha256']!=sha(out/'freeze.json'): raise ValueError('test_did_not_follow_freeze')
    v1.check_files(folder,record['files']); return folder


def materialize(root,seed,role,modules):
    root,out,plan,_=models_locked(root); folder=verify_world(root,seed,role)
    dest=out/'matrices'/str(seed); file=dest/'features.parquet'
    if (dest/'matrix.json').exists():
        meta=read(dest/'matrix.json')
        if sha(file)!=meta['sha256'] or meta['generation_sha256']!=sha(folder/'generation.json'): raise ValueError('matrix_hash_mismatch')
        return pd.read_parquet(file)
    raw=pd.read_parquet(folder/'operational.parquet'); started=time.perf_counter()
    base=local.combine(context.synb2b(raw,modules),local.syn_local(raw,raw.transaction_id.astype(str)))
    x=previous.augment(base,raw)
    if list(x)!=plan['features'] or len(x)!=core.WORLD_ROWS: raise ValueError('matrix_schema_mismatch')
    dest.mkdir(parents=True,exist_ok=False); x.to_parquet(file)
    write_once(dest/'matrix.json',{'sha256':sha(file),'generation_sha256':sha(folder/'generation.json'),
        'rows':len(x),'features':len(x.columns),'labels_parsed':False,'seconds':round(time.perf_counter()-started,3)})
    print('Materialized',role,seed,flush=True); return x


def score(model,x,info):
    classes=list(map(int,model.classes_))
    if classes!=info['classes'] or 1 not in classes: raise ValueError('class_order_mismatch')
    p=np.asarray(model.predict_proba(x[info['features']]),float)[:,classes.index(1)]
    if p.shape!=(len(x),) or not np.isfinite(p).all() or (p<0).any() or (p>1).any(): raise ValueError('invalid_prediction_scores')
    return p


def calibrate(root):
    root,out,plan,locked=models_locked(root)
    if (out/'freeze.json').exists(): raise FileExistsError('thresholds_already_frozen')
    origin,_=source.pinned(root); modules=source.modules(origin); worlds=[]
    for seed in core.CALIBRATION:
        generate_world(root,seed,'calibration'); x=materialize(root,seed,'calibration',modules)
        y,_=v1.target_labels(out/'worlds'/f'synb2b_{seed}',x.index,'synb2b'); worlds.append((x,y))
    fits={}
    with threadpool_limits(limits=4):
        for name,info in locked['fits'].items():
            model=previous.load(root,info)
            point=metrics.operating_point([(y,score(model,x,info)) for x,y in worlds])
            fits[name]={**info,'operating_point':point,'threshold':point['threshold']}
            print('Calibrated',name,point,flush=True)
    write_once(out/'freeze.json',{'plan_sha256':sha(out/'plan.json'),'models_lock_sha256':sha(out/'models_lock.json'),
        'fits':fits,'test_worlds_exist':False,'calibration_files':{p.relative_to(out).as_posix():sha(p) for seed in core.CALIBRATION for p in
            [out/'worlds'/f'synb2b_{seed}'/'generation.json',out/'matrices'/str(seed)/'features.parquet']}})
    print('Every threshold frozen before test generation',flush=True)


def frozen(root):
    root,out,plan,locked=models_locked(root); record=read(out/'freeze.json')
    if record['plan_sha256']!=sha(out/'plan.json') or record['models_lock_sha256']!=sha(out/'models_lock.json'): raise ValueError('threshold_freeze_mismatch')
    v1.check_files(out,record['calibration_files'])
    for seed in core.CALIBRATION: verify_world(root,seed,'calibration')
    return root,out,plan,record


def predict(root):
    root,out,plan,lock=frozen(root)
    if (out/'prediction_lock.json').exists(): raise FileExistsError('final_predictions_already_locked')
    origin,_=source.pinned(root); modules=source.modules(origin)
    models={name:previous.load(root,info) for name,info in lock['fits'].items()}; artifacts={}
    with threadpool_limits(limits=4):
        for seed in core.TEST:
            generate_world(root,seed,'test'); x=materialize(root,seed,'test',modules)
            folder=out/'worlds'/f'synb2b_{seed}'; target=folder/'predictions.parquet'
            if target.exists():
                meta=read(folder/'prediction.json')
                if sha(target)!=meta['sha256'] or meta['freeze_sha256']!=sha(out/'freeze.json'): raise ValueError('partial_prediction_mismatch')
            else:
                result=pd.DataFrame({name:score(models[name],x,info) for name,info in lock['fits'].items()},index=x.index)
                result.to_parquet(target)
                write_once(folder/'prediction.json',{'sha256':sha(target),'freeze_sha256':sha(out/'freeze.json'),'labels_parsed':False})
            for p in [target,folder/'generation.json',folder/'prediction.json',out/'matrices'/str(seed)/'features.parquet']:
                artifacts[p.relative_to(out).as_posix()]=sha(p)
            print('Predicted without test labels',seed,flush=True)
    write_once(out/'prediction_lock.json',{'freeze_sha256':sha(out/'freeze.json'),'artifacts':artifacts})
    print('All75 score vectors locked before test labels',flush=True)


def evaluate(root):
    root,out,plan,lock=frozen(root); predictions=read(out/'prediction_lock.json')
    if predictions['freeze_sha256']!=sha(out/'freeze.json'): raise ValueError('prediction_freeze_mismatch')
    v1.check_files(out,predictions['artifacts']); worlds=[]
    for seed in core.TEST:
        folder=verify_world(root,seed,'test'); p=pd.read_parquet(folder/'predictions.parquet')
        y,_=v1.target_labels(folder,p.index,'synb2b')
        methods={name:metrics.summary(y,p[name].to_numpy(),info['threshold'],p.index) for name,info in lock['fits'].items()}
        worlds.append({'seed':seed,'records':len(y),'repeat_cases':int(np.sum(y==1)),'methods':methods})
    profiles={name:metrics.mean([w['methods'][f'{name}_{seed}'] for w in worlds for seed in core.SEEDS]) for name in core.PROFILES}
    contrasts={}
    for learner in ('catboost','hgb'):
        contrasts[learner]={}
        for metric in ('average_precision','recall','normal_alarms_per_1000'):
            differences=[float(np.mean([w['methods'][f'binary_{learner}_{s}'][metric]-w['methods'][f'multiclass_{learner}_{s}'][metric] for s in core.SEEDS])) for w in worlds]
            contrasts[learner][metric]=metrics.paired_interval(differences)
    all_world_precision=all(all(w['methods'][f'binary_catboost_{s}']['precision'] is not None for s in core.SEEDS)
        and np.mean([w['methods'][f'binary_catboost_{s}']['precision'] for s in core.SEEDS])>=.90 for w in worlds)
    checks={'primary_ap_lower_positive':contrasts['catboost']['average_precision']['low']>0,
        'primary_recall_lower_positive':contrasts['catboost']['recall']['low']>0,
        'primary_mean_recall_at_least_80':profiles['binary_catboost']['recall']>=.80,
        'primary_each_world_mean_precision_at_least_90':bool(all_world_precision)}
    report={'version':core.VERSION,'generated_at':datetime.now(timezone.utc).isoformat(),'plan_sha256':sha(out/'plan.json'),
        'freeze_sha256':sha(out/'freeze.json'),'prediction_lock_sha256':sha(out/'prediction_lock.json'),
        'training_rows':360000,'unique_test_rows':sum(w['records'] for w in worlds),'unique_repeat_cases':sum(w['repeat_cases'] for w in worlds),
        'training_seeds':core.SEEDS,'profiles':profiles,'contrasts':contrasts,'worlds':worlds,
        'acceptance':{'met':all(checks.values()),'checks':checks,'production_promoted':False},
        'synthetic':True,'real_hospital_validated':False,'expert_validated':False,'legal_validation':False,'scope':plan['scope']}
    write_once(out/'report.json',report)
    dest=root/'docs/benchmarks'/core.VERSION; dest.mkdir(parents=True,exist_ok=False)
    for name in ('plan.json','models_lock.json','freeze.json','prediction_lock.json','report.json'):
        (dest/name).write_bytes((out/name).read_bytes())
    write_once(dest/'publication.json',{'files':{p.name:sha(p) for p in dest.iterdir() if p.is_file()},
        'code_sha256':plan['code_sha256'],'source_sha256':plan['source_sha256'],'raw_test_data_redistributed':False})
    print('Published',core.VERSION,'acceptance',report['acceptance'],flush=True)
    return report


def verify(root):
    root,out,plan,lock=frozen(root); dest=root/'docs/benchmarks'/core.VERSION
    publication=read(dest/'publication.json'); v1.check_files(dest,publication['files'])
    v1.check_files(root,publication['code_sha256']); v1.check_files(root,publication['source_sha256'])
    pred=read(out/'prediction_lock.json'); v1.check_files(out,pred['artifacts'])
    report=read(dest/'report.json')
    if report['plan_sha256']!=sha(out/'plan.json') or report['freeze_sha256']!=sha(out/'freeze.json') or report['prediction_lock_sha256']!=sha(out/'prediction_lock.json'):
        raise ValueError('published_report_lock_mismatch')
    print('Verified',report['unique_test_rows'],'unique test rows; no production promotion',flush=True)


def main():
    p=argparse.ArgumentParser(); p.add_argument('stage',choices=['prepare','train','lock-models','calibrate','predict','evaluate','verify'])
    p.add_argument('--seed',type=int); p.add_argument('--root',default='.')
    a=p.parse_args()
    if a.stage=='train': train(a.root,a.seed)
    else: {'prepare':prepare,'lock-models':lock_models,'calibrate':calibrate,'predict':predict,'evaluate':evaluate,'verify':verify}[a.stage](a.root)


if __name__=='__main__': main()
