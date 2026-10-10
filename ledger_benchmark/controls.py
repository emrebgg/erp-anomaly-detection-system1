"""Explicit, inspectable control candidates accepted on TRAIN/H1 evidence."""
import hashlib
import json
from dataclasses import dataclass

import joblib
import numpy as np
import pandas as pd

from .advanced import FrozenScoreModel, _metrics, freeze_operating_modes, per_type, save_bundle
from .habits import HABIT_COLUMNS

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


@dataclass
class UserHoursControl:
    """Off-hours entry by a user whose link-consistent TRAIN entries are almost never off-hours."""
    minimum_support: int = 1000
    maximum_rate: float = .002

    def predict_proba(self,features):
        flag=(features.habit_user_support.ge(self.minimum_support)
              & features.habit_user_offhours_rate.lt(self.maximum_rate)
              & features.habit_entry_offhours.gt(0)).to_numpy(float)
        return np.column_stack([1-flag,flag])


def _hours_evidence(root, plan, validation_index):
    """Fit habits on TRAIN and return the control's TRAIN support and H1 flags."""
    from .advanced import _partitions, _targets
    from .core import load_dataset
    from .habits import fit_habits, build_habit_features
    data=root/'outputs/ledger2026/journal_entries_4203.csv'
    if hashlib.md5(data.read_bytes()).hexdigest()!=plan['source_md5']:
        raise ValueError('Source data changed after development choices were frozen')
    raw=load_dataset(data)
    parts=_partitions(raw)
    train=raw.loc[raw.posting_id.isin(parts['train'])]
    habits=fit_habits(train)
    control=UserHoursControl()
    train_features=build_habit_features(train,habits)
    train_flags=control.predict_proba(train_features)[:,1]
    train_truth,_=_targets(train,train_features.index)
    validation=raw.loc[raw.posting_id.isin(parts['validation'])]
    validation_flags=control.predict_proba(build_habit_features(validation,habits).loc[validation_index])[:,1]
    support={'flags':int(train_flags.sum()),'true':int(train_truth[train_flags==1].sum())}
    return habits,support,validation_flags


def develop(root, output, *, parent='ledger2026_relations', hours=False):
    source=root/'outputs'/parent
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
    if hours:
        habits,train_support,hours_scores=_hours_evidence(root,plan,x.index)
        h1_support={'flags':int(hours_scores.sum()),'true':int(truth.loc[hours_scores==1,'label'].sum())}
        flags=train_support['flags']+h1_support['flags']
        candidate=np.maximum(combined,hours_scores)
        candidate_measured=_metrics(truth.label.to_numpy(),candidate,threshold)
        # H1 already catches most of these entries, so the control is judged on
        # its own TRAIN+H1 precision and must merely not lower the H1 result.
        hours_accepted=(flags>=20 and train_support['true']+h1_support['true']>=.98*flags
                        and candidate_measured['precision']>=measured['precision']
                        and candidate_measured['f1']>=measured['f1'])
        if hours_accepted:
            name='reference_hours_control_hybrid' if accepted else 'hours_control_hybrid'
            bundle['model']=FrozenScoreModel(name,{**bundle['model'].models,'user_hours':UserHoursControl()},
                                             {**bundle['model'].feature_columns,'user_hours':HABIT_COLUMNS})
            bundle['habit_reference']=habits
            bundle['feature_columns']=[*bundle['feature_columns'],*HABIT_COLUMNS]
            combined,measured=candidate,candidate_measured
    updated={**plan,'selected_model':name,'threshold':threshold,
             'parent_development_sha256':hashlib.sha256((source/'development.json').read_bytes()).hexdigest(),
             'control_hypothesis':'resolved references with no shared account and differing gross amounts; explicit candidate not a fraud verdict',
             'control_support_h1':{'flags':int(control_scores.sum()),'true':int(truth.loc[control_scores==1,'label'].sum())},
             'control_accepted_using_h1_only':accepted,
             'validation_metrics':{**plan['validation_metrics'],name:{**measured,'per_type':per_type(truth.marking.to_numpy(),combined>=threshold)}}}
    if hours:
        updated.update(hours_control_hypothesis='off-hours entry by a user with at least 1000 link-consistent TRAIN entries and an off-hours rate below 0.2%; explicit candidate not a fraud verdict',
                       hours_control_support={'train':train_support,'h1':h1_support},
                       hours_control_rule='at least 20 TRAIN+H1 flags with precision >=98%, and H1 precision/F1 not lower at the frozen threshold',
                       hours_control_accepted=hours_accepted)
    (output/'development.json').write_text(json.dumps(updated,indent=2),encoding='utf-8')
    bundle.update(model_name=name,threshold=threshold)
    # Clear old operating points; the combined H1 score defines new frozen points.
    bundle.pop('operating_thresholds',None)
    save_bundle(bundle,output/'models.joblib')
    exported={'entry_id':x.index,'label':truth.label.to_numpy(),'marking':truth.marking.to_numpy(),
              name:combined,'reference_control':control_scores}
    if hours:
        exported['user_hours_control']=hours_scores
    pd.DataFrame(exported).to_parquet(output/'validation_scores.parquet',index=False)
    freeze_operating_modes(output)
    print(json.dumps({'selected':name,'control_accepted':accepted,'validation':measured}),flush=True)
    return updated
