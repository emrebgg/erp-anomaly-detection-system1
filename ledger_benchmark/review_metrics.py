"""Fixed review-budget and type metrics; never used to route predictions."""
import numpy as np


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
