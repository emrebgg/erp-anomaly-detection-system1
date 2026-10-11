"""Prespecified development comparison using TRAIN/H1 only; reused H2 after freeze."""
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier

from .advanced import (FrozenScoreModel, _availability, _partitions, _targets, operating_point,
                       per_type, save_bundle)
from .core import (CENTS_NUMERIC_POLICY, CSV_MD5, DATASET_ID, RANDOM_SEED,
                   build_features, load_dataset, prepare_cents_lines)
from .context import fit_context, build_context_features
from .peers import fit_peers

CONFIGURATIONS = {
    'peer_catboost_4': {'iterations': 900, 'depth': 4, 'learning_rate': .04, 'l2_leaf_reg': 8},
    'peer_catboost_6': {'iterations': 1100, 'depth': 6, 'learning_rate': .035, 'l2_leaf_reg': 8},
    'peer_catboost_8': {'iterations': 750, 'depth': 8, 'learning_rate': .04, 'l2_leaf_reg': 12},
    'peer_catboost_sqrt': {'iterations': 1100, 'depth': 6, 'learning_rate': .035, 'l2_leaf_reg': 8},
    'peer_lightgbm': {'n_estimators': 800, 'num_leaves': 15, 'max_depth': 5,
                      'learning_rate': .025, 'min_child_samples': 15},
}


def development_cache(root, train, validation, *, output=None, numeric_policy='legacy'):
    """Cache only verified TRAIN/H1 transformations; fully rebuildable from source."""
    out = Path(output) if output is not None else root / 'outputs/ledger2026_robust'
    out.mkdir(parents=True, exist_ok=True)
    code_hash = hashlib.sha256(b''.join((Path(__file__).parent / name).read_bytes()
                                       for name in ['core.py','context.py'])).hexdigest()
    expected = {'source_md5': CSV_MD5, 'transform_code_sha256': code_hash,
                'numeric_policy': numeric_policy, 'schema': 2}
    manifest = out / 'development_cache.json'
    path = out / 'development_cache.joblib'
    if path.exists() and manifest.exists():
        known = json.loads(manifest.read_text(encoding='utf-8'))
        if all(known.get(k)==v for k,v in expected.items()) and known.get('cache_sha256')==hashlib.sha256(path.read_bytes()).hexdigest():
            cached = joblib.load(path)
            if set(cached['train'].index)==set(train.posting_id) and set(cached['validation'].index)==set(validation.posting_id):
                return cached
    base, norm = build_features(train,fit=True,numeric_policy=numeric_policy)
    context = fit_context(train)
    tx = base.join(build_context_features(train,context,as_of=_availability(train).max()),validate='one_to_one')
    vx = build_features(validation,norm,numeric_policy=numeric_policy)[0].join(build_context_features(validation,context,as_of=_availability(validation).max()),validate='one_to_one')
    y,t = _targets(train,tx.index)
    vy,vt = _targets(validation,vx.index)
    cached = {'train':tx,'validation':vx,'y_train':y,'types_train':t,
              'y_validation':vy,'types_validation':vt,'train_reference':norm,'context_reference':context}
    joblib.dump(cached,path)
    expected['cache_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(expected,indent=2),encoding='utf-8')
    return cached


def develop(root: Path, output: Path, *, relations=False, counterparts=False, numeric_policy='legacy'):
    relations = relations or counterparts
    output.mkdir(parents=True, exist_ok=True)
    transform_files = ['core.py', 'context.py', 'peers.py', 'relations.py', 'counterparts.py']
    transform_sha256 = hashlib.sha256(b''.join((Path(__file__).parent / name).read_bytes()
                                                for name in transform_files)).hexdigest()
    protocol = {'source_md5': CSV_MD5, 'dataset_doi': DATASET_ID,
                'seed': RANDOM_SEED, 'configurations': CONFIGURATIONS,
                'selection': 'prefer H1 P/R both>=90%, then H1 F1, then H1 AP',
                'split': 'maximum entered_date: TRAIN2023/H1 validation; H2 reused only after freeze',
                'test_labels_used_for_selection': False, 'holdout_previously_inspected': True,
                'peer_norms': 'all TRAIN entries only; 30 minimum support, global fallback; no labels/text/IDs encoded',
                 'relations': relations, 'preprocessing_version': numeric_policy,
                 'feature_transform_files': transform_files,
                 'feature_transform_sha256': transform_sha256}
    if counterparts:
        protocol.update(counterparts=True,
                        counterpart_norms='TRAIN user levels, account-signature counts and linked user pairs; no labels/text/IDs encoded',
                        candidates='the five fixed configurations on this feature set only; earlier releases are compared once, at release, on the final H1 score')
    (output / 'protocol.json').write_text(json.dumps(protocol, indent=2), encoding='utf-8')
    source = root / 'outputs/ledger2026/journal_entries_4203.csv'
    if hashlib.md5(source.read_bytes()).hexdigest() != CSV_MD5:
        raise ValueError('Pinned source data changed')
    raw = load_dataset(source)
    parts = _partitions(raw)
    train = raw.loc[raw.posting_id.isin(parts['train'])].copy()
    validation = raw.loc[raw.posting_id.isin(parts['validation'])].copy()
    if numeric_policy == CENTS_NUMERIC_POLICY:
        train = prepare_cents_lines(train)
        validation = prepare_cents_lines(validation)
    elif numeric_policy != 'legacy':
        raise ValueError(f'Unknown numeric preprocessing policy: {numeric_policy}')
    cache = development_cache(root, train, validation, output=output, numeric_policy=numeric_policy)
    bundle = {'train_reference': cache['train_reference'], 'context_reference': cache['context_reference'],
              'peer_reference': fit_peers(train), 'dataset_doi': DATASET_ID,
              'model_family': 'context_ledger', 'system2_used': False,
              'context_mode': 'retrospective completed snapshot with explicit audit cutoff',
              'preprocessing_version': numeric_policy}
    if relations:
        from .relations import fit_relations
        bundle['relation_reference'] = fit_relations(train)
    from .peers import build_peer_features
    train_x = cache['train'].join(build_peer_features(train, bundle['peer_reference']), validate='one_to_one')
    val_x = cache['validation'].join(build_peer_features(validation, bundle['peer_reference']), validate='one_to_one')
    if relations:
        from .relations import build_relation_features
        train_x = train_x.join(build_relation_features(train, bundle['relation_reference'], as_of=_availability(train).max()), validate='one_to_one')
        val_x = val_x.join(build_relation_features(validation, bundle['relation_reference'], as_of=_availability(validation).max()), validate='one_to_one')
    if counterparts:
        from .counterparts import fit_counterparts, build_counterpart_features
        bundle['counterpart_reference'] = fit_counterparts(train)
        train_x = train_x.join(build_counterpart_features(train, bundle['relation_reference'], bundle['counterpart_reference'], as_of=_availability(train).max()), validate='one_to_one')
        val_x = val_x.join(build_counterpart_features(validation, bundle['relation_reference'], bundle['counterpart_reference'], as_of=_availability(validation).max()), validate='one_to_one')
    bundle['feature_columns'] = list(train_x.columns)
    y, vy = cache['y_train'], cache['y_validation']
    tt, vt = cache['types_train'], cache['types_validation']
    train_x.to_parquet(output / 'train_features.parquet')
    val_x.to_parquet(output / 'validation_features.parquet')
    ratio = (len(y) - y.sum()) / y.sum()
    candidates, scores = {}, {}
    if not counterparts and numeric_policy == 'legacy':
        previous = joblib.load(root / 'outputs/ledger2026_advanced/models.joblib')
        candidates[previous['model_name']] = previous['model']
        scores[previous['model_name']] = previous['model'].predict_proba(val_x)[:, 1]
    if relations and not counterparts and numeric_policy == 'legacy':
        peer_previous = joblib.load(root / 'outputs/ledger2026_robust/models.joblib')
        candidates[peer_previous['model_name']] = peer_previous['model']
        scores[peer_previous['model_name']] = peer_previous['model'].predict_proba(val_x)[:,1]
    decisions = {}
    print(f'Development matrices: {train_x.shape}/{val_x.shape}; H2 not scored', flush=True)
    for base_name, params in CONFIGURATIONS.items():
        name = ('counterpart_' if counterparts else 'relation_' if relations else '') + base_name
        print('Training ' + name, flush=True)
        scale = np.sqrt(ratio) if name.endswith('sqrt') else ratio
        checkpoint = output / (name + '.joblib')
        fingerprint = hashlib.sha256(json.dumps({'params':params,'weight':float(scale),'seed':RANDOM_SEED,
                                                  'columns':list(train_x.columns)},sort_keys=True).encode()
                                     + pd.util.hash_pandas_object(train_x,index=True).to_numpy().tobytes()
                                     + y.tobytes()).hexdigest()
        saved = joblib.load(checkpoint) if checkpoint.exists() else None
        if saved and saved['fingerprint']==fingerprint:
            fitted = saved['model']
            print('Reused verified checkpoint ' + name, flush=True)
        else:
            if 'catboost' in name:
                fitted = CatBoostClassifier(**params, class_weights=[1.,float(scale)], random_seed=RANDOM_SEED,
                                             thread_count=4, verbose=False, allow_writing_files=False).fit(train_x, y)
            else:
                fitted = LGBMClassifier(**params, scale_pos_weight=np.sqrt(ratio), random_state=RANDOM_SEED,
                                        n_jobs=4, verbosity=-1).fit(train_x, y)
            joblib.dump({'fingerprint':fingerprint,'model':fitted},checkpoint)
        candidates[name] = FrozenScoreModel(name, {name: fitted}, {name: list(train_x.columns)})
        scores[name] = candidates[name].predict_proba(val_x)[:, 1]
    for name, values in scores.items():
        _, measured = operating_point(vy, values)
        decisions[name] = {**measured, 'per_type': per_type(vt, values >= measured['threshold'])}
        print(name + ' ' + json.dumps({k: measured[k] for k in ['precision','recall','f1','threshold']}), flush=True)
    selected = max(decisions, key=lambda n:(decisions[n]['meets_precision_recall_90'],decisions[n]['f1'],decisions[n]['average_precision']))
    plan = {**protocol, 'validation_metrics': decisions, 'selected_model': selected,
            'threshold': decisions[selected]['threshold'], 'feature_columns': bundle['feature_columns'],
            'audit_cutoffs': {'train':str(_availability(train).max()),'validation':str(_availability(validation).max())},
            'train_entries':len(y),'train_positives':int(y.sum()),'validation_entries':len(vy),'validation_positives':int(vy.sum())}
    (output/'development.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
    bundle.update(model=candidates[selected],model_name=selected,threshold=plan['threshold'])
    save_bundle(bundle,output/'models.joblib')
    joblib.dump(candidates,output/'candidate_models.joblib')
    pd.DataFrame({'entry_id':val_x.index,'label':vy,'marking':vt,**scores}).to_parquet(output/'validation_scores.parquet',index=False)
    print('FROZEN '+selected,flush=True)
    return plan
