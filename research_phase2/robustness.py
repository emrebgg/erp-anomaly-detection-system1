"""Equal-row-budget modality dropout, base fallback and state calibration."""
from pathlib import Path
import time
import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits
from finrca_benchmark import source
from finrca_benchmark.core import read, sha, write_once
from joint_finance_v2 import features as extractor
from joint_finance_v3.pipeline import training_data, targets
from joint_finance_v3.features import groups
from .common import SEEDS, register, threshold, measure, save_report, checked
from .worlds import generate

METHODS = ['standard_catboost','dropout_catboost','dropout_hgb','base_catboost']
STATES = ['full','partial','missing']


def corrupt(frame, state):
    result = frame.copy()
    cols = [c for c in frame if c.startswith('context__')]
    if len(cols) != 72 or state not in STATES:
        raise ValueError('Context schema/state differs')
    if state != 'full':
        result.loc[:,cols if state == 'missing' else cols[::2]] = np.nan
        result['context_observed'] = 0. if state == 'missing' else 1.
    return result


def dropout(frame, seed):
    """Replace context in 25% all-missing and 25% partial rows; same row budget."""
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(frame))
    result = frame.copy()
    for state, positions in [('missing',order[:len(frame)//4]),('partial',order[len(frame)//4:len(frame)//2])]:
        result.iloc[positions] = corrupt(frame.iloc[positions],state).to_numpy()
    return result


def build(method, seed):
    if method.endswith('hgb'):
        return HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=31,learning_rate=.08,
            l2_regularization=1.,early_stopping=False,random_state=seed)
    return CatBoostClassifier(iterations=200,depth=6,learning_rate=.04,loss_function='Logloss',
        random_seed=seed,thread_count=4,verbose=False,allow_writing_files=False)


def run(root):
    root = Path(root).resolve()
    parent = root/'outputs/joint_finance_v3'
    src = read(parent/'plan.json')['source_sha256']
    folder,plan = register(root,'robustness',{'calibration_seeds':[2026102511,2026102512],
        'test_seeds':[2026102531,2026102532],'world_rows':60000,'training_seeds':SEEDS,
        'methods':METHODS,'states':STATES,'catboost_iterations':200,'hgb_iterations':100,
        'dropout':'25% full removal +25% alternating72/2 removal, fixed random rows independent of labels',
        'thresholds':'each availability state separately, calibration precision>=.9 then max recall; fallback max F1',
        'scope':'Joint synthetic-source training; fresh SynB2B worlds only. No real-company guarantee.',
        'acceptance':'Every missing-context dropout CatBoost run precision>=.85 and recall>=.65; full recall loss<=.03 vs standard with same budget.'},
        [*src,'data/synb2b/raw/generate_synb2b_fraud.py'])
    if (folder/'report.json').exists():
        return read(folder/'report.json')
    origin,_=source.pinned(root); modules=source.modules(origin)
    if not (folder/'freeze.json').exists():
        frames=[]; labels=[]
        for seed in plan['calibration_seeds']:
            world=generate(root,folder,'synb2b',seed,'calibration')
            x=extractor.synb2b(pd.read_parquet(world/'operational.parquet'),modules).astype('float32')
            frames.append(x); labels.extend(pd.read_csv(world/'labels.csv').set_index('case_id').loc[x.index,'y'])
        cal=pd.concat(frames,ignore_index=True); yc=np.asarray(labels,int)
        train,y,w=training_data(root); defs=groups(train.columns)
        models={}; artifacts={f'worlds/synb2b_{s}/generation.json':sha(folder/f'worlds/synb2b_{s}/generation.json')
                               for s in plan['calibration_seeds']}; (folder/'models').mkdir(exist_ok=True)
        for seed in SEEDS:
            altered=dropout(train,seed)
            for method in METHODS:
                key=f'{method}_{seed}'; file=f'models/{key}.joblib'; info_file=folder/f'models/{key}.json'
                cols=defs['base'] if method=='base_catboost' else defs['full']
                if info_file.exists():
                    info=read(info_file); checked(folder,{file:info['sha256']})
                    if info['plan_sha256'] != sha(folder/'plan.json'):
                        raise ValueError('Resumed fit protocol differs')
                else:
                    print('Fit robust',key,len(train),len(cols),flush=True); t=time.perf_counter()
                    model=build(method,seed)
                    with threadpool_limits(limits=4):
                        model.fit((altered if method.startswith('dropout') else train)[cols],y,sample_weight=w)
                        cuts={state:threshold(yc,model.predict_proba(corrupt(cal,state)[cols])[:,1]) for state in STATES}
                    joblib.dump(model,folder/file)
                    info={'filename':file,'sha256':sha(folder/file),'columns':cols,'thresholds':cuts,
                          'seconds':time.perf_counter()-t,'plan_sha256':sha(folder/'plan.json')}
                    write_once(info_file,info)
                    del model
                models[key]=info; artifacts[file]=info['sha256']; artifacts[info_file.relative_to(folder).as_posix()]=sha(info_file)
            del altered
        write_once(folder/'freeze.json',{'plan_sha256':sha(folder/'plan.json'),'models':models,
            'artifacts':artifacts,'train_rows':len(train),'calibration_rows':len(cal),'fits':len(models)})
        del train,cal
    frozen=read(folder/'freeze.json'); checked(folder,frozen['artifacts'])
    if not (folder/'prediction_lock.json').exists():
        artifacts={}
        for seed in plan['test_seeds']:
            world=generate(root,folder,'synb2b',seed,'test')
            x=extractor.synb2b(pd.read_parquet(world/'operational.parquet'),modules).astype('float32')
            rows=pd.DataFrame(index=x.index)
            for key,info in frozen['models'].items():
                model=joblib.load(folder/info['filename'])
                with threadpool_limits(limits=4):
                    for state in STATES:
                        rows[key+'__'+state]=model.predict_proba(corrupt(x,state)[info['columns']])[:,1]
            name=f'predictions_{seed}.parquet'; rows.to_parquet(folder/name); artifacts[name]=sha(folder/name)
            artifacts[f'worlds/synb2b_{seed}/generation.json']=sha(world/'generation.json')
        write_once(folder/'prediction_lock.json',{'plan_sha256':sha(folder/'plan.json'),
            'freeze_sha256':sha(folder/'freeze.json'),'test_labels_parsed':False,'artifacts':artifacts})
    checked(folder,read(folder/'prediction_lock.json')['artifacts'])
    results=[]
    for seed in plan['test_seeds']:
        predictions=pd.read_parquet(folder/f'predictions_{seed}.parquet')
        world=folder/f'worlds/synb2b_{seed}'
        checked(world,read(world/'generation.json')['files_sha256'])
        labels=pd.read_csv(folder/f'worlds/synb2b_{seed}/labels.csv').set_index('case_id')
        if labels.index.has_duplicates or set(labels.index)!=set(predictions.index):
            raise ValueError('Robust test label identities differ')
        y=labels.loc[predictions.index,'y'].to_numpy(int)
        for key,info in frozen['models'].items():
            for state in STATES:
                scores=predictions[key+'__'+state].to_numpy()
                results.append({'world':seed,'method':key,'state':state,
                    'state_calibrated':measure(y,scores,info['thresholds'][state]),
                    'fixed_full_threshold':measure(y,scores,info['thresholds']['full'])})
        for train_seed in SEEDS:
            for state in STATES:
                chosen=f'standard_catboost_{train_seed}' if state=='full' else f'base_catboost_{train_seed}'
                info=frozen['models'][chosen]
                results.append({'world':seed,'method':f'availability_fallback_{train_seed}','state':state,
                    'state_calibrated':measure(y,predictions[chosen+'__'+state],info['thresholds'][state])})
    summary=[]
    for method in [*METHODS,'availability_fallback']:
        for state in STATES:
            rows=[r['state_calibrated'] for r in results if r['method'].rsplit('_',1)[0]==method and r['state']==state]
            summary.append({'method':method,'state':state,'precision':float(np.mean([r['precision'] or 0 for r in rows])),
                'recall':float(np.mean([r['recall'] or 0 for r in rows])),
                'average_precision':float(np.mean([r['average_precision'] for r in rows]))})
    accepted=True
    for row in results:
        if row['method'].startswith('dropout_catboost'):
            metrics=row['state_calibrated']
            if row['state']=='missing': accepted &= (metrics['precision'] or 0)>=.85 and metrics['recall']>=.65
            if row['state']=='full':
                other=next(r for r in results if r['world']==row['world'] and r['state']=='full' and
                           r['method']==row['method'].replace('dropout','standard'))
                accepted &= metrics['recall']>=other['state_calibrated']['recall']-.03
    save_report(root,folder,{'fits':frozen['fits'],'unique_test_records':120000,'summary':summary,'results':results,
        'acceptance_met':bool(accepted),'scope':plan['scope'],'decision_coverage':1.,
        'limitations':['Two fresh worlds from one synthetic generator; no unseen real-company performance.',
            'Partial stress removes fixed alternating context fields; other missingness patterns remain untested.',
            'State-calibrated and fixed-full-threshold results are separate; test labels never select cuts.']})
    return read(folder/'report.json')
