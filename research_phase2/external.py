"""Retrospective cartel reanalysis and first leakage-controlled DataCo experiment."""
from pathlib import Path
import math
import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from finrca_benchmark.core import read, sha, write_once
from cartel_benchmark import data as cartel_data
from cartel_benchmark.features import BaseFeatures
from . import dataco
from .common import register, SEEDS, threshold, measure, save_report, checked
from .robustness import build


def component_groups(frame):
    """Union cartels connected by a nonmissing supplier; never split a component."""
    parent={str(c):str(c) for c in frame.cartel_id.unique()}
    def find(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]]; x=parent[x]
        return x
    owners={}
    for row in frame[['cartel_id','bidder_id']].itertuples(index=False):
        group=str(row.cartel_id)
        if pd.notna(row.bidder_id) and str(row.bidder_id).strip():
            supplier=str(row.bidder_id)
            if supplier in owners:
                a,b=find(group),find(owners[supplier]); parent[max(a,b)]=min(a,b)
            owners[supplier]=group
    return frame.cartel_id.astype(str).map(lambda c:find(c))


def cartel_splits(frame):
    components=component_groups(frame)
    unique=np.array(sorted(components.unique())); np.random.default_rng(2026102157).shuffle(unique)
    n=math.ceil(len(unique)*.2)
    grouped=pd.Series('train',index=frame.index)
    grouped.loc[components.isin(unique[:n])]='test'; grouped.loc[components.isin(unique[n:2*n])]='calibration'
    years=np.sort(frame.tender_year.dropna().unique())
    if len(years)<5: raise ValueError('Not enough years for forward evaluation')
    cal,test=years[int(len(years)*.6)],years[int(len(years)*.8)]
    temporal=pd.Series('train',index=frame.index)
    temporal.loc[frame.tender_year>=cal]='calibration'; temporal.loc[frame.tender_year>=test]='test'
    combined=temporal.copy()
    test_groups=set(components.loc[temporal.eq('test')]); later=set(components.loc[temporal.ne('train')])
    combined.loc[temporal.eq('train') & components.isin(later)]='purged'
    combined.loc[temporal.eq('calibration') & components.isin(test_groups)]='purged'
    return {'supplier_cartel_components':grouped,'forward_time':temporal,'forward_time_components':combined}


def split_audit(frame, roles, cartel=False):
    report={'partitions':{},'overlap':{},'purged_rows':int(roles.eq('purged').sum())}
    for name in ['train','calibration','test']:
        part=frame.loc[roles.eq(name)]
        report['partitions'][name]={'rows':len(part)}
        if cartel:
            report['partitions'][name].update({'cartel_groups':part.cartel_id.nunique(),
                'suppliers':part.bidder_id.nunique(),'year_min':float(part.tender_year.min()) if len(part) else None,
                'year_max':float(part.tender_year.max()) if len(part) else None})
    if cartel:
        for a,b in [('train','calibration'),('train','test'),('calibration','test')]:
            report['overlap'][a+':'+b]={c:len(set(frame.loc[roles.eq(a),c].dropna()) & set(frame.loc[roles.eq(b),c].dropna()))
                                      for c in ['cartel_id','bidder_id']}
    return report


def remove_empty_training_features(parts):
    retained=parts['train'].columns[parts['train'].notna().any()]
    if not len(retained): raise ValueError('No observed training features')
    removed=[c for c in parts['train'] if c not in retained]
    return {p:x.loc[:,retained] for p,x in parts.items()},removed


def experiment(root, kind):
    root=Path(root).resolve()
    source='data/research_2026_10_19/'+('DataCoSupplyChainDataset.csv' if kind=='dataco' else 'cartels_labeled.parquet')
    folder,plan=register(root,kind,{'training_seeds':SEEDS,'learners':['catboost','hgb'],
        'iterations':{'catboost':200,'hgb':100},'source_url':('https://data.mendeley.com/datasets/8gx2fvg2k6/5' if kind=='dataco' else 'https://zenodo.org/records/17595875'),
        'scope':('Order-level suspicion, temporal+customer-disjoint; first local benchmark, not proven fraud.' if kind=='dataco'
                 else 'Retrospective stricter reanalysis of already examined EU data, not a fresh blind external test.'),
        'variants':(['with_payment_type','without_payment_type'] if kind=='dataco' else ['supplier_cartel_components','forward_time','forward_time_components']),
        'threshold_policy':'Calibration precision>=.9 then max recall, otherwise max F1. No test-based model selection.'},[source])
    if (folder/'report.json').exists(): return read(folder/'report.json')
    if kind=='dataco':
        expected=read(root/'data/research_2026_10_19/dataco_download_verification.json')[0]['sha256']
        if sha(root/source)!=expected: raise ValueError('Public DataCo checksum differs')
        frame,source_audit=dataco.prepare_orders(pd.read_csv(root/source,encoding='latin1'))
        roles,time_audit=dataco.temporal_customer_split(frame)
        variants={v:roles for v in plan['variants']}
    else:
        raw,_,_=cartel_data.load_pinned(root); frame,source_audit=cartel_data.filter_frame(raw)
        frame=frame.loc[frame.is_cartel.notna()].copy()
        variants=cartel_splits(frame); time_audit=None
    y=frame['target' if kind=='dataco' else 'is_cartel'].astype(int)
    matrices={}; audits={}; unsupported={}
    for variant,roles in variants.items():
        audits[variant]=split_audit(frame,roles,cartel=kind!='dataco')
        if any(y.loc[roles.eq(p)].nunique()<2 for p in ['train','calibration']):
            unsupported[variant]='Empty or single-class training/calibration after fixed split; no relaxed fallback.'
            continue
        if frame.loc[roles.eq('test')].empty:
            unsupported[variant]='No test rows after strict split'; continue
        if kind=='dataco':
            raw_x=dataco.predictor_frame(frame,variant=='without_payment_type')
            encoder=dataco.encode_fit(raw_x.loc[roles.eq('train')])
            matrices[variant]={p:dataco.encode(raw_x.loc[roles.eq(p)],encoder) for p in ['train','calibration','test']}
        else:
            builder=BaseFeatures(); train=builder.fit_transform(frame.loc[roles.eq('train')])
            matrices[variant]={'train':train.drop(columns='tender_year')}
            for p in ['calibration','test']:
                matrices[variant][p]=builder.transform(frame.loc[roles.eq(p)]).drop(columns='tender_year')
        # Empty numeric columns trigger a binning failure in the installed HGB.
        # Select on TRAIN only, and give both learners exactly the same columns.
        matrices[variant],removed=remove_empty_training_features(matrices[variant])
        audits[variant]['all_missing_training_features_removed']=removed
    models={}; artifacts={}; (folder/'models').mkdir(exist_ok=True)
    if not (folder/'freeze.json').exists():
        for variant,parts in matrices.items():
            roles=variants[variant]
            for learner in ['catboost','hgb']:
                for seed in SEEDS:
                    key=f'{variant}__{learner}_{seed}'; file=f'models/{key}.joblib'; info_file=folder/f'models/{key}.json'
                    if info_file.exists():
                        info=read(info_file); checked(folder,{file:info['sha256']})
                        if info['plan_sha256']!=sha(folder/'plan.json'): raise ValueError('Refit protocol differs')
                    else:
                        print('Fit',kind,key,len(parts['train']),flush=True)
                        model=build('dropout_'+learner,seed)
                        with threadpool_limits(limits=4):
                            model.fit(parts['train'],y.loc[roles.eq('train')])
                            cut=threshold(y.loc[roles.eq('calibration')],model.predict_proba(parts['calibration'])[:,1])
                        joblib.dump(model,folder/file)
                        info={'filename':file,'sha256':sha(folder/file),'threshold':cut,'variant':variant,
                              'learner':learner,'seed':seed,'plan_sha256':sha(folder/'plan.json')}
                        write_once(info_file,info)
                    models[key]=info; artifacts[file]=info['sha256']; artifacts[info_file.relative_to(folder).as_posix()]=sha(info_file)
        write_once(folder/'freeze.json',{'plan_sha256':sha(folder/'plan.json'),'models':models,'artifacts':artifacts,
            'split_audits':audits,'unsupported':unsupported})
    frozen=read(folder/'freeze.json'); checked(folder,frozen['artifacts'])
    if not (folder/'prediction_lock.json').exists():
        locked={}
        for key,info in frozen['models'].items():
            x=matrices[info['variant']]['test']; model=joblib.load(folder/info['filename'])
            with threadpool_limits(limits=4): scores=model.predict_proba(x)[:,1]
            name=key+'.parquet'; pd.DataFrame({'score':scores},index=x.index).to_parquet(folder/name); locked[name]=sha(folder/name)
        write_once(folder/'prediction_lock.json',{'plan_sha256':sha(folder/'plan.json'),'freeze_sha256':sha(folder/'freeze.json'),
            'artifacts':locked,'all_predictions_locked_before_evaluation':True,
            'previously_examined_source':kind!='dataco'})
    checked(folder,read(folder/'prediction_lock.json')['artifacts'])
    results=[]
    for key,info in frozen['models'].items():
        pred=pd.read_parquet(folder/(key+'.parquet'))
        results.append({'method':key,'variant':info['variant'],'learner':info['learner'],'seed':info['seed'],
            'metrics':measure(y.loc[pred.index],pred.score,info['threshold'])})
    summary=[]
    def mean_defined(rows, key):
        values=[r[key] for r in rows if r[key] is not None]
        return float(np.mean(values)) if values else None
    for variant in matrices:
        for learner in ['catboost','hgb']:
            rows=[r['metrics'] for r in results if r['variant']==variant and r['learner']==learner]
            summary.append({'variant':variant,'learner':learner,'test_rows':rows[0]['records'],
                'precision':mean_defined(rows,'precision'),'recall':mean_defined(rows,'recall'),
                'average_precision':mean_defined(rows,'average_precision'),
                'test_positives':rows[0]['positives'],'false_alarms_per_10000_negatives':mean_defined(rows,'false_alarms_per_10000_negatives')})
    save_report(root,folder,{'fits':len(results),'scope':plan['scope'],'source_audit':source_audit,'time_audit':time_audit,
        'split_audits':audits,'unsupported':unsupported,'summary':summary,'results':results,
        'limitations':(['SUSPECTED_FRAUD is suspicion, not independently adjudicated fraud.',
                         'Payment type may be a shortcut; predeclared no-payment-type ablation is reported.',
                         'Customer/time purging changes the population; reported metrics apply only to this held-out task.'] if kind=='dataco' else
                        ['All source data have already been examined; this is retrospective, not a fresh blind confirmation.',
                         'Forward time alone may share suppliers/cartels; overlaps reported explicitly.',
                         'Combined time+component purge can make training infeasible; no weakened split substituted.'])})
    return read(folder/'report.json')
