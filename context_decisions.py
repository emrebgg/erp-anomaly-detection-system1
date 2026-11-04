"""Explicit fallback/abstention decisions from certified context availability.

Availability must come from the input adapter's evidence contract, not from
labels, model scores, or a guessed transaction category. This utility changes
no production default and fits/selects no model or threshold.
"""
import numpy as np


def decide(primary_scores, context_available, primary_threshold,
           fallback_scores=None, fallback_threshold=None):
    scores=np.asarray(primary_scores,dtype=float)
    available=np.asarray(context_available)
    if scores.ndim!=1 or not len(scores) or available.shape!=scores.shape or available.dtype!=bool:
        raise ValueError('Aligned scores and explicit boolean context availability required')
    if not np.isfinite(scores).all() or ((scores<0)|(scores>1)).any():
        raise ValueError('All primary scores must be finite probabilities')
    if not np.isfinite(primary_threshold) or not 0<=primary_threshold<=1:
        raise ValueError('Invalid primary threshold')
    effective=scores.copy(); cuts=np.full(len(scores),float(primary_threshold))
    scored=available.copy(); route=np.where(available,'primary','insufficient_evidence').astype(object)
    if (fallback_scores is None)!=(fallback_threshold is None):
        raise ValueError('Fallback scores and frozen threshold must be supplied together')
    if fallback_scores is not None:
        fallback=np.asarray(fallback_scores,float)
        if fallback.shape!=scores.shape or not np.isfinite(fallback).all() or ((fallback<0)|(fallback>1)).any():
            raise ValueError('Invalid fallback scores')
        if not np.isfinite(fallback_threshold) or not 0<=fallback_threshold<=1:
            raise ValueError('Invalid fallback threshold')
        effective[~available]=fallback[~available]; cuts[~available]=fallback_threshold
        route[~available]='fallback'; scored[:]=True
    alarm=scored & (effective>=cuts)
    decisions=np.full(len(scores),None,dtype=object)
    decisions[scored]=alarm[scored]
    return {'decisions':decisions,'scored_mask':scored,'route':route,
            'effective_scores':effective,'effective_thresholds':cuts,
            'decision_coverage':float(scored.mean()),'abstained_records':int((~scored).sum())}
