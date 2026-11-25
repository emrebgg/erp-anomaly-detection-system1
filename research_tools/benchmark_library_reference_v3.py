"""Frozen development-only comparison of group-held-out reference features."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import pickle
from pathlib import Path
from threading import Event

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, IsolationForest
from sklearn.feature_extraction import DictVectorizer
from sklearn.impute import SimpleImputer
from threadpoolctl import threadpool_limits

from procurement_desktop.dataset_library import analysis, registry
from procurement_desktop.dataset_library.learning import SPECS, fit_select, positive_scores, threshold
from .audit_library_references_v3 import GroupReference, training_rows


def compare(identity):
    entry=registry.spec(identity);cases=registry.load(entry)['cases'];splits=analysis.group_split(cases,entry)
    all_labels=registry.load(entry,labels=True)
    development={cases[i]['id']:all_labels[cases[i]['id']] for s in ('train','calibration') for i in splits[s] if all_labels.get(cases[i]['id']) is not None}
    # Do not retain evaluation targets or pass them to the fitting functions.
    del all_labels
    development_splits={**splits,'evaluation':[]}
    baseline,_=fit_select(cases,entry,development_splits,development,Event())
    ids={s:[i for i in splits[s] if cases[i]['id'] in development] for s in ('train','calibration')}
    y={s:np.array([development[cases[i]['id']] for i in values],dtype=int) for s,values in ids.items()}
    train=[cases[i] for i in ids['train']];cal=[cases[i] for i in ids['calibration']]
    reference=GroupReference(entry).fit(train)
    rows=training_rows(cases,entry,ids['train'])
    vectorizer=DictVectorizer(sparse=False,dtype=np.float32)
    imputer=SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)
    x=imputer.fit_transform(vectorizer.fit_transform(rows));del rows
    v=imputer.transform(vectorizer.transform(reference.transform(cal)))
    candidates={};models={}
    with threadpool_limits(limits=1):
        for name,params in SPECS.items():
            if name=='MeanEnsemble':model={n:models[n] for n in params['members']}
            elif name=='NormalOnlyIsolationForest':
                normal=x[y['train']==0]
                model=IsolationForest(**{**params,'max_samples':min(params['max_samples'],len(normal))}).fit(normal)
            else:
                model=(ExtraTreesClassifier if name=='ExtraTrees' else HistGradientBoostingClassifier)(**params).fit(x,y['train'])
            candidates[name]=threshold(y['calibration'],positive_scores(name,model,v));models[name]=model
        best=max(sorted(candidates),key=lambda n:(candidates[n]['target_80_met'],candidates[n]['f1'],candidates[n]['average_precision'],candidates[n]['precision'],n))
    return {'dataset_id':identity,'input_sha256':entry['input_sha256'],'labels_sha256':entry['labels_sha256'],
        'evaluation_labels_used':False,'evaluation_predictions_computed':False,
        'training_group_out_of_fold_count':5,'training_rows':len(train),'calibration_rows':len(cal),
        'baseline':analysis.wire(baseline),'group_oof':analysis.wire({'method':best,'selection':candidates[best],
            'candidates':candidates,'parameters':deepcopy(SPECS[best]),
            'feature_names':imputer.get_feature_names_out(vectorizer.get_feature_names_out()).tolist(),
            'tree_sha256':sha256(pickle.dumps((models[best],vectorizer,imputer),protocol=5)).hexdigest()})}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(exist_ok=False,parents=True)
    summaries=[]
    for identity in ('synb2b','eu_cartels'):
        result=compare(identity);summaries.append(result)
        (args.output/(identity+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'dataset':identity,'baseline':result['baseline']['selection'],'group_oof':result['group_oof']['selection']}),flush=True)
    (args.output/'summary.json').write_text(json.dumps(summaries,ensure_ascii=False,indent=2),encoding='utf-8')
