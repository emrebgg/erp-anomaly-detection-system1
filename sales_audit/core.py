"""Train-only product context and salesperson-disjoint sales-report evaluation."""
from __future__ import annotations

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.metrics import precision_recall_curve
from sklearn.model_selection import train_test_split

from general_benchmark.core import empirical_rank

METHODS = ['raw_catboost', 'profile_catboost', 'isolation_forest', 'unit_deviation']
PRIMARY = 'profile_catboost'
SEEDS = [11, 22, 33]
SPLIT_SEED = 20261018
RAW = ['Prod', 'log_quantity', 'log_value', 'log_unit', 'quantity_missing', 'value_missing']
PROFILE = RAW + ['profile_known', 'log_product_support', 'reference_log_unit', 'reference_log_quantity',
    'reference_log_value', 'unit_log_gap', 'unit_abs_z', 'quantity_log_gap', 'value_log_gap']
NUMERIC = [name for name in PROFILE if name != 'Prod']
PARAMETERS = {'catboost': {'iterations': 1000, 'depth': 6, 'learning_rate': .04, 'l2_leaf_reg': 3,
    'loss_function': 'Logloss', 'thread_count': 4, 'verbose': False, 'allow_writing_files': False},
    'isolation_forest': {'n_estimators': 300, 'max_samples': 256, 'n_jobs': 4},
    'reference_min_support': 20, 'log_mad_floor': .10, 'unsupervised_fit_cap': 100000}


def partition(frame, canonical):
    sellers = canonical.groupby('ID', sort=True).label.max()
    rest, test = train_test_split(sellers.index.to_numpy(), test_size=.2, stratify=sellers.to_numpy(), random_state=SPLIT_SEED)
    train, cal = train_test_split(rest, test_size=.25, stratify=sellers.loc[rest].to_numpy(), random_state=SPLIT_SEED + 1)
    roles = {name: canonical.loc[canonical.ID.isin(ids)].copy() for name, ids in [('train', train), ('calibration', cal), ('test', test)]}
    for a, b in [('train', 'calibration'), ('train', 'test'), ('calibration', 'test')]:
        if set(roles[a].ID) & set(roles[b].ID):
            raise ValueError('Salesperson leakage across sales audit roles')
    reference = frame.loc[frame.ID.isin(train)].copy()
    audit = {name: {'rows': len(part), 'positives': int(part.label.sum()), 'salespeople': int(part.ID.nunique()),
        'missing_quantity': int(part.Quant.isna().sum()), 'missing_value': int(part.Val.isna().sum())} for name, part in roles.items()}
    audit.update(reference_rows=len(reference), train_test_shared_salespeople=0, train_calibration_shared_salespeople=0,
        calibration_test_shared_salespeople=0)
    return roles, reference, audit


def raw_features(frame):
    result = pd.DataFrame(index=frame.index)
    result['Prod'] = frame.Prod.astype(str)
    q, v = frame.Quant.to_numpy(float), frame.Val.to_numpy(float)
    result['log_quantity'] = np.sign(q) * np.log1p(np.abs(q))
    result['log_value'] = np.sign(v) * np.log1p(np.abs(v))
    valid = (q > 0) & (v > 0) & np.isfinite(q) & np.isfinite(v)
    unit = np.full(len(frame), np.nan)
    unit[valid] = np.log(v[valid]) - np.log(q[valid])
    result['log_unit'] = unit
    result['quantity_missing'] = np.isnan(q).astype(float)
    result['value_missing'] = np.isnan(v).astype(float)
    return result


class ProductContext:
    def fit(self, reference):
        values = raw_features(reference)
        valid = values.loc[values.log_unit.notna()]
        grouped = valid.groupby('Prod', sort=True)
        table = grouped.agg(support=('log_unit', 'size'), unit=('log_unit', 'median'),
            quantity=('log_quantity', 'median'), value=('log_value', 'median'))
        gaps = (valid.log_unit - valid.Prod.map(table.unit)).abs()
        table['mad'] = gaps.groupby(valid.Prod).median()
        self.table = table.loc[table.support >= PARAMETERS['reference_min_support']].copy()
        return self

    def transform(self, frame):
        result = raw_features(frame)
        result['profile_known'] = result.Prod.isin(self.table.index).astype(float)
        result['log_product_support'] = np.log1p(result.Prod.map(self.table.support).fillna(0))
        for destination, source in [('reference_log_unit', 'unit'), ('reference_log_quantity', 'quantity'), ('reference_log_value', 'value')]:
            result[destination] = result.Prod.map(self.table[source])
        result['unit_log_gap'] = result.log_unit - result.reference_log_unit
        scale = (1.4826 * result.Prod.map(self.table.mad)).clip(lower=PARAMETERS['log_mad_floor'])
        result['unit_abs_z'] = result.unit_log_gap.abs() / scale
        result['quantity_log_gap'] = result.log_quantity - result.reference_log_quantity
        result['value_log_gap'] = result.log_value - result.reference_log_value
        return result[PROFILE]


def fit_suite(reference, labelled_train, seed):
    context = ProductContext().fit(reference)
    features = context.transform(labelled_train)
    models = {}
    for name, columns in [('raw_catboost', RAW), ('profile_catboost', PROFILE)]:
        models[name] = CatBoostClassifier(random_seed=seed, **PARAMETERS['catboost']).fit(features[columns], labelled_train.label, cat_features=['Prod'])
    sample = reference.sample(n=min(len(reference), PARAMETERS['unsupervised_fit_cap']), random_state=seed)
    sample_features = context.transform(sample)
    imputer = SimpleImputer(strategy='median', keep_empty_features=True).fit(sample_features[NUMERIC])
    matrix = imputer.transform(sample_features[NUMERIC])
    forest = IsolationForest(random_state=seed, **PARAMETERS['isolation_forest']).fit(matrix)
    return {'context': context, 'models': models, 'forest': forest, 'imputer': imputer,
        'forest_reference': -forest.score_samples(matrix),
        'unit_reference': sample_features.unit_abs_z.fillna(0).to_numpy(float),
        'fit_reference_rows': len(reference), 'fit_labelled_rows': len(labelled_train), 'seed': seed}


def predict(bundle, frame):
    features = bundle['context'].transform(frame)
    scores = {name: bundle['models'][name].predict_proba(features[columns])[:, 1]
        for name, columns in [('raw_catboost', RAW), ('profile_catboost', PROFILE)]}
    numeric = bundle['imputer'].transform(features[NUMERIC])
    scores['isolation_forest'] = empirical_rank(bundle['forest_reference'], -bundle['forest'].score_samples(numeric))
    scores['unit_deviation'] = empirical_rank(bundle['unit_reference'], features.unit_abs_z.fillna(0).to_numpy(float))
    if any(not np.isfinite(score).all() for score in scores.values()):
        raise ValueError('Nonfinite sales audit score')
    return scores, features


def f1_cutoff(y, scores):
    precision, recall, thresholds = precision_recall_curve(y, scores)
    f1 = np.divide(2 * precision[:-1] * recall[:-1], precision[:-1] + recall[:-1],
        out=np.zeros_like(thresholds), where=(precision[:-1] + recall[:-1]) > 0)
    # Same maximum F1: prefer highest cutoff (fewest reviews), fixed before test.
    return float(thresholds[np.flatnonzero(f1 == f1.max())[-1]])
