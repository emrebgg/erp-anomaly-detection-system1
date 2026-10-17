"""Five author-family baselines and a fixed cross-fitted stacking classifier."""
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier, StackingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

BASELINES = ['RF', 'LGB', 'XGB', 'CatB', 'SVM']
PRIMARY = 'crossfit_stack'
METHODS = BASELINES + [PRIMARY]
PROPOSED_PARAMETERS = {
    'CatB': {'iterations': 1000, 'depth': 6, 'learning_rate': .04, 'l2_leaf_reg': 3},
    'LGB': {'n_estimators': 600, 'num_leaves': 15, 'learning_rate': .03, 'min_child_samples': 10, 'colsample_bytree': .9},
    'ExtraTrees': {'n_estimators': 400, 'max_features': 1.0, 'min_samples_leaf': 1},
    'SVM': {'C': 10, 'kernel': 'rbf', 'gamma': 'scale', 'probability': True, 'scaling': 'train-fitted StandardScaler inside each fold'},
    'meta': {'class': 'LogisticRegression', 'C': 1, 'max_iter': 2000},
    'crossfit': '5-fold StratifiedGroupKFold; exact input groups never split; OOF base scores fit meta learner',
    'selection': 'No search, tuning, test selection, early stopping, or seed selection',
}


def crossfit_folds(x, y, groups, seed):
    folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed).split(x, y, groups))
    covered = []
    for train, valid in folds:
        if np.intersect1d(groups[train], groups[valid]).size or set(np.unique(y[train])) != {0, 1}:
            raise ValueError('Invalid group-aware cross-fitting fold')
        covered.extend(valid.tolist())
    if sorted(covered) != list(range(len(y))):
        raise ValueError('OOF folds must cover each training row exactly once')
    return folds


def estimator(name, seed, folds=None):
    if name == 'RF':
        return RandomForestClassifier(random_state=seed, n_jobs=4)
    if name == 'LGB':
        return LGBMClassifier(random_state=seed, n_jobs=4, verbosity=-1)
    if name == 'XGB':
        return XGBClassifier(random_state=seed, n_jobs=4)
    if name == 'CatB':
        return CatBoostClassifier(random_state=seed, thread_count=4, verbose=False, allow_writing_files=False)
    if name == 'SVM':
        return SVC(probability=True, random_state=seed)
    if name != PRIMARY or folds is None:
        raise ValueError('Fixed stacking estimator needs precomputed OOF folds')
    members = [
        ('cat', CatBoostClassifier(random_state=seed, thread_count=4, verbose=False, allow_writing_files=False, **PROPOSED_PARAMETERS['CatB'])),
        ('lgb', LGBMClassifier(random_state=seed, n_jobs=4, verbosity=-1, **PROPOSED_PARAMETERS['LGB'])),
        ('extra', ExtraTreesClassifier(random_state=seed, n_jobs=4, **PROPOSED_PARAMETERS['ExtraTrees'])),
        ('svm', make_pipeline(StandardScaler(), SVC(C=10, gamma='scale', probability=True, random_state=seed))),
    ]
    return StackingClassifier(estimators=members, final_estimator=LogisticRegression(C=1, max_iter=2000, random_state=seed),
        cv=folds, stack_method='predict_proba', passthrough=False, n_jobs=1)
