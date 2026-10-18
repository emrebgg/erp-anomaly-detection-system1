"""Bounded train-group OOF selection; calibration never selects model family."""
from __future__ import annotations

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

from sales_audit.core import PROFILE, RAW, PARAMETERS as V1_PARAMETERS
from .context import DistributionContext, COLUMNS

PRIMARY = 'selected_single'
CANDIDATES = ['profile_catboost', 'distribution_catboost', 'recall_catboost', 'distribution_lightgbm', 'distribution_extra_trees']
METHODS = ['raw_catboost'] + CANDIDATES + ['mean_boosting', 'mean_all', PRIMARY]
SEEDS = [11, 22, 33]
POINTS = ['calibration_max_f1', 'fixed_half', 'calibration_recall90', 'calibration_precision90']
PARAMETERS = {'catboost': V1_PARAMETERS['catboost'],
    'recall_catboost': {**V1_PARAMETERS['catboost'], 'auto_class_weights': 'SqrtBalanced'},
    'lightgbm': {'n_estimators': 600, 'learning_rate': .04, 'num_leaves': 15, 'min_child_samples': 25,
        'reg_lambda': 3., 'colsample_bytree': .9, 'verbosity': -1, 'n_jobs': 4, 'deterministic': True, 'force_col_wise': True},
    'extra_trees': {'n_estimators': 300, 'min_samples_leaf': 2, 'max_features': .7, 'max_depth': 20, 'n_jobs': 4},
    'oof_folds': 3, 'selection_seed': 11, 'fold_seed': 20261020}


def fit_models(reference, train, seed, legacy=None):
    if not set(reference.ID).issubset(set(train.ID)):
        raise ValueError('Reference contains non-training salespeople')
    context = DistributionContext().fit(reference)
    x, y = context.transform(train), train.label.to_numpy(int)
    models = {}
    if legacy is None:
        models['profile_catboost'] = CatBoostClassifier(random_seed=seed, **PARAMETERS['catboost']).fit(x[PROFILE], y, cat_features=['Prod'])
    else:
        # Final V1 weights/context have the exact same training group and source.
        models.update(legacy['models'])
        context.legacy = legacy['context']
    for name, options in [('distribution_catboost', PARAMETERS['catboost']), ('recall_catboost', PARAMETERS['recall_catboost'])]:
        models[name] = CatBoostClassifier(random_seed=seed, **options).fit(x, y, cat_features=['Prod'])
    categories = sorted(x.Prod.unique())
    lgb_x = x.copy()
    lgb_x['Prod'] = pd.Categorical(lgb_x.Prod, categories=categories)
    models['distribution_lightgbm'] = LGBMClassifier(random_state=seed, **PARAMETERS['lightgbm']).fit(lgb_x, y, categorical_feature=['Prod'])
    numeric = [name for name in COLUMNS if name != 'Prod']
    preprocessing = ColumnTransformer([('product', OneHotEncoder(handle_unknown='ignore', sparse_output=False), ['Prod']),
        ('numeric', SimpleImputer(strategy='median', keep_empty_features=True), numeric)])
    models['distribution_extra_trees'] = make_pipeline(preprocessing,
        ExtraTreesClassifier(random_state=seed, **PARAMETERS['extra_trees'])).fit(x, y)
    return {'context': context, 'models': models, 'categories': categories, 'seed': seed,
        'training_rows': len(train), 'reference_rows': len(reference)}


def predict(bundle, frame, chosen=None):
    x = bundle['context'].transform(frame)
    scores = {'profile_catboost': bundle['models']['profile_catboost'].predict_proba(x[PROFILE])[:, 1]}
    if 'raw_catboost' in bundle['models']:
        scores['raw_catboost'] = bundle['models']['raw_catboost'].predict_proba(x[RAW])[:, 1]
    for name in ['distribution_catboost', 'recall_catboost']:
        scores[name] = bundle['models'][name].predict_proba(x)[:, 1]
    lgb_x = x.copy()
    lgb_x['Prod'] = pd.Categorical(lgb_x.Prod, categories=bundle['categories'])
    scores['distribution_lightgbm'] = bundle['models']['distribution_lightgbm'].predict_proba(lgb_x)[:, 1]
    scores['distribution_extra_trees'] = bundle['models']['distribution_extra_trees'].predict_proba(x)[:, 1]
    scores['mean_boosting'] = np.mean([scores[n] for n in ['distribution_catboost', 'recall_catboost', 'distribution_lightgbm']], axis=0)
    scores['mean_all'] = np.mean([scores[n] for n in CANDIDATES if n != 'profile_catboost'], axis=0)
    if chosen is not None:
        scores[PRIMARY] = scores[chosen].copy()
    if any(not np.isfinite(score).all() for score in scores.values()):
        raise ValueError('Nonfinite V2 sales scores')
    return scores, x


def selection_folds(train):
    return list(StratifiedGroupKFold(n_splits=PARAMETERS['oof_folds'], shuffle=True,
        random_state=PARAMETERS['fold_seed']).split(train, train.label, groups=train.ID))


def choose(scores, y):
    ap = {name: float(average_precision_score(y, scores[name])) for name in CANDIDATES}
    # Stable ties follow the declared list, favoring the simpler V1 profile.
    return max(CANDIDATES, key=lambda name: ap[name]), ap


def precision_cutoff(y, scores):
    precision, _, thresholds = precision_recall_curve(y, scores)
    feasible = np.flatnonzero(precision[:-1] >= .9)
    return float(thresholds[feasible[0]]) if len(feasible) else float(np.nextafter(1., np.inf))
