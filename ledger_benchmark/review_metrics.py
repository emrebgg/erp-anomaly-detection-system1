"""Fixed review-budget and type metrics; never used to route predictions."""
import numpy as np
import pandas as pd


def wilson_interval(hits, support):
    if support <= 0:
        return [None,None]
    p=hits/support
    z=1.959963984540054
    denominator=1+z*z/support
    center=(p+z*z/(2*support))/denominator
    half=z*np.sqrt(p*(1-p)/support+z*z/(4*support*support))/denominator
    return [float(max(0,center-half)),float(min(1,center+half))]


def review_profile(ids, y, markings, scores, budgets=(100,250,500)):
    ids=np.asarray(ids,dtype=str)
    y=np.asarray(y,int); markings=np.asarray(markings,int); scores=np.asarray(scores,float)
    if not(len(ids)==len(y)==len(markings)==len(scores)) or not np.isfinite(scores).all():
        raise ValueError('Review arrays must align and scores must be finite')
    if len(set(ids))!=len(ids):
        raise ValueError('Review IDs must be unique complete entries')
    order=np.lexsort((ids,-scores))
    types=sorted(set(markings[y==1])-{0})
    rows=[]
    for requested in budgets:
        k=min(int(requested),len(ids))
        if k<=0:
            raise ValueError('Review budgets must be positive and nonempty')
        selected=order[:k]
        hits=int(y[selected].sum())
        per=[]
        for t in types:
            support=int(((markings==t)&(y==1)).sum())
            found=int(((markings[selected]==t)&(y[selected]==1)).sum())
            positions=np.flatnonzero((markings[order]==t)&(y[order]==1))
            per.append({'marking':int(t),'support':support,'detected':found,
                        'recall':found/support,'recall_wilson_95':wilson_interval(found,support),
                        'first_hit_rank':int(positions[0])+1 if len(positions) else None})
        rows.append({'requested_budget':int(requested),'reviewed':k,'true_positive':hits,
                     'false_positive':k-hits,'precision':hits/k,
                     'recall':hits/int(y.sum()) if y.sum() else 0.,
                     'type_coverage':sum(p['detected']>0 for p in per),'types_present':len(types),
                     'macro_type_recall':float(np.mean([p['recall'] for p in per])) if per else None,
                     'per_type':per})
    return rows


def reference_component_ids(lines, entry_ids):
    """Return undirected linked-reference component IDs for complete entries."""
    from .context import _id, _ref
    if 'posting_id' not in lines or 'ref_id' not in lines:
        raise ValueError('Reference clustering requires posting_id and ref_id')
    ids = list(dict.fromkeys(lines.posting_id.map(_id)))
    if any(not value for value in ids):
        raise ValueError('Reference clustering requires nonempty posting IDs')
    parent = {value: value for value in ids}

    def find(value):
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    def union(left, right):
        a, b = find(left), find(right)
        if a != b:
            low, high = sorted((a, b))
            parent[high] = low

    known = set(ids)
    for source, target in zip(lines.posting_id.map(_id), lines.ref_id.map(_ref)):
        if target and target in known:
            union(source, target)
    roots = {value: find(value) for value in ids}
    wanted = [_id(value) for value in entry_ids]
    if len(set(wanted)) != len(wanted) or not set(wanted) <= known:
        raise ValueError('Entry IDs must be unique and present in the supplied lines')
    return np.asarray([roots[value] for value in wanted], dtype=str)


def cluster_confidence(y, pred, clusters, *, seed=20261009, n=1000):
    """Stratified cluster bootstrap for fixed predictions and reference-linked entries.

    Positive-bearing components and negative-only components are resampled
    separately so rare positive components remain represented. Intervals are
    conditional on the model and threshold; they do not include model-selection
    uncertainty or dependence between unlinked entries from the same company.
    """
    y = np.asarray(y, dtype=int)
    pred = np.asarray(pred, dtype=bool)
    clusters = np.asarray(clusters, dtype=str)
    if not (len(y) == len(pred) == len(clusters)) or len(y) == 0:
        raise ValueError('Cluster bootstrap arrays must be nonempty and aligned')
    if not np.isin(y, [0, 1]).all() or not np.unique(y).size == 2:
        raise ValueError('Cluster bootstrap requires both binary outcome classes')
    # One pass to reduce rows to component sufficient statistics. The previous
    # per-component `clusters == key` scan was O(rows × components), which is
    # prohibitive when most journal entries have no reference links.
    _, inverse = np.unique(clusters, return_inverse=True)
    component_count = int(inverse.max()) + 1
    positives_by_component = np.bincount(inverse, weights=y, minlength=component_count).astype(np.int64)
    tp_by_component = np.bincount(inverse, weights=(y & pred), minlength=component_count).astype(np.int64)
    fp_by_component = np.bincount(inverse, weights=((1 - y) & pred), minlength=component_count).astype(np.int64)
    positive = np.flatnonzero(positives_by_component > 0)
    negative = np.flatnonzero(positives_by_component == 0)
    if not len(positive) or not len(negative):
        raise ValueError('Cluster bootstrap requires positive-bearing and negative-only components')
    rng = np.random.default_rng(seed)
    precisions, recalls = [], []
    for _ in range(int(n)):
        sampled_positive = positive[rng.integers(0, len(positive), len(positive))]
        sampled_negative = negative[rng.integers(0, len(negative), len(negative))]
        tp = int(tp_by_component[sampled_positive].sum() + tp_by_component[sampled_negative].sum())
        fp = int(fp_by_component[sampled_positive].sum() + fp_by_component[sampled_negative].sum())
        positive_count = int(positives_by_component[sampled_positive].sum())
        precisions.append(tp / (tp + fp) if tp + fp else 0.0)
        recalls.append(tp / positive_count if positive_count else 0.0)
    return {'method': 'stratified reference-component bootstrap; fixed model and threshold',
            'cluster_scope': 'connected posting_id/ref_id components within the supplied evaluation batch only',
            'components': component_count, 'positive_components': len(positive),
            'negative_only_components': len(negative), 'resamples': int(n),
            'precision': [float(np.quantile(precisions, .025)), float(np.quantile(precisions, .975))],
            'recall': [float(np.quantile(recalls, .025)), float(np.quantile(recalls, .975))]}


def profile_slice_metrics(features, y, scores, threshold):
    """Fixed-threshold score diagnostics on predeclared feature-support slices.

    These are conditional subgroup descriptions, not independently sampled
    company profiles and not model-selection inputs.
    """
    y = np.asarray(y, dtype=int)
    scores = np.asarray(scores, dtype=float)
    if len(features) != len(y) or len(y) != len(scores) or not np.isfinite(scores).all():
        raise ValueError('Profile slice arrays must align and scores must be finite')
    if not np.isin(y, [0, 1]).all():
        raise ValueError('Profile metrics require binary outcomes')
    flags = scores >= float(threshold)
    definitions = {
        'account_unseen': ('account_unseen_mean', lambda x: np.where(x <= 0, 'none', np.where(x >= 1, 'all', 'some'))),
        'user_unseen': ('user_unseen_mean', lambda x: np.where(x <= 0, 'none', np.where(x >= 1, 'all', 'some'))),
        'entry_line_count': ('line_count', lambda x: np.where(x <= 2, '2_or_fewer', np.where(x <= 4, '3_to_4', '5_or_more'))),
        'reference_resolvability': ('context_ref_resolved_count', lambda x: np.where(x <= 0, 'none_resolved', 'at_least_one_resolved')),
    }
    result = {}
    for name, (column, categorize) in definitions.items():
        if column not in features:
            continue
        values = pd.to_numeric(features[column], errors='raise').to_numpy(dtype=float)
        if not np.isfinite(values).all():
            raise ValueError(f'Profile field {column} must be finite')
        groups = categorize(values)
        rows = {}
        for group in sorted(set(groups)):
            mask = groups == group
            positives = int(y[mask].sum())
            tp = int(np.sum((y[mask] == 1) & flags[mask]))
            fp = int(np.sum((y[mask] == 0) & flags[mask]))
            rows[str(group)] = {'entries': int(mask.sum()), 'positives': positives,
                                'flagged': int(flags[mask].sum()), 'true_positive': tp,
                                'false_positive': fp, 'false_negative': positives - tp,
                                'precision': float(tp / (tp + fp)) if tp + fp else None,
                                'recall': float(tp / positives) if positives else None}
        result[name] = {'feature': column, 'groups': rows}
    return {'scope': 'fixed-threshold feature-support slices; descriptive only, not a new-company estimate',
            'threshold': float(threshold), 'dimensions': result}
