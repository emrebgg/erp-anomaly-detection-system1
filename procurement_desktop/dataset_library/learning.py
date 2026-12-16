"""Validation-selected supervised learning; final labels are never consulted."""
from hashlib import sha256
from copy import deepcopy
import pickle

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, IsolationForest
from sklearn.feature_extraction import DictVectorizer
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, precision_recall_curve
from threadpoolctl import threadpool_limits

try:
    from lightgbm import LGBMClassifier
except ImportError:
    LGBMClassifier = None

try:
    from xgboost import XGBClassifier
except ImportError:
    XGBClassifier = None

from .features import OperationalFeatures, partition_key
from .reference import GroupReference, training_rows
from .inspection import METHOD as INSPECTION_METHOD, inspect, training_reference

SEED=2209
SPECS={
    'ExtraTrees':{'n_estimators':160,'min_samples_leaf':2,'max_features':.8,'class_weight':'balanced','n_jobs':1,'random_state':SEED},
    'HistGradientBoosting':{'max_iter':160,'max_leaf_nodes':15,'learning_rate':.06,'l2_regularization':3.,
                           'min_samples_leaf':15,'class_weight':'balanced','early_stopping':False,'random_state':SEED},
    'HistGradientBoostingUnweighted':{'max_iter':200,'max_leaf_nodes':15,'learning_rate':.05,'l2_regularization':3.,
                                     'min_samples_leaf':15,'early_stopping':False,'random_state':SEED},
    'LightGBMUnweighted':{'n_estimators':300,'learning_rate':.04,'num_leaves':15,'min_child_samples':15,
                          'colsample_bytree':.8,'subsample':.8,'subsample_freq':1,'reg_lambda':3.,
                          'random_state':SEED,'n_jobs':1,'verbose':-1},
    'LightGBMBalanced':{'n_estimators':300,'learning_rate':.04,'num_leaves':15,'min_child_samples':15,
                        'colsample_bytree':.8,'subsample':.8,'subsample_freq':1,'reg_lambda':3.,
                        'class_weight':'balanced','random_state':SEED,'n_jobs':1,'verbose':-1},
    'XGBoostUnweighted':{'n_estimators':300,'learning_rate':.04,'max_depth':4,'min_child_weight':8,
                         'subsample':.8,'colsample_bytree':.8,'reg_lambda':5.,'eval_metric':'logloss',
                         'random_state':SEED,'n_jobs':1},
    'XGBoostSqrtBalanced':{'n_estimators':300,'learning_rate':.04,'max_depth':4,'min_child_weight':8,
                           'subsample':.8,'colsample_bytree':.8,'reg_lambda':5.,'eval_metric':'logloss',
                           'random_state':SEED,'n_jobs':1},
    # Larger-capacity GBDTs; offered only where DEEP_DATASETS lists the source.
    'XGBoostDeep':{'n_estimators':600,'learning_rate':.03,'max_depth':8,'min_child_weight':2,
                   'subsample':.8,'colsample_bytree':.5,'reg_lambda':1.,'eval_metric':'logloss',
                   'tree_method':'hist','random_state':SEED,'n_jobs':1},
    'LightGBMDeep':{'n_estimators':1000,'learning_rate':.02,'num_leaves':255,'min_child_samples':10,
                    'colsample_bytree':.4,'subsample':.8,'subsample_freq':1,'reg_lambda':1.,
                    'random_state':SEED,'n_jobs':1,'verbose':-1},
    'NormalOnlyIsolationForest':{'n_estimators':160,'max_samples':1024,'random_state':SEED,'n_jobs':1},
    'MeanEnsemble':{'members':['ExtraTrees','HistGradientBoosting'],'weights':[.5,.5]},
    'HybridGBDTEnsemble':{'members':['LightGBMUnweighted','HistGradientBoostingUnweighted','ExtraTrees'],'weights':[1/3,1/3,1/3]},
}

# Candidates that only join the validation-selected pool for these sources.
# IEEE-CIS has ~30k chronological training rows and ~130 features, where the
# shallow defaults under-fit; other sources keep the frozen V5 candidate pool.
DEEP_SPECS=('XGBoostDeep','LightGBMDeep')
DEEP_DATASETS={'ieee_cis_real'}


def positive_scores(name,model,matrix):
    if name=='NormalOnlyIsolationForest':return -model.score_samples(matrix)
    if name in ('MeanEnsemble','HybridGBDTEnsemble'):return np.mean([positive_scores(n,m,matrix) for n,m in model.items()],axis=0)
    return model.predict_proba(matrix)[:,list(model.classes_).index(1)]


def threshold(y,scores):
    precision,recall,points=precision_recall_curve(y,scores)
    f1=np.divide(2*precision[:-1]*recall[:-1],precision[:-1]+recall[:-1],out=np.zeros(len(points)),where=precision[:-1]+recall[:-1]>0)
    # Higher precision then higher threshold breaks equal F1 ties deterministically.
    feasible=[i for i in range(len(points)) if precision[i]>=.8 and recall[i]>=.8] if min(int(np.sum(y)),len(y)-int(np.sum(y)))>=20 else []
    best=max(feasible or range(len(points)),key=lambda i:(f1[i],precision[i],points[i]))
    return {'threshold':float(points[best]),'f1':float(f1[best]),'precision':float(precision[best]),'recall':float(recall[best]),
            'average_precision':float(average_precision_score(y,scores)),'target_80_met':bool(feasible)}


def fit_select(cases,entry,splits,development_labels,cancelled):
    def checkpoint():
        if cancelled is not None and cancelled.is_set():raise InterruptedError('Tarama durduruldu.')
    checkpoint()
    if any(type(value) is not bool for value in development_labels.values()):raise ValueError('Geliştirme hedefleri kesin ikili etiket olmalı.')
    group_sets={s:{partition_key(cases[i],entry) for i in indices} for s,indices in splits.items()}
    business_sets={s:{cases[i]['group_id'] for i in indices} for s,indices in splits.items()}
    for a,b in (('train','calibration'),('train','evaluation'),('calibration','evaluation')):
        if group_sets[a]&group_sets[b] or business_sets[a]&business_sets[b]:raise ValueError('Öğrenme/doğrulama/değerlendirme grupları kesişiyor.')
    ids={s:[i for i in splits[s] if cases[i]['id'] in development_labels] for s in ('train','calibration')}
    labels={s:np.array([development_labels[cases[i]['id']] for i in indices],dtype=int) for s,indices in ids.items()}
    audit={'state':'insufficient_labels','labels_used_for_training':False,'labels_used_for_threshold':False,
           'evaluation_labels_used_for_selection':False,'protocol':'validation_joint80_then_F1_AP_v5_gbdt_portfolio',
           'development_class_counts':{s:{'positive':int(y.sum()),'negative':int(len(y)-y.sum())} for s,y in labels.items()}}
    if any(min(int(y.sum()),int(len(y)-y.sum()))<5 for y in labels.values()) or min(len(group_sets[s]) for s in ('train','calibration'))<2:
        audit['reason']='Öğrenme ve doğrulamada en az beş pozitif ve beş negatif gerekli.'
        return audit,{}
    train=[cases[i] for i in ids['train']];cal=[cases[i] for i in ids['calibration']]
    recipes=['in_sample_v2']
    if entry['id'] in ('synb2b','eu_cartels'):recipes.append('group_oof_v3')
    candidates={};models={};pipelines={}
    with threadpool_limits(limits=1):
        for recipe in recipes:
            checkpoint()
            reference=(GroupReference if recipe=='group_oof_v3' else OperationalFeatures)(entry).fit(train)
            try:
                rows=training_rows(cases,entry,ids['train'],checkpoint) if recipe=='group_oof_v3' else reference.transform(train)
            except ValueError:
                audit['group_reference_attempt']={'state':'unavailable','reason':'Bağımsız öğrenme referans kovaları yetersiz.'}
                continue
            vectorizer=DictVectorizer(sparse=False,dtype=np.float32)
            imputer=SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)
            x=imputer.fit_transform(vectorizer.fit_transform(rows));del rows
            v=imputer.transform(vectorizer.transform(reference.transform(cal)))
            pipelines[recipe]=(reference,vectorizer,imputer,training_reference(
                imputer.get_feature_names_out(vectorizer.get_feature_names_out()),x))
            pos_tr = max(1, int(labels['train'].sum()))
            neg_tr = max(1, int(len(labels['train']) - pos_tr))
            sqrt_pos_weight = float(np.sqrt(max(1.0, neg_tr / pos_tr)))
            cal_pos = int(labels['calibration'].sum())
            for name,params in SPECS.items():
                checkpoint();key=recipe+'/'+name
                if name.startswith('LightGBM') and LGBMClassifier is None:continue
                if name.startswith('XGBoost') and XGBClassifier is None:continue
                if name=='XGBoostUnweighted' and cal_pos<20:continue
                if name in DEEP_SPECS and entry['id'] not in DEEP_DATASETS:continue
                if name in ('MeanEnsemble','HybridGBDTEnsemble'):
                    if not all((recipe+'/'+m) in models for m in params['members']):continue
                    estimator={n:models[recipe+'/'+n] for n in params['members']}
                elif name=='NormalOnlyIsolationForest':
                    normal=x[labels['train']==0]
                    estimator=IsolationForest(**{**params,'max_samples':min(params['max_samples'],len(normal))}).fit(normal)
                elif name in ('LightGBMUnweighted','LightGBMBalanced','LightGBMDeep'):
                    estimator=LGBMClassifier(**params)
                    estimator.fit(x,labels['train'])
                elif name in ('XGBoostUnweighted','XGBoostDeep'):
                    estimator=XGBClassifier(**params)
                    estimator.fit(x,labels['train'])
                elif name=='XGBoostSqrtBalanced':
                    estimator=XGBClassifier(**{**params,'scale_pos_weight':sqrt_pos_weight})
                    estimator.fit(x,labels['train'])
                else:
                    estimator=(ExtraTreesClassifier if name=='ExtraTrees' else HistGradientBoostingClassifier)(**params)
                    estimator.fit(x,labels['train'])
                checkpoint()
                scores=positive_scores(name,estimator,v)
                candidates[key]=threshold(labels['calibration'],scores);models[key]=estimator
        key=max(sorted(candidates),key=lambda n:(candidates[n]['target_80_met'],candidates[n]['f1'],candidates[n]['average_precision'],candidates[n]['precision'],n))
        recipe,name=key.split('/',1);estimator=models[key];selection=candidates[key]
        reference,vectorizer,imputer,inspection_reference=pipelines[recipe];checkpoint()
        # This function never receives evaluation targets. Predict only after
        # model and threshold have been frozen using development labels.
        scored={};inspections={}
        for offset in range(0,len(splits['evaluation']),4000):
            checkpoint();indices=splits['evaluation'][offset:offset+4000]
            matrix=imputer.transform(vectorizer.transform(reference.transform([cases[i] for i in indices])))
            scores=positive_scores(name,estimator,matrix)
            for i,p in zip(indices,scores):scored[i]=float(p)
            flagged=np.flatnonzero(scores>=selection['threshold'])
            responses=inspect(matrix[flagged],scores[flagged],
                              lambda m:positive_scores(name,estimator,m),inspection_reference,checkpoint)
            for position,fields in zip(flagged,responses,strict=True):
                inspections[indices[int(position)]]={'method':INSPECTION_METHOD,
                    'state':'measured' if fields else 'no_single_field_response','fields':fields,
                    'reference_scope':'selected_recipe_training_matrix_only','fields_tested':len(inspection_reference),
                    'causal':False,'additive':False,'original_records_changed':False}
    audit.update(state='trained',method=name,parameters=deepcopy(SPECS[name]),threshold=selection['threshold'],
                 selected_candidate=key,reference_training=recipe,training_reference_folds=5 if recipe=='group_oof_v3' else None,
                 labels_used_for_training=True,labels_used_for_threshold=True,
                 score_kind='uncalibrated_ranking_score',threshold_operator='>=',
                 train_used=len(train),calibration_used=len(cal),scored_cases=len(scored),
                 selection=dict(selection),candidates={n:dict(v) for n,v in candidates.items()},feature_names=imputer.get_feature_names_out(vectorizer.get_feature_names_out()).tolist(),
                 candidate_model_sha256={n:sha256(pickle.dumps(m,protocol=5)).hexdigest() for n,m in models.items()},
                 reference_sha256=reference.fingerprint(),
                 tree_sha256=sha256(pickle.dumps((estimator,vectorizer,imputer),protocol=5)).hexdigest(),
                 reference_scope='training_only_retrospective_not_temporal_prediction')
    audit['local_inspection']={'method':INSPECTION_METHOD,'inspected_cases':len(inspections),
                              'reference_scope':'selected_recipe_training_matrix_only','causal':False,'additive':False}
    # Consume at the analysis boundary, then persist beside the matching finding.
    audit['_local_inspection']=inspections
    return audit,scored
