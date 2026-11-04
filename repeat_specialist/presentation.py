"""Descriptive review-budget costs derived from already locked results."""
import math
import numpy as np
from . import core


def budget_views(report):
    result={}
    for profile in core.PROFILES:
        result[profile]=[]
        for index,share in enumerate((.01,.05)):
            precision=[]; recall=[]; counts=[]
            for world in report['worlds']:
                for seed in core.SEEDS:
                    budget=world['methods'][f'{profile}_{seed}']['capacities'][index]
                    if budget['share']!=share: raise ValueError('budget_share_mismatch')
                    reviewed=math.ceil(world['records']*share)
                    tp_float=budget['repeat_recall']*world['repeat_cases']; tp=round(tp_float)
                    if abs(tp_float-tp)>1e-7 or not 0<=tp<=reviewed: raise ValueError('budget_count_mismatch')
                    precision.append(tp/reviewed); recall.append(budget['repeat_recall']); counts.append(reviewed)
            result[profile].append({'share':share,'precision':float(np.mean(precision)),
                'recall':float(np.mean(recall)),'reviewed_per_world':int(counts[0]) if len(set(counts))==1 else None,
                'scope':'Descriptive precision derived after locked results from the preregistered fixed-capacity recall; not a new calibrated operating point.'})
    return result
