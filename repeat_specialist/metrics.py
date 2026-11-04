"""Binary focal-task metrics; other anomaly families remain negatives."""
import numpy as np
from sklearn.metrics import average_precision_score
from . import core


def validate(y,scores):
    y=np.asarray(y); scores=np.asarray(scores,float)
    if y.ndim!=1 or scores.shape!=y.shape or not len(y) or not np.isfinite(scores).all(): raise ValueError('invalid_score_alignment')
    if not np.isin(y,[0,1,4,5]).all() or (scores<0).any() or (scores>1).any(): raise ValueError('invalid_scores_or_classes')
    return y,scores


def operating_point(worlds):
    prepared=[validate(y,s) for y,s in worlds]
    if not prepared: raise ValueError('calibration_worlds_required')
    cuts=np.unique(np.concatenate([s for _,s in prepared]))
    eligible=np.ones(len(cuts),bool); precision=[]; recall=[]
    for y,scores in prepared:
        target=y==1; order=np.argsort(scores,kind='stable'); prefix=np.r_[0,np.cumsum(target[order])]
        positions=np.searchsorted(scores[order],cuts,side='left')
        tp=prefix[-1]-prefix[positions]; alarms=len(scores)-positions
        p=tp/np.maximum(alarms,1); r=tp/max(1,target.sum())
        eligible &= (p>=core.PRECISION)&(tp>=core.MIN_TP)
        precision.append(p); recall.append(r)
    choices=np.flatnonzero(eligible)
    if not len(choices): return {'threshold':None,'feasible':False,'macro_precision':None,'macro_recall':0.}
    p=np.mean(precision,axis=0); r=np.mean(recall,axis=0)
    # Highest recall, then precision, then more conservative threshold.
    chosen=choices[np.lexsort((cuts[choices],p[choices],r[choices]))[-1]]
    return {'threshold':float(cuts[chosen]),'feasible':True,'macro_precision':float(p[chosen]),'macro_recall':float(r[chosen])}


def summary(y,scores,cut,identities):
    y,scores=validate(y,scores)
    identities=np.asarray(identities,str)
    if identities.shape!=y.shape or len(set(identities))!=len(y): raise ValueError('invalid_metric_identities')
    if cut is not None and (not np.isfinite(cut) or not 0<=cut<=1): raise ValueError('invalid_threshold')
    target=y==1; predicted=np.zeros(len(y),bool) if cut is None else scores>=cut
    tp=int(np.sum(target&predicted)); fp=int(np.sum(~target&predicted)); fn=int(np.sum(target&~predicted))
    order=np.lexsort((identities,-scores))
    return {'records':len(y),'repeat_cases':int(target.sum()),'tp':tp,'fp':fp,'fn':fn,
        'precision':tp/(tp+fp) if tp+fp else None,'recall':tp/max(1,int(target.sum())),
        'average_precision':float(average_precision_score(target,scores)) if target.any() else None,
        'normal_alarms_per_1000':1000*int(np.sum(predicted&(y==0)))/max(1,int(np.sum(y==0))),
        'other_anomaly_alarms':int(np.sum(predicted&(y==4))),'outside_alarms':int(np.sum(predicted&(y==5))),
        'alarm_count':int(predicted.sum()),'operating_point_available':cut is not None,
        'capacities':[{'share':share,'repeat_recall':float(target[order[:int(np.ceil(len(y)*share))]].sum()/max(1,target.sum()))} for share in (.01,.05)]}


def mean(rows):
    keys=['precision','recall','average_precision','normal_alarms_per_1000','other_anomaly_alarms','outside_alarms','alarm_count']
    result={k:float(np.mean([r[k] for r in rows])) if all(r[k] is not None for r in rows) else None for k in keys}
    result['feasible_runs']=sum(r['operating_point_available'] for r in rows)
    result['runs']=len(rows)
    result['capacities']=[{'share':share,'repeat_recall':float(np.mean([r['capacities'][i]['repeat_recall'] for r in rows]))} for i,share in enumerate((.01,.05))]
    return result


def paired_interval(world_differences):
    values=np.asarray(world_differences,float)
    if len(values)<2 or not np.isfinite(values).all(): raise ValueError('finite_world_differences_required')
    samples=np.random.default_rng(20261102).choice(values,(10000,len(values)),replace=True).mean(axis=1)
    low,high=np.quantile(samples,[.025,.975])
    return {'mean':float(values.mean()),'low':float(low),'high':float(high),'worlds':len(values),
        'method':'paired percentile bootstrap of world means after averaging training seeds; conditional on one synthetic producer; five worlds; no multiplicity adjustment'}
