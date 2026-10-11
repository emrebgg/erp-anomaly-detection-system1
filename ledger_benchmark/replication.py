"""One-shot evaluation on a namespaced same-generator seed replication."""
import hashlib
import json

import joblib
import numpy as np
import pandas as pd

from .advanced import _availability, _targets, per_type, score_batch
from .core import _confidence, _metrics
from .review_metrics import (cluster_confidence, profile_slice_metrics,
                             reference_component_ids, review_profile)
from .context import _id, _ref

FORBIDDEN = {'label','marking','promptly','weekend','nwh','top_n','high_cash'}


def validate_namespace(features, seed):
    prefix=f'replica{seed}:'
    if not features.posting_id.map(_id).str.startswith(prefix).all():
        raise ValueError('Replica IDs must be isolated from training-ledger history')
    refs=features.ref_id.map(_ref)
    if not refs.loc[refs.ne('')].str.startswith(prefix).all():
        raise ValueError('Replica references must be isolated from training-ledger history')


def validate_policies(bundle, policies):
    actual={key:value['threshold'] for key,value in policies['modes'].items()}
    if policies['selected_model']!=bundle['model_name'] or actual!=bundle['operating_thresholds']:
        raise ValueError('Replication model/thresholds do not match the frozen operating policies')


def evaluate(root, output, replica_dir=None, tag=None):
    """Score one replica once; ``tag`` keeps an additional seed beside the primary one."""
    data=replica_dir or root/'outputs/ledger_replica'
    stem='replication' if tag is None else f'replication_{tag}'
    manifest=json.loads((data/'replica_manifest.json').read_text(encoding='utf-8'))
    model_path=output/'models.joblib'
    plan_path=output/'development.json'
    policy_path=output/'operating_points.json'
    bundle=joblib.load(model_path)
    policies=json.loads(policy_path.read_text(encoding='utf-8'))
    validate_policies(bundle, policies)
    feature_path=root/manifest['outputs']['features']['path']
    label_path=root/manifest['outputs']['labels']['path']
    for kind,path in [('features',feature_path),('labels',label_path)]:
        if hashlib.sha256(path.read_bytes()).hexdigest()!=manifest['outputs'][kind]['sha256']:
            raise ValueError('Replication source checksum mismatch: '+kind)
    frozen={'seed':manifest['seed'],'model':bundle['model_name'],
            'model_sha256':hashlib.sha256(model_path.read_bytes()).hexdigest(),
            'development_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),
            'policies_sha256':hashlib.sha256(policy_path.read_bytes()).hexdigest(),
            'data_manifest_sha256':hashlib.sha256((data/'replica_manifest.json').read_bytes()).hexdigest(),
            'operating_thresholds':bundle['operating_thresholds'],
            'scope':'unseen random realization of same publisher generator; same company profile/roster; no company-transfer or real-fraud claim',
            'selection_using_replication_outcomes':False,'unit':'complete journal entry',
            'period':'full two-year replicated ledger; retrospective at latest entered_date'}
    freeze_path=output/f'{stem}_freeze.json'
    frozen_before = freeze_path.exists()
    if frozen_before:
        previous=json.loads(freeze_path.read_text(encoding='utf-8'))
        if previous!=frozen:
            raise ValueError('Replication was already frozen with different model/data; no silent retuning')
    else:
        freeze_path.write_text(json.dumps(frozen,indent=2),encoding='utf-8')
    if (output/f'{stem}.json').exists():
        return json.loads((output/f'{stem}.json').read_text(encoding='utf-8'))
    features=pd.read_csv(feature_path,sep=';',dtype={'posting_id':str,'ref_id':str})
    if FORBIDDEN & set(features):
        raise ValueError('Outcome columns are present in the raw replication input')
    validate_namespace(features,manifest['seed'])
    cutoff=_availability(features).max()
    print('Scoring label-free replica at '+str(cutoff),flush=True)
    scores=score_batch(features,bundle,as_of=cutoff)
    # Persist predictions before opening the outcome sidecar.
    prediction_path=output/f'{stem}_scores.parquet'
    scores[['entry_id','score','flag']].to_parquet(prediction_path,index=False)
    labels=pd.read_csv(label_path,sep=';',dtype={'posting_id':str})
    if len(features)!=len(labels) or not features.posting_id.equals(labels.posting_id):
        raise ValueError('Replica feature/outcome sidecars are not row-aligned')
    y,t=_targets(labels,scores.index)
    report={**frozen,'audit_as_of':str(cutoff),'rows':len(features),'documents':len(scores),
            'positives':int(y.sum()),'predictions_before_labels':True,
            'operating_modes':{},'review_budgets':review_profile(scores.entry_id,y,t,scores.score)}
    for key,value in policies['modes'].items():
        threshold=value['threshold']; flags=scores.score.ge(threshold).to_numpy()
        report['operating_modes'][key]={'name':value['name'],'threshold':threshold,
                                        'test':_metrics(y,scores.score.to_numpy(),threshold),
                                        'per_type':per_type(t,flags),'confidence_95':_confidence(y,flags),
                                        'reference_cluster_confidence_95':cluster_confidence(
                                            y,flags,reference_component_ids(features,scores.index)),
                                        'profile_slices':profile_slice_metrics(
                                            scores, y, scores.score.to_numpy(), threshold)}
    (output/f'{stem}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v['test'] for k,v in report['operating_modes'].items()},indent=2),flush=True)
    return report
