"""Whitelisted base predictors and train-only context aggregates.

Base predictors use only the declared bid/tender fields.  Context aggregates are
fitted once on the training partition and then applied unchanged to calibration
and test rows.  No evaluation-derived count, median, or category is used.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import core

RAW_REQUIRED = (
    'country', 'main_cpv_2', 'tender_year', 'buyer_id', 'bidder_id',
    'lot_bidscount', 'singleb', 'bid_isconsortium', 'bid_issubcontracted',
    'bid_price', 'lot_estimatedprice', 'tender_estimatedprice', 'tender_finalprice',
)
BASE_NUMERIC = (
    'lot_bidscount', 'singleb', 'bid_isconsortium', 'bid_issubcontracted',
    'relative_value', 'log_bid_price', 'log_lot_estimatedprice',
    'log_tender_estimatedprice', 'log_tender_finalprice', 'tender_year',
)
BASE_CATEGORICAL = ('country', 'main_cpv_2')
CONTEXT_COLUMNS = (
    'ctx__supplier_count', 'ctx__buyer_count', 'ctx__supplier_market_diversity',
    'ctx__supplier_missing', 'ctx__buyer_missing',
    'ctx__country_cpv_relative_median', 'ctx__relative_above_country_cpv_median',
    'ctx__relative_missing', 'ctx__country_cpv_median_missing',
)


def _numeric(series):
    return pd.to_numeric(series, errors='coerce').astype(float)


def _boolean(series, fill_missing=False):
    values = series.astype('boolean')
    if fill_missing:
        values = values.fillna(False)
    return values.astype(float)


def clean_bid_count(series):
    values = _numeric(series)
    values = values.mask(values.isin([999999.0, 888888.0]))
    values = values.mask(values > 50.0)
    return values.mask(~np.isfinite(values))


def relative_price(frame):
    first = _numeric(frame['bid_price']) / _numeric(frame['lot_estimatedprice'])
    fallback = _numeric(frame['tender_finalprice']) / _numeric(frame['tender_estimatedprice'])
    value = first.where(first.notna(), fallback)
    value = value.where(value.gt(0.5) & value.lt(1.3))
    return value.mask(~np.isfinite(value))


def _log_positive(series):
    values = _numeric(series)
    value = np.log(values.where(values > 0))
    return value.mask(~np.isfinite(value))


def _validate(frame, *, fitting):
    if not isinstance(frame, pd.DataFrame) or frame.columns.has_duplicates:
        raise ValueError('Feature input must be a dataframe with unique columns')
    missing = sorted(set(RAW_REQUIRED) - set(frame.columns))
    if missing:
        raise ValueError('Feature input is missing columns: ' + ', '.join(missing))
    if fitting and not len(frame):
        raise ValueError('Feature fitting requires training rows')
    if frame.index.has_duplicates:
        raise ValueError('Feature input row index must be unique')


def _numeric_base(frame):
    result = pd.DataFrame(index=frame.index)
    result['lot_bidscount'] = clean_bid_count(frame['lot_bidscount'])
    result['singleb'] = _numeric(frame['singleb'])
    result['bid_isconsortium'] = _boolean(frame['bid_isconsortium'], fill_missing=True)
    result['bid_issubcontracted'] = _boolean(frame['bid_issubcontracted'])
    result['relative_value'] = relative_price(frame)
    result['log_bid_price'] = _log_positive(frame['bid_price'])
    result['log_lot_estimatedprice'] = _log_positive(frame['lot_estimatedprice'])
    result['log_tender_estimatedprice'] = _log_positive(frame['tender_estimatedprice'])
    result['log_tender_finalprice'] = _log_positive(frame['tender_finalprice'])
    result['tender_year'] = _numeric(frame['tender_year'])
    return result


def _category_values(series):
    return series.astype('string')


def _assert_predictors(frame):
    overlap = set(frame.columns) & core.FORBIDDEN_FEATURE_COLUMNS
    if overlap:
        raise ValueError('Forbidden identifiers or labels used as predictors: '
                         + ', '.join(sorted(overlap)))


class BaseFeatures:
    """Numeric whitelist plus training-only one-hot categories."""

    def fit_transform(self, frame):
        if getattr(self, 'fitted_', False):
            raise ValueError('Base feature builder is already fitted')
        _validate(frame, fitting=True)
        self.source_columns_ = list(frame.columns)
        self.categories_ = {}
        for name in BASE_CATEGORICAL:
            values = _category_values(frame[name]).dropna().unique().tolist()
            self.categories_[name] = sorted({str(value) for value in values})
        result = self._transform(frame)
        self.output_columns_ = list(result.columns)
        self.fitted_ = True
        return result

    def _transform(self, frame):
        result = _numeric_base(frame)
        for name in BASE_CATEGORICAL:
            values = _category_values(frame[name])
            for category in self.categories_[name]:
                result[name + '=' + category] = values.eq(category).fillna(False).astype(float)
        result = result.astype(float)
        if hasattr(self, 'output_columns_') and list(result.columns) != list(self.output_columns_):
            raise ValueError('Base feature schema differs from training')
        _assert_predictors(result)
        return result

    def transform(self, frame):
        if not getattr(self, 'fitted_', False):
            raise ValueError('Base feature builder must be fitted before transform')
        _validate(frame, fitting=False)
        if list(frame.columns) != self.source_columns_:
            raise ValueError('Base feature source columns and order must match training')
        return self._transform(frame)


class ContextFeatures:
    """Training-only supplier/buyer counts, supplier diversity, price medians.

    Supplier and buyer identifiers are grouping keys only; they are never model
    predictors.  Unseen keys map to count 0.  An unseen country/CPV pair maps to
    a missing training median and a missing-median flag.
    """

    def fit_transform(self, frame):
        if getattr(self, 'fitted_', False):
            raise ValueError('Context feature builder is already fitted')
        _validate(frame, fitting=True)
        self.source_columns_ = list(frame.columns)
        supplier = frame['bidder_id'].astype('string')
        buyer = frame['buyer_id'].astype('string')
        self.supplier_counts_ = {str(key): int(value) for key, value in supplier.value_counts(dropna=True).items()}
        self.buyer_counts_ = {str(key): int(value) for key, value in buyer.value_counts(dropna=True).items()}

        diversity = frame.groupby(supplier, dropna=True)['main_cpv_2'].nunique(dropna=True)
        self.supplier_market_diversity_ = {str(key): int(value) for key, value in diversity.items()}

        country = frame['country'].astype('string')
        cpv = frame['main_cpv_2'].astype('string')
        relative = relative_price(frame)
        table = pd.DataFrame({'country': country, 'cpv': cpv, 'relative': relative}, index=frame.index)
        table = table.dropna(subset=['country', 'cpv', 'relative'])
        medians = table.groupby(['country', 'cpv'], sort=False)['relative'].median()
        self.relative_medians_ = {(str(c), str(p)): float(value) for (c, p), value in medians.items()}
        self.output_columns_ = list(CONTEXT_COLUMNS)
        self.fitted_ = True
        return self._transform(frame)

    @staticmethod
    def _mapped_count(values, table):
        result = np.zeros(len(values), dtype=float)
        for position, key in enumerate(values):
            if pd.notna(key):
                result[position] = float(table.get(str(key), 0))
        return result

    def _transform(self, frame):
        supplier = frame['bidder_id'].astype('string')
        buyer = frame['buyer_id'].astype('string')
        country = frame['country'].astype('string')
        cpv = frame['main_cpv_2'].astype('string')
        relative = relative_price(frame).to_numpy(dtype=float)

        medians = np.full(len(frame), np.nan, dtype=float)
        for position, (c, p) in enumerate(zip(country, cpv)):
            if pd.notna(c) and pd.notna(p):
                medians[position] = self.relative_medians_.get((str(c), str(p)), np.nan)
        known = np.isfinite(relative) & np.isfinite(medians)
        above = np.full(len(frame), np.nan, dtype=float)
        above[known] = (relative[known] > medians[known]).astype(float)

        result = pd.DataFrame({
            'ctx__supplier_count': self._mapped_count(supplier, self.supplier_counts_),
            'ctx__buyer_count': self._mapped_count(buyer, self.buyer_counts_),
            'ctx__supplier_market_diversity': self._mapped_count(supplier, self.supplier_market_diversity_),
            'ctx__supplier_missing': supplier.isna().astype(float).to_numpy(),
            'ctx__buyer_missing': buyer.isna().astype(float).to_numpy(),
            'ctx__country_cpv_relative_median': medians,
            'ctx__relative_above_country_cpv_median': above,
            'ctx__relative_missing': (~np.isfinite(relative)).astype(float),
            'ctx__country_cpv_median_missing': (~np.isfinite(medians)).astype(float),
        }, index=frame.index)
        result = result.loc[:, list(CONTEXT_COLUMNS)]
        if list(result.columns) != list(self.output_columns_):
            raise ValueError('Context feature schema differs from training')
        _assert_predictors(result)
        return result

    def transform(self, frame):
        if not getattr(self, 'fitted_', False):
            raise ValueError('Context feature builder must be fitted before transform')
        _validate(frame, fitting=False)
        if list(frame.columns) != self.source_columns_:
            raise ValueError('Context feature source columns and order must match training')
        return self._transform(frame)


def matrices(train_frame, other_frame):
    """Fit both feature variants on train only; return base/context matrices."""
    base = BaseFeatures()
    base_train = base.fit_transform(train_frame)
    base_other = base.transform(other_frame)
    context = ContextFeatures()
    context_train = context.fit_transform(train_frame)
    context_other = context.transform(other_frame)
    train_base = base_train
    other_base = base_other
    train_context = pd.concat([base_train, context_train], axis=1)
    other_context = pd.concat([base_other, context_other], axis=1)
    if list(train_context.columns) != list(other_context.columns):
        raise ValueError('Context matrix schema differs between partitions')
    return base, context, {'base': (train_base, other_base), 'context': (train_context, other_context)}
