"""Train-only profiles and bounded-memory scoring. No outcome labels are used."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

NUMERIC = ['log_items', 'log_products', 'log_plants', 'log_shipping_points',
           'log_sold_to_count', 'log_role_count']
COHORT = ['SALESDOCUMENTTYPE', 'SALESORGANIZATION', 'TRANSACTIONCURRENCY']
PAIRS = [('SALESDOCUMENTTYPE', 'CUSTOMERPAYMENTTERMS'),
         ('SALESORGANIZATION', 'TRANSACTIONCURRENCY'),
         ('SALESORGANIZATION', 'SHIPPINGCONDITION'),
         ('customer_id', 'SHIPPINGCONDITION')]
MIN_SUPPORT = 50
REVIEW_FRACTION = .005
KEYS = ('isolation_forest', 'cohort', 'relationships')
NAMES = {'isolation_forest': 'Çok değişkenli Isolation Forest',
         'cohort': 'Benzer siparişlerde sıra dışı büyüklük/çeşitlilik',
         'relationships': 'Eğitimde seyrek alan birliktelikleri',
         'data_quality': 'Yayımlanan tablolarda ilişki/veri eksikliği'}


def categories(frame, columns):
    return frame[columns].astype('string').fillna('<MISSING>')


def matrix(frame):
    values = frame[NUMERIC].to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError('Sales aggregate features must be finite')
    return values


class SalesProfiles:
    def fit(self, train):
        if len(train) < MIN_SUPPORT:
            raise ValueError('Insufficient complete TRAIN orders')
        data = matrix(train)
        self.center = np.median(data, axis=0)
        self.scale = np.maximum(np.median(np.abs(data - self.center), axis=0), .2)
        keys = categories(train, COHORT)
        work = pd.concat([keys, train[NUMERIC]], axis=1)
        grouped = work.groupby(COHORT, observed=True)
        self.cohort_count = grouped.size()
        self.cohort_center = grouped[NUMERIC].median()
        centers = self.cohort_center.reindex(pd.MultiIndex.from_frame(keys)).to_numpy()
        residual = pd.DataFrame(np.abs(data - centers), columns=NUMERIC, index=train.index)
        self.cohort_scale = pd.concat([keys, residual], axis=1).groupby(COHORT, observed=True)[NUMERIC].median().clip(lower=.2)
        self.pairs = []
        for context, target in PAIRS:
            pair = categories(train, [context, target])
            self.pairs.append({'context': context, 'target': target,
                               'joint': pair.groupby([context, target], observed=True).size(),
                               'context_count': pair[context].value_counts(),
                               'target_count': pair[target].value_counts(),
                               'vocabulary': int(pair[target].nunique()) + 1,
                               'n': len(pair)})
        return self

    def transform(self, frame):
        values = matrix(frame)
        key = pd.MultiIndex.from_frame(categories(frame, COHORT))
        count = self.cohort_count.reindex(key).fillna(0).to_numpy()
        center = self.cohort_center.reindex(key).to_numpy(copy=True)
        scale = self.cohort_scale.reindex(key).to_numpy(copy=True)
        supported = count >= MIN_SUPPORT
        center[~supported] = self.center
        scale[~supported] = self.scale
        z = np.abs(values - center) / scale
        cohort_score = np.max(z, axis=1)
        pairs = self.relationship_details(frame)
        relationship_score = np.max(np.column_stack([part['surprisal'] for part in pairs]), axis=1)
        # Raw identifiers and outcomes never become numeric model predictors.
        predictor = np.column_stack([(values - self.center) / self.scale, cohort_score, relationship_score])
        return predictor, cohort_score, relationship_score

    def relationship_details(self, frame):
        result = []
        for spec in self.pairs:
            context, target = spec['context'], spec['target']
            pair = categories(frame, [context, target])
            support = spec['context_count'].reindex(pair[context]).fillna(0).to_numpy()
            joint = spec['joint'].reindex(pd.MultiIndex.from_frame(pair)).fillna(0).to_numpy()
            global_count = spec['target_count'].reindex(pair[target]).fillna(0).to_numpy()
            supported = support >= MIN_SUPPORT
            numerator = np.where(supported, joint, global_count) + .5
            denominator = np.where(supported, support, spec['n']) + .5 * spec['vocabulary']
            result.append({'context': context, 'target': target, 'context_value': pair[context].to_numpy(),
                           'target_value': pair[target].to_numpy(), 'context_train_support': support,
                           'joint_train_support': joint, 'global_backoff': ~supported,
                           'surprisal': -np.log(numerator / denominator)})
        return result

    def cohort_details(self, frame):
        key = pd.MultiIndex.from_frame(categories(frame, COHORT))
        support = self.cohort_count.reindex(key).fillna(0).to_numpy()
        center = self.cohort_center.reindex(key).to_numpy(copy=True)
        scale = self.cohort_scale.reindex(key).to_numpy(copy=True)
        center[support < MIN_SUPPORT] = self.center
        scale[support < MIN_SUPPORT] = self.scale
        return {'support': support, 'center': center, 'scale': scale,
                'standardized_distance': np.abs(matrix(frame) - center) / scale}


def fit_model(train):
    profiles = SalesProfiles().fit(train)
    fit_sample = train.sample(min(100000, len(train)), random_state=20261012)
    predictors, _, _ = profiles.transform(fit_sample)
    detector = IsolationForest(n_estimators=250, max_samples=min(2048, len(fit_sample)), random_state=20261012,
                               n_jobs=4).fit(predictors)
    return {'profiles': profiles, 'isolation_forest': detector, 'features': NUMERIC,
            'model_version': 'salt_sales_profiles_v2', 'fit_labels_used': False}


def score_batches(frame, bundle, batch_size=25000):
    chunks = []
    for start in range(0, len(frame), batch_size):
        batch = frame.iloc[start:start + batch_size]
        predictors, cohort, relationship = bundle['profiles'].transform(batch)
        chunks.append(pd.DataFrame({'isolation_forest': -bundle['isolation_forest'].score_samples(predictors),
                                    'cohort': cohort, 'relationships': relationship}, index=batch.index))
    return pd.concat(chunks) if chunks else pd.DataFrame(columns=KEYS, index=frame.index)


def calibrate(validation_scores):
    """A fixed validation workload budget; ties never expand to the entire cohort."""
    if len(validation_scores) < 100:
        raise ValueError('Insufficient complete validation orders')
    return {key: float(validation_scores[key].quantile(1 - REVIEW_FRACTION, interpolation='higher'))
            for key in KEYS}


def flag_scores(scores, thresholds):
    return pd.DataFrame({key: scores[key].gt(thresholds[key]) for key in KEYS}, index=scores.index)


def ordering_signal(scores, validation_scores):
    """Maximum fixed-validation percentile; a ranking signal, not a probability."""
    ranks = []
    for key in KEYS:
        reference = np.sort(validation_scores[key].to_numpy())
        ranks.append(np.searchsorted(reference, scores[key].to_numpy(), side='right') / len(reference))
    return np.max(np.column_stack(ranks), axis=1)
