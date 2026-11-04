"""Full-ledger capacity policies and exact-equivalence indexing benchmark."""
from pathlib import Path
import time
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from threadpoolctl import threadpool_limits
from finrca_benchmark import source
from finrca_benchmark.core import read, sha, write_once
from finrca_discovery.enumerate import enumerate_roots
from joint_finance_v2.pipeline import locked as old_locked
from .common import register, capacity_mask, save_report, checked
from .fast_finrca import finrca
from .sampling import stratified_sample
from .worlds import generate


def score(folder, model, modules, ledger_id):
    routes=enumerate_roots(folder/'full')
    t=time.perf_counter()
    with threadpool_limits(limits=4):
        x,audit=finrca(folder/'full',routes,ledger_id,modules)
        scores=model.predict_proba(x)[:,1]
    if not np.isfinite(scores).all(): raise ValueError('Nonfinite operational score')
    rows=pd.DataFrame(routes).set_index('case_id'); rows['score']=scores
    return rows,x,audit,time.perf_counter()-t


def run(root):
    root=Path(root).resolve(); _,parent,_,frozen=old_locked(root)
    info=frozen['models']['joint_catboost']
    origin,_=source.pinned(root); model_path=(parent/info['filename']).relative_to(root).as_posix()
    folder,plan=register(root,'operations',{'calibration_seeds':[2026102551],'test_seeds':[2026102552],
        'model_path':model_path,'old_threshold':info['threshold'],
        'policies':['old_threshold','calibrated_5pct','capacity_1pct','capacity_5pct'],
        'sampling':{'per_stratum':100,'seed':2026102159,'strata':'entity_type x calibrated_5pct alarm'},
        'scope':'Two fresh synthetic ledgers; no supplied-case routes used for prediction. Unannotated roots unknown.',
        'acceptance':'Capacity queues obey ceil(fraction * population); report known-case detection tradeoff. Whole-ledger P/R require independent human labels.'},
        [model_path, (parent/'freeze.json').relative_to(root).as_posix(), (origin/'config.yaml').relative_to(root).as_posix(),
         (origin/'download_manifest_routing_v2.json').relative_to(root).as_posix()])
    if (folder/'report.json').exists(): return read(folder/'report.json')
    modules=source.modules(origin); model=CatBoostClassifier().load_model(root/model_path)
    if not (folder/'freeze.json').exists():
        cal=generate(root,folder,'finrca',plan['calibration_seeds'][0],'calibration')
        rows,_,audit,seconds=score(cal,model,modules,'finrca_ledger_'+str(plan['calibration_seeds'][0]))
        rows.to_parquet(folder/'calibration.parquet')
        # Quantile is learned from the WHOLE operational population, without case labels.
        ranked=np.sort(rows.score.to_numpy())[::-1]
        cut=float(ranked[int(np.ceil(.05*len(rows)))-1])
        write_once(folder/'freeze.json',{'plan_sha256':sha(folder/'plan.json'),
            'artifacts':{'calibration.parquet':sha(folder/'calibration.parquet'),
                         f'worlds/finrca_{plan["calibration_seeds"][0]}/generation.json':sha(cal/'generation.json')},
            'model_sha256':sha(root/model_path),'calibrated_5pct_threshold':cut,
            'calibration_records':len(rows),'calibration_seconds':seconds,'calibration_labels_used':False,
            'calibration_actual_alarm_fraction':float(rows.score.ge(cut).mean()),'access_audit':audit})
    freeze=read(folder/'freeze.json'); checked(folder,freeze['artifacts'])
    if not (folder/'prediction_lock.json').exists():
        test=generate(root,folder,'finrca',plan['test_seeds'][0],'test')
        rows,_,audit,seconds=score(test,model,modules,'finrca_ledger_'+str(plan['test_seeds'][0]))
        rows['old_threshold']=rows.score.ge(plan['old_threshold'])
        rows['calibrated_5pct']=rows.score.ge(freeze['calibrated_5pct_threshold'])
        for fraction in [.01,.05]: rows[f'capacity_{int(100*fraction)}pct']=capacity_mask(rows.score,rows.index,fraction)
        rows.to_parquet(folder/'predictions.parquet')
        sample=stratified_sample(rows.reset_index().rename(columns={'primary_entity_type':'entity_type'}),
            100,freeze['calibrated_5pct_threshold'],seed=plan['sampling']['seed'])
        sample.to_csv(folder/'review_template.csv',index=False,encoding='utf-8-sig')
        write_once(folder/'prediction_lock.json',{'plan_sha256':sha(folder/'plan.json'),
            'freeze_sha256':sha(folder/'freeze.json'),'test_labels_parsed':False,'given_case_routes_used':False,
            'test_world_sha256':sha(test/'generation.json'),'seconds':seconds,'access_audit':audit,
            'artifacts':{n:sha(folder/n) for n in ['predictions.parquet','review_template.csv']}})
    lock=read(folder/'prediction_lock.json'); checked(folder,lock['artifacts'])
    rows=pd.read_parquet(folder/'predictions.parquet')
    test=folder/f"worlds/finrca_{plan['test_seeds'][0]}"
    generation=read(test/'generation.json'); checked(test,generation['files_sha256'])
    if sha(test/'generation.json')!=lock['test_world_sha256']: raise ValueError('Test world differs')
    # Only now open case annotations; they never define the operational population.
    routes=read(test/'routes.json'); labels=pd.read_csv(test/'labels.csv').set_index('case_id')
    if labels.index.has_duplicates or set(labels.index)!={r['case_id'] for r in routes}: raise ValueError('Label/route mismatch')
    lookup={(r.primary_entity_type,r.primary_entity_id):i for i,r in rows.iterrows()}
    primary=[lookup[(r['primary_entity_type'].lower(),r['primary_entity_id'])] for r in routes]
    truth=labels.loc[[r['case_id'] for r in routes],'y'].to_numpy(int)
    results=[]
    for policy in plan['policies']:
        mask=rows[policy].to_numpy(bool); known=rows.loc[primary,policy].to_numpy(bool)
        results.append({'policy':policy,'alarms':int(mask.sum()),'review_fraction':float(mask.mean()),
            'known_positive_cases':int(truth.sum()),'known_positive_detected':int((known & (truth==1)).sum()),
            'known_positive_case_detection':float(known[truth==1].mean()),
            'annotated_negative_cases':int((truth==0).sum()),'alarms_on_annotated_negatives':int(known[truth==0].sum()),
            'whole_ledger_precision':None,'whole_ledger_recall':None})
    sample=pd.read_csv(folder/'review_template.csv')
    save_report(root,folder,{'scope':plan['scope'],'operational_roots':len(rows),'policies':results,
        'prediction_seconds':lock['seconds'],'calibration_threshold':freeze['calibrated_5pct_threshold'],
        'annotation_sample_rows':len(sample),'annotation_status':'awaiting_independent_human_labels',
        'by_entity':{k:len(v) for k,v in rows.groupby('primary_entity_type')},
        'limitations':['Case detection is not whole-ledger recall; all other operational roots remain unlabeled.',
            'Budgeting alone does not improve ranking and can sharply reduce known-case detection.',
            'Calibration quantile may drift on new ledgers; exact capacity queues bound workload regardless of scores.']})
    return read(folder/'report.json')


def speed(root):
    root=Path(root).resolve(); old=root/'outputs/finrca_discovery_v1'
    folder,plan=register(root,'speed',{'scope':'Exact equivalence on the previously evaluated ledger, not a fresh accuracy test.',
        'acceptance':'Every feature and score exactly equal; >=2x speed vs recorded original feature+prediction run.',
        'baseline_timing':'Historical same-machine recorded run; not an interleaved repeated timing confidence interval.'},
        [f'outputs/finrca_discovery_v1/{n}' for n in ['plan.json','prediction_lock.json','features.parquet','predictions.parquet']])
    if (folder/'report.json').exists(): return read(folder/'report.json')
    old_plan=read(old/'plan.json'); model=CatBoostClassifier().load_model(root/old_plan['model_path'])
    origin,_=source.pinned(root); modules=source.modules(origin)
    ledger=root/'outputs/joint_finance_v3/worlds/finrca_2026102241'
    rows,x,audit,seconds=score(ledger,model,modules,'finrca_ledger_2026102241')
    reference=pd.read_parquet(old/'features.parquet'); expected=pd.read_parquet(old/'predictions.parquet')
    pd.testing.assert_frame_equal(x,reference,check_exact=True)
    np.testing.assert_array_equal(rows.score.to_numpy(),expected.loc[rows.index,'score'].to_numpy())
    rows.to_parquet(folder/'predictions.parquet')
    write_once(folder/'prediction_lock.json',{'plan_sha256':sha(folder/'plan.json'),
        'artifacts':{'predictions.parquet':sha(folder/'predictions.parquet')},'test_labels_used':False})
    previous=read(old/'prediction_lock.json')['seconds']
    save_report(root,folder,{'records':len(x),'features':len(x.columns),'exact_features':True,'exact_scores':True,
        'old_seconds':previous,'new_seconds':seconds,'speedup':previous/seconds,
        'acceptance_met':previous/seconds>=2,'access_audit':audit,'scope':plan['scope'],
        'limitations':[plan['baseline_timing'],'Existing public source modules remain byte-for-byte unchanged.']})
    return read(folder/'report.json')
