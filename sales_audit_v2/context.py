"""Label-free product distributions and quantity-conditioned unit values."""
import numpy as np
import pandas as pd

from sales_audit.core import ProductContext, PROFILE, raw_features

PARAMETERS = {'min_product_support': 5, 'min_conditional_support': 10, 'quantity_bins': 4,
    'log_scale_floor': .10, 'nearest_neighbors': 10, 'log_round_digits': 12}
EXTRA = ['distribution_known', 'log_distribution_support', 'unit_percentile', 'quantity_percentile',
    'unit_iqr_z', 'unit_lower_gap', 'unit_upper_gap', 'nearest_unit_gap', 'neighbor_unit_radius',
    'conditional_known', 'log_conditional_support', 'conditional_unit_gap', 'conditional_unit_z']
COLUMNS = PROFILE + EXTRA


def midrank(sorted_values, values):
    return (np.searchsorted(sorted_values, values, side='left') + np.searchsorted(sorted_values, values, side='right')) / (2 * len(sorted_values))


class DistributionContext:
    def fit(self, reference):
        self.legacy = ProductContext().fit(reference)
        x = raw_features(reference)
        x[['log_unit', 'log_quantity']] = x[['log_unit', 'log_quantity']].round(PARAMETERS['log_round_digits'])
        self.products = {}
        for name, part in x.loc[x.log_unit.notna()].groupby('Prod', sort=True):
            if len(part) < PARAMETERS['min_product_support']:
                continue
            unit, quantity = np.sort(part.log_unit.to_numpy()), np.sort(part.log_quantity.to_numpy())
            lo, q1, median, q3, hi = np.quantile(unit, [.05, .25, .5, .75, .95])
            edges = np.unique(np.quantile(quantity, [.25, .5, .75]))
            bins = np.searchsorted(edges, part.log_quantity.to_numpy(), side='right')
            conditional = {}
            for index in range(len(edges) + 1):
                values = part.log_unit.to_numpy()[bins == index]
                if len(values) >= PARAMETERS['min_conditional_support']:
                    center = np.median(values)
                    scale = max(1.4826 * np.median(np.abs(values - center)), PARAMETERS['log_scale_floor'])
                    conditional[index] = (len(values), float(center), float(scale))
            self.products[str(name)] = {'unit': unit, 'quantity': quantity, 'edges': edges,
                'lo': lo, 'hi': hi, 'median': median, 'scale': max((q3 - q1) / 1.349, PARAMETERS['log_scale_floor']),
                'conditional': conditional}
        return self

    def transform(self, frame):
        result = self.legacy.transform(frame)
        extra = pd.DataFrame(np.nan, index=frame.index, columns=EXTRA)
        for column in ['distribution_known', 'log_distribution_support', 'conditional_known', 'log_conditional_support']:
            extra[column] = 0.
        # Work with positions so arbitrary source indices never align by accident.
        for product, positions in result.groupby('Prod', sort=False).indices.items():
            profile = self.products.get(str(product))
            if profile is None:
                continue
            rows = result.iloc[positions]
            unit = np.round(rows.log_unit.to_numpy(), PARAMETERS['log_round_digits'])
            q = np.round(rows.log_quantity.to_numpy(), PARAMETERS['log_round_digits'])
            values = np.full((len(rows), len(EXTRA)), np.nan)
            values[:, 0] = 1
            values[:, 1] = np.log1p(len(profile['unit']))
            values[:, 2] = midrank(profile['unit'], unit)
            values[:, 3] = midrank(profile['quantity'], q)
            values[:, 4] = (unit - profile['median']) / profile['scale']
            values[:, 5] = unit - profile['lo']
            values[:, 6] = unit - profile['hi']
            # Exact k-neighbor radius from a bounded insertion-point neighborhood.
            reference = profile['unit']
            k = min(PARAMETERS['nearest_neighbors'], len(reference))
            insertion = np.searchsorted(reference, unit)
            indices = insertion[:, None] + np.arange(-k, k + 1)[None, :]
            valid = (indices >= 0) & (indices < len(reference))
            distance = np.abs(reference[np.clip(indices, 0, len(reference) - 1)] - unit[:, None])
            distance[~valid] = np.inf
            values[:, 7] = distance.min(axis=1)
            values[:, 8] = np.partition(distance, k - 1, axis=1)[:, k - 1]
            values[:, 9:11] = 0
            bins = np.searchsorted(profile['edges'], q, side='right')
            for index, (support, center, scale) in profile['conditional'].items():
                mask = bins == index
                values[mask, 9] = 1
                values[mask, 10] = np.log1p(support)
                values[mask, 11] = unit[mask] - center
                values[mask, 12] = (unit[mask] - center) / scale
            # Missing inputs must not look like an extreme upper percentile/bin.
            values[~np.isfinite(unit), 2] = np.nan
            values[~np.isfinite(q), 3] = np.nan
            values[~np.isfinite(q), 9] = 0
            values[~np.isfinite(q), 10] = 0
            values[~np.isfinite(q), 11:13] = np.nan
            values[~np.isfinite(values)] = np.nan
            extra.iloc[positions] = values
        return pd.concat([result, extra], axis=1)[COLUMNS]
