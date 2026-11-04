"""Immutable V2 search on old calibration, fresh calibration, prospective test."""
import argparse
import importlib.metadata
from pathlib import Path
import subprocess
import sys
import time

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from finrca_benchmark.core import read, sha, write_once
from finrca_benchmark import source
from payables_model import core as v1_core, pipeline as v1, features
from joint_finance_v2 import features as extractor
from . import core, metrics
from .preprocessing import EmptyColumnFiller

OWN_CODE = ['payables_model_v2/' + f + '.py' for f in ['__init__', 'core', 'metrics', 'worlds', 'pipeline', 'preprocessing']]
CLASSES = v1_core.CLASSES


def paths(root):
    root = Path(root).resolve()
    return root, root / 'outputs' / core.VERSION


def prepare(root):
    root, out = paths(root)
    if (out / 'plan.json').exists(): raise FileExistsError('Preserve V2 registration')
    _, previous, old_plan = v1.registered(root)
    v1.verify(root)
    files = ['plan.json', 'freeze.json', 'report.json']
    files += [f'matrices/{k}_{s}/features.parquet' for k, s in v1_core.cohorts('calibration')]
    files += [f'worlds/{k}_{s}/generation.json' for k, s in v1_core.cohorts('calibration')]
    files += [f'worlds/{k}_{s}/evaluation_labels.csv' for k, s in v1_core.cohorts('calibration')]
    for kind, seed in core.cohorts('calibration') + core.cohorts('test'):
        if list((root / 'outputs').glob(f'*/worlds/{kind}_{seed}')):
            raise ValueError('Unused V2 seeds required')
    recovered=[]
    recovery=root/'outputs/payables_model_v2_attempt1_20261021'
    recovery_sources={}
    if recovery.exists():
        failed_plan=read(recovery/'plan.json')
        if (recovery/'selection.json').exists() or (recovery/'freeze.json').exists():raise ValueError('Only a pre-selection failed attempt may be repaired')
        snapshot=recovery/'source_snapshot/pipeline.py'
        if sha(snapshot)!=failed_plan['code_sha256']['payables_model_v2/pipeline.py']:raise ValueError('Original runner snapshot differs')
        if failed_plan['parameters']!=core.PARAMETERS or failed_plan['profiles']!=core.PROFILES or failed_plan['roles']!={role:[list(v) for v in core.cohorts(role)] for role in ['calibration','test']}:
            raise ValueError('Repair cannot alter fixed search, budgets or fresh roles')
        for name,checksum in failed_plan['code_sha256'].items():
            if name!='payables_model_v2/pipeline.py' and sha(root/name)!=checksum:raise ValueError('Unrelated code changed during HGB repair')
        v1.check_files(root,failed_plan['source_sha256'])
        recovery_sources[recovery.relative_to(root).as_posix()+'/plan.json']=sha(recovery/'plan.json')
        recovery_sources[snapshot.relative_to(root).as_posix()]=sha(snapshot)
        allowed={f[0] for f in core.fits()}
        for path in sorted((recovery/'fits').glob('*.json')):
            info=read(path)
            if info['name'] not in allowed or info['learner']!='catboost' or info['plan_sha256']!=sha(recovery/'plan.json') or sha(recovery/info['filename'])!=info['model_sha256']:
                raise ValueError('Only unchanged completed preregistered CatBoost fits may carry forward')
            v1.check_files(recovery,info['development_artifacts'])
            recovered.append(info)
            for p in [path,recovery/info['filename'],*[recovery/f for f in info['development_artifacts']]]:
                recovery_sources[p.relative_to(root).as_posix()]=sha(p)
    write_once(out / 'plan.json', {'version': core.VERSION, 'profiles': core.PROFILES, 'parameters': core.PARAMETERS,
        'fits': list(core.fits()), 'classes': CLASSES, 'features': old_plan['features'], 'training_rows': 366750,
        'code_sha256': {**old_plan['code_sha256'], **{f: sha(root / f) for f in OWN_CODE}},
        'source_sha256': {**{f'outputs/{v1_core.VERSION}/{f}': sha(previous / f) for f in files},**recovery_sources},
        'preflight_repair': {'reason':'HGB all-NaN column binning failure after source separation, before HGB fit completed and before any fresh calibration/test generation.',
            'change':'HGB pipeline maps wholly missing training columns to constant0; other missing values remain native. Same248 inputs and no added information. CatBoost fits unchanged.',
            'reused_fixed_fit_names':[i['name'] for i in recovered],'old_plan_sha256':sha(recovery/'plan.json') if recovery.exists() else None},
        'synb2b_generator_sha256': old_plan['synb2b_generator_sha256'],
        'finrca_download_sha256': old_plan['finrca_download_sha256'],
        'roles': {role: core.cohorts(role) for role in ['calibration', 'test']},
        'development': 'V1 calibration worlds, known before V2. V1 tests also known, never called fresh V2 tests. No V1 test rows added to training.',
        'training': 'Same366750 rows and248 inputs. Shared source/cohort-balanced versus source specialists using their source subset with cohort-balanced weights. All methods retain normal and OUTSIDE as separate classes. No new feature engineering or raw identifiers.',
        'budget': '21 base fits: shared CatBoost3; each of3 specialist profiles6. CatBoost600 depth6 trees per prediction; HGB200 iterations. Fixed budgets, not equal compute/capacity. No early stopping or test adaptation. SqrtBalanced only in named arm.',
        'execution': 'Training seeds may execute concurrently,4 threads per fit and separate artifact names. Selection only after every fixed fit; no parameter/budget change.',
        'selection': 'Select ONE profile only after all fits. Highest equal-source mean of supported-family AP on V1 calibration, averaging2 worlds and3 training seeds. Tie by minimum source family AP, then fixed profile order. No model refit after selection.',
        'calibration': 'After selection generate3 new worlds per source. Each fit/source gets one cut maximizing mean target recall with precision>=.92 and>=10TP in EACH calibration world; otherwise best macroF1 fallback. No probability calibration claim.',
        'acceptance': 'Selected profile source means target P/R>=.90; SynB2B typed repeat recall>=.80; source mean target AP not below frozen V1 CatBoost; paired world-bootstrap95% lower bound of SynB2B repeat recall improvement>0. All conditions required; no automatic production promotion.',
        'uncertainty': 'Five new worlds per source. Average3 training seeds first; paired bootstrap10000 samples of5 world means, conditional on fixed generators. No per-row IID or independent-company interval.',
        'limits': 'Synthetic same producers, FinRCA primary route supplied and retrospective snapshot, no real/expert/legal/whole-ledger/unseen-source validation. System2 deferred. No mobile work.',
        'versions': {n: importlib.metadata.version(n) for n in ['numpy','pandas','catboost','scikit-learn']}})
    print('Registered V2:21 fits,4 profiles; fresh final seeds held closed', flush=True)
    import shutil
    for original in recovered:
        info=dict(original)
        for relative in [info['filename'],*info['development_artifacts']]:
            target=out/relative;target.parent.mkdir(parents=True,exist_ok=True)
            if target.exists():raise FileExistsError('Do not overwrite carried fit')
            shutil.copyfile(recovery/relative,target)
        info['origin_plan_sha256']=info['plan_sha256'];info['origin_metadata_sha256']=sha(recovery/'fits'/(info['name']+'.json'))
        info['plan_sha256']=sha(out/'plan.json')
        write_once(out/'fits'/(info['name']+'.json'),info)
    print('Carried unchanged completed CatBoost fits:',len(recovered),flush=True)


def registered(root):
    root, out = paths(root); plan = read(out / 'plan.json')
    v1.check_files(root, plan['code_sha256']); v1.check_files(root, plan['source_sha256'])
    return root, out, plan


def probabilities(model, x):
    classes = np.asarray(model.classes_, int)
    if len(set(classes)) != len(classes) or not set(classes) <= set(range(6)):
        raise ValueError('Unsafe native class mapping')
    p = np.asarray(model.predict_proba(x), float)
    result = np.zeros((len(x), 6), float)
    result[:, classes] = p
    return result


def load_model(out, info):
    if sha(out / info['filename']) != info['model_sha256']: raise ValueError('Model checksum differs')
    return CatBoostClassifier().load_model(out / info['filename']) if info['learner'] == 'catboost' else joblib.load(out / info['filename'])


def development(root):
    previous = Path(root) / 'outputs' / v1_core.VERSION
    values = []
    for kind, seed in v1_core.cohorts('calibration'):
        folder = previous / 'worlds' / f'{kind}_{seed}'
        x = pd.read_parquet(previous / 'matrices' / f'{kind}_{seed}' / 'features.parquet')
        y, _ = v1.target_labels(folder, x.index, kind)
        values.append((kind, seed, x, y))
    return values


def train(root,worker_seed=None):
    root, out, plan = registered(root)
    if (out / 'selection.json').exists() or (out / 'freeze.json').exists(): raise FileExistsError('No refit after selection')
    x, y, weights = v1.training_data(root)
    domains = np.r_[np.repeat('synb2b', 360000), np.repeat('finrca', 6750)]
    if len(domains) != len(x) or set(y[domains == 'synb2b']) != {0,1,4,5}: raise ValueError('Training source boundaries differ')
    dev = development(root)
    with threadpool_limits(limits=4):
        for name, profile, seed, domain in core.fits():
            if worker_seed is not None and seed!=worker_seed:continue
            metadata = out / 'fits' / (name + '.json')
            if metadata.exists():
                info = read(metadata)
                if info['plan_sha256'] != sha(out / 'plan.json'): raise ValueError('Completed fit differs')
                load_model(out, info)
                continue
            mask = np.ones(len(x), bool) if domain == 'shared' else domains == domain
            learner = 'hgb' if profile == 'specialist_hgb' else 'catboost'
            params = {**core.PARAMETERS[learner], 'random_seed' if learner == 'catboost' else 'random_state': seed}
            if profile == 'specialist_balanced_catboost': params['auto_class_weights'] = 'SqrtBalanced'
            model = CatBoostClassifier(**params) if learner == 'catboost' else Pipeline([('empty_columns',EmptyColumnFiller()),('classifier',HistGradientBoostingClassifier(**params))])
            started = time.perf_counter()
            print('Fitting', name, int(mask.sum()), flush=True)
            fit_weights={'sample_weight' if learner=='catboost' else 'classifier__sample_weight':weights[mask]/weights[mask].mean()}
            model.fit(x.loc[mask], y[mask], **fit_weights)
            filename = name + ('.cbm' if learner == 'catboost' else '.joblib')
            if (out / filename).exists(): raise FileExistsError('Preserve partial model')
            model.save_model(out / filename) if learner == 'catboost' else joblib.dump(model, out / filename)
            baseline = x.loc[mask].median().to_numpy(float)
            scores = []
            artifacts = {}
            for kind, ws, cx, cy in dev:
                if domain != 'shared' and kind != domain: continue
                p = probabilities(model, cx)
                destination = out / 'development' / name / f'{kind}_{ws}.parquet'
                destination.parent.mkdir(parents=True, exist_ok=True)
                if destination.exists(): raise FileExistsError('Preserve development prediction')
                pd.DataFrame(p, index=cx.index, columns=CLASSES).to_parquet(destination)
                artifacts[destination.relative_to(out).as_posix()] = sha(destination)
                m = metrics.summary(cy, p, kind, .5)
                scores.append({'kind': kind, 'seed': ws, 'family_macro_ap': m['family_macro_ap'], 'target_ap': m['average_precision']})
            info = {'name':name,'profile':profile,'seed':seed,'domain':domain,'learner':learner,'parameters':params,
                'features':plan['features'],'classes':[int(c) for c in model.classes_], 'filename':filename,
                'model_sha256':sha(out / filename),'plan_sha256':sha(out / 'plan.json'),
                'training_rows':int(mask.sum()),'reference_medians':[float(v) if np.isfinite(v) else None for v in baseline],
                'development':scores,'development_artifacts':artifacts,'seconds':time.perf_counter()-started}
            write_once(metadata,info)
            print('Completed', name, round(info['seconds'],1), scores, flush=True)
            del model
    if worker_seed is not None:
        print('Completed fixed worker seed',worker_seed,flush=True)
        return
    select(root)


def select(root):
    root,out,plan=registered(root)
    if (out/'selection.json').exists():raise FileExistsError('Preserve profile selection')
    for name,_,_,_ in core.fits():
        info=read(out/'fits'/(name+'.json'))
        if info['plan_sha256']!=sha(out/'plan.json') or sha(out/info['filename'])!=info['model_sha256']:raise ValueError('Incomplete or altered development fit')
        v1.check_files(out,info['development_artifacts'])
    candidates = []
    for profile in core.PROFILES:
        means = []
        for kind in core.KINDS:
            values = []
            for seed in core.SEEDS:
                info = read(out/'fits'/(core.fit_name(profile,seed,kind)+'.json'))
                values += [v['family_macro_ap'] for v in info['development'] if v['kind']==kind]
            means.append(float(np.mean(values)))
        candidates.append({'profile':profile,'mean_family_ap':float(np.mean(means)),'minimum_source_family_ap':min(means),'source_family_ap':dict(zip(core.KINDS,means))})
    selected = max(candidates,key=lambda v:(v['mean_family_ap'],v['minimum_source_family_ap'],-core.PROFILES.index(v['profile'])))
    write_once(out/'selection.json',{'version':core.VERSION,'plan_sha256':sha(out/'plan.json'),'selected_profile':selected['profile'],'candidates':candidates})
    print('Selected on development only:', selected, flush=True)


def verify_world(root, folder, role):
    root,out,_=registered(root); record=read(folder/'generation.json')
    if record['role']!=role or record['plan_sha256']!=sha(out/'plan.json'): raise ValueError('World registration differs')
    if role=='test' and record['freeze_sha256']!=sha(out/'freeze.json'): raise ValueError('Test precedes freeze')
    v1.check_files(folder,record['files_sha256'])
    return record


def generate(root,role):
    root,out,_=registered(root)
    for kind,seed in core.cohorts(role):
        folder=out/'worlds'/f'{kind}_{seed}'
        if folder.exists(): verify_world(root,folder,role); continue
        result=subprocess.run([sys.executable,'-X','utf8','-m','payables_model_v2.worlds',kind,str(seed),role,'--root',str(root)],cwd=root,capture_output=True,text=True,encoding='utf8')
        (out/f'generation_{kind}_{seed}.log').write_text(result.stdout+result.stderr,encoding='utf8')
        if result.returncode: raise RuntimeError('Producer failed; retained log '+str(seed))
        print(result.stdout.strip(),flush=True)


def world_frame(root,kind,seed,role,modules):
    root,out,plan=registered(root); folder=out/'worlds'/f'{kind}_{seed}'
    verify_world(root,folder,role)
    destination=out/'matrices'/f'{kind}_{seed}'; path=destination/'features.parquet'
    if (destination/'matrix.json').exists():
        meta=read(destination/'matrix.json')
        if sha(path)!=meta['sha256'] or sha(folder/'generation.json')!=meta['generation_sha256']: raise ValueError('Matrix differs')
        return pd.read_parquet(path),folder
    if kind=='synb2b':
        raw=pd.read_parquet(folder/'operational.parquet'); context=extractor.synb2b(raw,modules)
        local=features.syn_local(raw,context.index)
    else:
        routes=read(folder/'routes.json'); context,_=extractor.finrca(folder/'full',routes,f'finrca_ledger_{seed}',modules)
        local=features.fin_local(folder/'full',routes,context.index)
    x=features.combine(context,local)
    if list(x)!=plan['features']: raise ValueError('V2 input schema differs')
    destination.mkdir(parents=True,exist_ok=False); x.to_parquet(path)
    write_once(destination/'matrix.json',{'sha256':sha(path),'generation_sha256':sha(folder/'generation.json'),'rows':len(x),'labels_parsed':False})
    print('Materialized',role,kind,seed,len(x),flush=True)
    return x,folder


def calibrate(root):
    root,out,plan=registered(root)
    if (out/'freeze.json').exists(): raise FileExistsError('No recalibration')
    selection=read(out/'selection.json')
    if selection['plan_sha256']!=sha(out/'plan.json'): raise ValueError('Selection differs')
    origin,_=source.pinned(root); modules=source.modules(origin)
    data=[]
    for kind,seed in core.cohorts('calibration'):
        x,folder=world_frame(root,kind,seed,'calibration',modules)
        y,_=v1.target_labels(folder,x.index,kind)
        data.append((kind,seed,x,y))
    fits,artifacts={},{}
    with threadpool_limits(limits=4):
        for name,_,_,domain in core.fits():
            info=read(out/'fits'/(name+'.json')); model=load_model(out,info)
            v1.check_files(out,info['development_artifacts'])
            info['operating_points']={}
            for kind in core.KINDS:
                if domain!='shared' and kind!=domain: continue
                worlds=[(y,probabilities(model,x),np.repeat(kind,len(y))) for k,_,x,y in data if k==kind]
                point=metrics.threshold(worlds)
                info['operating_points'][kind]=point
            fits[name]=info
            artifacts[info['filename']]=info['model_sha256']
            artifacts['fits/'+name+'.json']=sha(out/'fits'/(name+'.json'))
            print('Calibrated',name,info['operating_points'],flush=True)
    for p in (out/'matrices').glob('*/*'):
        if p.is_file():artifacts[p.relative_to(out).as_posix()]=sha(p)
    artifacts['selection.json']=sha(out/'selection.json')
    write_once(out/'freeze.json',{'version':core.VERSION,'plan_sha256':sha(out/'plan.json'),'selected_profile':selection['selected_profile'],
        'fits':fits,'artifacts':artifacts,'training_rows':366750,'test_worlds_exist':False})
    print('V2 models, selection and source thresholds frozen before tests',flush=True)


def locked(root):
    root,out,plan=registered(root); frozen=read(out/'freeze.json')
    if frozen['plan_sha256']!=sha(out/'plan.json'): raise ValueError('Freeze registration differs')
    v1.check_files(out,frozen['artifacts'])
    return root,out,plan,frozen


def predict(root):
    root,out,plan,frozen=locked(root)
    if (out/'prediction_lock.json').exists(): raise FileExistsError('No repeated test inference')
    origin,_=source.pinned(root);modules=source.modules(origin)
    learners={name:load_model(out,info) for name,info in frozen['fits'].items()}
    previous=root/'outputs'/v1_core.VERSION; original=read(previous/'freeze.json')
    references={f'{p}_{s}':v1.load_model(previous,original['fits'][f'{p}_{s}']) for p in ['context_catboost','context_hgb'] for s in core.SEEDS}
    artifacts={}
    with threadpool_limits(limits=4):
        for kind,seed in core.cohorts('test'):
            x,folder=world_frame(root,kind,seed,'test',modules)
            result=pd.DataFrame(index=x.index)
            for profile in core.PROFILES:
                for s in core.SEEDS:
                    name=core.fit_name(profile,s,kind); p=probabilities(learners[name],x)
                    result=pd.concat([result,pd.DataFrame(p,index=x.index,columns=[f'{profile}_{s}__'+c for c in CLASSES])],axis=1)
            for key,model in references.items():
                p=v1.probabilities(model,x)
                result=pd.concat([result,pd.DataFrame(p,index=x.index,columns=[f'v1_{key}__'+c for c in CLASSES])],axis=1)
            path=folder/'predictions.parquet'
            if path.exists():raise FileExistsError('Preserve partial test predictions')
            result.to_parquet(path)
            for p in [path,out/'matrices'/f'{kind}_{seed}'/'features.parquet',folder/'generation.json']:
                artifacts[p.relative_to(out).as_posix()]=sha(p)
            print('Locked predictions WITHOUT test label parsing',kind,seed,flush=True)
    write_once(out/'prediction_lock.json',{'version':core.VERSION,'freeze_sha256':sha(out/'freeze.json'),'artifacts':artifacts})
    print('ALL test probabilities locked; evaluator may open labels',flush=True)


def evaluate(root):
    root,out,plan,frozen=locked(root);lock=read(out/'prediction_lock.json')
    if lock['freeze_sha256']!=sha(out/'freeze.json'):raise ValueError('Inference lock differs')
    v1.check_files(out,lock['artifacts']);old=read(root/'outputs'/v1_core.VERSION/'freeze.json');worlds=[]
    for kind,seed in core.cohorts('test'):
        folder=out/'worlds'/f'{kind}_{seed}';verify_world(root,folder,'test');p=pd.read_parquet(folder/'predictions.parquet')
        y,_=v1.target_labels(folder,p.index,kind);methods={}
        for profile in [*core.PROFILES,'v1_context_catboost','v1_context_hgb']:
            for s in core.SEEDS:
                if profile.startswith('v1_'):cut=old['fits'][f'{profile[3:]}_{s}']['threshold']
                else:cut=frozen['fits'][core.fit_name(profile,s,kind)]['operating_points'][kind]['threshold']
                values=p[[f'{profile}_{s}__'+c for c in CLASSES]].to_numpy(float)
                methods[f'{profile}_{s}']=metrics.summary(y,values,kind,cut,p.index)
        worlds.append({'kind':kind,'seed':seed,'records':len(y),'methods':methods})
    profiles={profile:{kind:metrics.mean_metrics([w['methods'][f'{profile}_{s}'] for w in worlds if w['kind']==kind for s in core.SEEDS])
        for kind in core.KINDS} for profile in [*core.PROFILES,'v1_context_catboost','v1_context_hgb']}
    selected=frozen['selected_profile'];deltas={}
    for kind in core.KINDS:
        deltas[kind]={}
        for field in ['target_precision','target_recall','average_precision','family_macro_ap','repeat_typed_recall']:
            values=[]
            for w in worlds:
                if w['kind']!=kind:continue
                def get(profile,s):
                    m=w['methods'][f'{profile}_{s}']
                    return m['families'][0]['typed_recall'] if field=='repeat_typed_recall' else m[field]
                values.append(np.mean([get(selected,s)-get('v1_context_catboost',s) for s in core.SEEDS]))
            deltas[kind][field]=metrics.interval(values)
    acceptance=all(profiles[selected][k]['target_precision'] is not None and profiles[selected][k]['target_precision']>=.9
        and profiles[selected][k]['target_recall']>=.9 and deltas[k]['average_precision']['mean']>=0 for k in core.KINDS)
    acceptance=bool(acceptance and profiles[selected]['synb2b']['families'][0]['typed_recall']>=.8 and deltas['synb2b']['repeat_typed_recall']['low']>0)
    report={'version':core.VERSION,'classes':CLASSES,'selected_profile':selected,'candidate':selected,'display_seed':11,
        'profiles':profiles,'worlds':worlds,'paired_deltas_vs_v1':deltas,'selection':read(out/'selection.json'),
        'fit_count':len(frozen['fits']),'training_rows':366750,'unique_test_records':sum(w['records'] for w in worlds),
        'calibration_records':306750,'acceptance_met':acceptance,'promoted':False,'synthetic':True,'model_predicts_family':True,
        'system2_used':False,'mobile_work':False,'real_data_or_expert_required_for_this_experiment':False,
        'real_company_validated':False,'legal_validation':False,'scope':plan['limits'],
        'plan_sha256':sha(out/'plan.json'),'freeze_sha256':sha(out/'freeze.json'),'prediction_lock_sha256':sha(out/'prediction_lock.json')}
    write_once(out/'report.json',report);destination=root/'docs/benchmarks'/core.VERSION
    for name in ['plan.json','selection.json','freeze.json','prediction_lock.json','report.json']:
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():raise FileExistsError('Preserve V2 publication')
        target.write_bytes((out/name).read_bytes())
    write_once(destination/'publication.json',{'version':core.VERSION,'metadata_sha256':{n:sha(destination/n) for n in ['plan.json','selection.json','freeze.json','prediction_lock.json','report.json']},
        'code_sha256':plan['code_sha256'],'local_artifacts':{**frozen['artifacts'],**lock['artifacts']},'raw_data_redistributed':False})
    print('Published V2',selected,'acceptance',acceptance,flush=True)
    return report


def verify(root):
    root=Path(root).resolve();folder=root/'docs/benchmarks'/core.VERSION;pub=read(folder/'publication.json')
    v1.check_files(folder,pub['metadata_sha256']);v1.check_files(root,pub['code_sha256']);r=read(folder/'report.json')
    if r['version']!=core.VERSION or r['classes']!=CLASSES or not r['synthetic'] or r['system2_used']:raise ValueError('V2 report contract differs')
    return r


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['prepare','train','select','calibration','calibrate','test','predict','evaluate','verify']);parser.add_argument('--root',default='.');parser.add_argument('--worker-seed',type=int,choices=core.SEEDS)
    args=parser.parse_args()
    if args.phase in ['calibration','test']:generate(args.root,'calibration' if args.phase=='calibration' else 'test')
    elif args.phase=='train':train(args.root,args.worker_seed)
    else:
        result=globals()[args.phase](args.root)
        if result:print(result['version'],flush=True)
