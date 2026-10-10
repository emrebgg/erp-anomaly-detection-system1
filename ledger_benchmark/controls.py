"""Explicit reference-consistency candidates selected on TRAIN/H1 evidence."""
import hashlib
import json
from dataclasses import dataclass

import joblib
import numpy as np
import pandas as pd

from .advanced import FrozenScoreModel, _metrics, freeze_operating_modes, per_type, save_bundle

CONTROL_COLUMNS=['context_ref_resolved_count','context_ref_account_compared_count',
                 'context_ref_account_jaccard_mean','context_ref_amount_changed_fraction']


@dataclass
class ReferenceConsistencyControl:
    """An inspectable inconsistency, not proof of fraud or statutory violation."""
    def predict_proba(self,features):
        flag=(features.context_ref_resolved_count.gt(0)
              & features.context_ref_account_compared_count.gt(0)
              & features.context_ref_account_jaccard_mean.eq(0)
              & features.context_ref_amount_changed_fraction.gt(0)).to_numpy(float)
        return np.column_stack([1-flag,flag])


def develop(root, output):
    source=root/'outputs/ledger2026_relations'
    output.mkdir(parents=True,exist_ok=True)
    plan=json.loads((source/'development.json').read_text(encoding='utf-8'))
    bundle=joblib.load(source/'models.joblib')
    x=pd.read_parquet(source/'validation_features.parquet')
    truth=pd.read_parquet(source/'validation_scores.parquet').set_index('entry_id').loc[x.index]
    threshold=plan['threshold']
    base_name=plan['selected_model']
    base_scores=truth[base_name].to_numpy()
    control=ReferenceConsistencyControl()
    control_scores=control.predict_proba(x)[:,1]
    combined=np.maximum(base_scores,control_scores)
    measured=_metrics(truth.label.to_numpy(),combined,threshold)
    base_measured=_metrics(truth.label.to_numpy(),base_scores,threshold)
    # The control is retained only if validation precision is maintained and
    # recall/F1 strictly improves; no H2 or replica outcomes enter selection.
    accepted=(measured['precision']>=base_measured['precision'] and measured['f1']>base_measured['f1'])
    name='reference_control_hybrid' if accepted else base_name
    if accepted:
        bundle['model']=FrozenScoreModel(name,{**bundle['model'].models,'reference_consistency':control},
                                         {**bundle['model'].feature_columns,'reference_consistency':CONTROL_COLUMNS})
    else:
        combined=base_scores
    measured=_metrics(truth.label.to_numpy(),combined,threshold)
    updated={**plan,'selected_model':name,'threshold':threshold,
             'parent_development_sha256':hashlib.sha256((source/'development.json').read_bytes()).hexdigest(),
             'control_hypothesis':'resolved references with no shared account and differing gross amounts; explicit candidate not a fraud verdict',
             'control_support_h1':{'flags':int(control_scores.sum()),'true':int(truth.loc[control_scores==1,'label'].sum())},
             'control_accepted_using_h1_only':accepted,
             'validation_metrics':{**plan['validation_metrics'],name:{**measured,'per_type':per_type(truth.marking.to_numpy(),combined>=threshold)}}}
    (output/'development.json').write_text(json.dumps(updated,indent=2),encoding='utf-8')
    bundle.update(model_name=name,threshold=threshold)
    # Clear old operating points; the combined H1 score defines new frozen points.
    bundle.pop('operating_thresholds',None)
    save_bundle(bundle,output/'models.joblib')
    pd.DataFrame({'entry_id':x.index,'label':truth.label.to_numpy(),'marking':truth.marking.to_numpy(),
                  name:combined,'reference_control':control_scores}).to_parquet(output/'validation_scores.parquet',index=False)
    freeze_operating_modes(output)
    print(json.dumps({'selected':name,'control_accepted':accepted,'validation':measured}),flush=True)
    return updated
