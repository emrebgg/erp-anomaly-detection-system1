"""Capacity calibration on unlabelled, baseline-unqueued calibration invoices.

The budget is empirical workload, not false-positive rate or coverage. No
exchangeability claim is made for this chronological company data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_EFFECT = float(np.log(1.15))
BUCKETS = ('1', '2-5', '6-20', '21+')


def _cutoff(values, budget):
    values = np.asarray(values, dtype=float)
    if not len(values):
        # No supported calibration population: abstain rather than invent a cutoff.
        return float('inf')
    capacity = int(np.floor(len(values) * budget))
    # Strict > prevents ties from exceeding the integer capacity.
    return max(MIN_EFFECT, float(np.sort(values)[-(capacity + 1)]))


class InvoicePriceCalibration:
    def __init__(self, budget=0.01):
        if not 0 < budget < 1:
            raise ValueError('budget must be between zero and one')
        self.budget = float(budget)
        self.thresholds = {}
        self.policy = {}

    @staticmethod
    def documents(line_scores):
        frame = line_scores[['invoice_id', 'price_supported', 'price_nonconformity']].copy()
        if frame.loc[frame.price_supported, 'price_nonconformity'].isna().any():
            raise ValueError('Supported price scores cannot be missing')
        frame['price_nonconformity'] = frame.price_nonconformity.where(frame.price_supported)
        result = frame.groupby('invoice_id', sort=False).agg(
            price_nonconformity_max=('price_nonconformity', 'max'),
            price_supported_line_count=('price_supported', 'sum')).reset_index()
        count = result.price_supported_line_count
        result['price_count_bucket'] = np.select(
            [count.eq(1), count.between(2, 5), count.between(6, 20), count.gt(20)],
            list(BUCKETS), default='unsupported')
        return result

    def fit(self, line_scores, baseline_documents):
        if baseline_documents.invoice_id.duplicated().any():
            raise ValueError('Calibration baseline invoice IDs must be unique')
        docs = self.documents(line_scores)
        if not set(docs.invoice_id).issubset(set(baseline_documents.invoice_id)):
            raise ValueError('Calibration baseline is missing invoices')
        docs = docs.merge(baseline_documents[['invoice_id', 'flagged']], on='invoice_id', validate='one_to_one')
        eligible = docs.loc[~docs.flagged & docs.price_supported_line_count.gt(0)]
        global_cutoff = _cutoff(eligible.price_nonconformity_max, self.budget)
        details = []
        for bucket in BUCKETS:
            subset = eligible[eligible.price_count_bucket.eq(bucket)]
            threshold = (_cutoff(subset.price_nonconformity_max, self.budget)
                         if len(subset) >= 200 else global_cutoff)
            self.thresholds[bucket] = threshold
            details.append({'bucket': bucket, 'calibration_invoices': len(subset),
                            'threshold': threshold if np.isfinite(threshold) else None,
                            'global_fallback': len(subset) < 200,
                            'new_alerts': int(subset.price_nonconformity_max.gt(threshold).sum())})
        self.policy = {'budget': self.budget, 'aggregation': 'maximum supported line log-distance per invoice',
                       'population': 'baseline-unflagged calibration invoices with supported positive merchandise prices',
                       'line_count_buckets': list(BUCKETS), 'minimum_bucket_calibration_invoices': 200,
                       'small_bucket_fallback': 'pooled supported unflagged calibration invoices',
                       'minimum_log_effect': MIN_EFFECT, 'strict_comparison': 'score > cutoff; ties underfill capacity',
                       'calibration_invoices': len(eligible), 'buckets': details,
                       'no_supported_calibration': 'abstain; infinite internal threshold serialized as null',
                       'interpretation': 'empirical incremental review capacity, not FPR, precision, recall, or conformal coverage'}
        return self

    def score(self, line_scores):
        if not self.thresholds:
            raise RuntimeError('InvoicePriceCalibration.fit must be called first')
        result = line_scores.copy()
        docs = self.documents(result).set_index('invoice_id')
        thresholds = docs.price_count_bucket.map(self.thresholds).fillna(float('inf'))
        result['price_context_threshold'] = result.invoice_id.map(thresholds).to_numpy()
        result['price_context_flag'] = (result.price_supported
                                        & result.price_nonconformity.gt(result.price_context_threshold))
        # JSON evidence cannot contain infinity. Missing display threshold
        # means abstention; the internal comparison above still uses infinity.
        result['price_context_threshold'] = result.price_context_threshold.where(
            np.isfinite(result.price_context_threshold))
        return result


def enrich_documents(documents, line_scores):
    """Add one auditable price finding without changing inherited findings."""
    result = documents.copy().reset_index(drop=True)
    grouped = line_scores.groupby('invoice_id', sort=False)
    counts = grouped.price_context_flag.sum()
    maxima = grouped.price_nonconformity.max()
    result['price_context_count'] = result.invoice_id.map(counts).fillna(0).astype(int)
    result['price_nonconformity_max'] = result.invoice_id.map(maxima)
    for index in result.index[result.price_context_count.gt(0)]:
        row = result.loc[index]
        result.at[index, 'channels'] = [*row.channels, 'price_context']
        result.at[index, 'findings'] = [*row.findings, {
            'code': 'conditional_price_deviation', 'title': 'Miktar bağlamında alışılmadık fiyat',
            'severity': 'review', 'meaning': 'Pozitif satış fiyatı eğitimde öğrenilen ürün/miktar fiyat bağlamından '
            'kalibrasyon inceleme kapasitesini aşacak ölçüde uzak. İskonto, fiyat değişimi veya hata olabilir; hile etiketi değildir.'}]
        result.at[index, 'flagged'] = True
        result.at[index, 'score'] = max(float(row.score), 0.995)
    return result
