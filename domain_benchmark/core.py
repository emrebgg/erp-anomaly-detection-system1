"""Fixed learners and matched-capacity representation ablation; no test selection."""
import numpy as np
from catboost import CatBoostClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

SEEDS = [11, 22, 33]
PRIMARY = 'system1_catboost'
PRIMARY_BASELINE = 'raw_hgb'
METHODS = {'synb2b': ['raw_logistic', 'raw_hgb', 'raw_catboost', 'context_hgb', PRIMARY],
    'shill': ['raw_logistic', 'raw_hgb', PRIMARY]}
PARAMETERS = {'catboost': {'iterations': 400, 'depth': 6, 'learning_rate': .05, 'l2_leaf_reg': 3,
    'loss_function': 'Logloss', 'thread_count': 4, 'verbose': False, 'allow_writing_files': False},
    'hgb': {'max_iter': 100, 'learning_rate': .1, 'max_leaf_nodes': 31, 'min_samples_leaf': 20,
        'early_stopping': False, 'l2_regularization': 0},
    'logistic': {'C': 1., 'class_weight': 'balanced', 'max_iter': 2000}}


def transformer(frame, categorical, scale=False):
    numeric = [name for name in frame if name not in categorical]
    pieces = [('numeric', StandardScaler() if scale else 'passthrough', numeric)]
    if categorical:
        pieces.append(('category', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categorical))
    return ColumnTransformer(pieces)


def fit(data, seed):
    train = data['train']
    y, models = data['y'][train], {}
    raw, context = data['raw'].iloc[train], data['context'].iloc[train]
    if raw.isna().any().any() or context.isna().any().any():
        raise ValueError('Unexpected missing benchmark predictors')
    for name in METHODS[data['name']]:
        x = context if name in [PRIMARY, 'context_hgb'] else raw
        categorical = [name for name in data['categorical'] if name in x]
        if name == 'raw_logistic':
            model = make_pipeline(transformer(x, categorical, True), LogisticRegression(random_state=seed, **PARAMETERS['logistic']))
        elif name in ['raw_hgb', 'context_hgb']:
            model = make_pipeline(transformer(x, categorical), HistGradientBoostingClassifier(random_state=seed, **PARAMETERS['hgb']))
        else:
            model = CatBoostClassifier(random_seed=seed, **PARAMETERS['catboost'], cat_features=categorical)
        with threadpool_limits(limits=4):
            models[name] = model.fit(x, y)
    return {'seed': seed, 'models': models, 'train_source_ids': data['source_id'][train]}


def predict(bundle, data, indices):
    result = {}
    for name, model in bundle['models'].items():
        x = data['context'] if name in [PRIMARY, 'context_hgb'] else data['raw']
        with threadpool_limits(limits=4):
            result[name] = model.predict_proba(x.iloc[indices])[:, 1]
    if any(not np.isfinite(x).all() for x in result.values()):
        raise ValueError('Nonfinite domain benchmark scores')
    return result
