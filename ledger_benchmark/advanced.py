"""Context-aware ledger benchmark; decisions freeze before reused H2 evaluation."""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.metrics import precision_recall_curve

from .core import (CSV_MD5, DATASET_ID, EXCLUDED, RANDOM_SEED, _confidence,
                   _metrics, build_features, load_dataset)
from .review_metrics import (cluster_confidence, profile_slice_metrics,
                             reference_component_ids)

TYPE_NAMES = {1: 'Yüksek tutar', 2: 'Yüksek nakit çıkışı', 3: 'Gecikmiş giriş',
              4: 'Çok gecikmiş giriş', 5: 'Çalışma saati dışında giriş',
              6: 'Hafta sonu', 7: 'Gölge banka hesabı', 8: 'Yanlış bağlantılı mahsuplaşma'}
CANDIDATES = ['previous_lightgbm', 'context_lightgbm', 'context_catboost_sqrt',
              'context_catboost_balanced', 'specialists_max', 'baseline_specialists_max']


def save_bundle(bundle, path):
    """Publish a complete bundle atomically so readers never see a partial file."""
    path = Path(path)
    temporary = path.with_name(path.name + '.partial')
    joblib.dump(bundle,temporary)
    temporary.replace(path)


@dataclass
class FrozenScoreModel:
    """Fixed score computation; type labels are never needed at inference."""
    name: str
    models: dict
    feature_columns: dict

    def components(self, features):
        return {name: np.asarray(model.predict_proba(features.loc[:, self.feature_columns[name]]))[:, 1]
                for name, model in self.models.items()}

    def predict_proba(self, features):
        values = self.components(features)
        scores = np.max(np.column_stack(list(values.values())), axis=1)
        return np.column_stack([1 - scores, scores])


@dataclass
class LogitMeanModel:
    """Average of the members' log-odds, so their SHAP contributions average too."""
    members: dict

    def predict_proba(self, features):
        odds = [np.clip(np.asarray(member.predict_proba(features))[:, 1], 1e-15, 1 - 1e-15)
                for member in self.members.values()]
        scores = 1 / (1 + np.exp(-np.mean([np.log(p / (1 - p)) for p in odds], axis=0)))
        return np.column_stack([1 - scores, scores])


def raw_contributions(model, features):
    """Per-feature log-odds contributions with the bias as the last column."""
    if isinstance(model, LogitMeanModel):
        return np.mean([raw_contributions(member, features) for member in model.members.values()], axis=0)
    if type(model).__module__.startswith('catboost'):
        from catboost import Pool
        return np.asarray(model.get_feature_importance(Pool(features), type='ShapValues'))
    return np.asarray(model.predict(features, pred_contrib=True))


def operating_point(y, scores):
    precision, recall, thresholds = precision_recall_curve(y, scores)
    if not len(thresholds):
        raise ValueError('Threshold selection requires non-empty validation scores')
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    feasible = np.flatnonzero((precision[:-1] >= .9) & (recall[:-1] >= .9))
    pool = feasible if len(feasible) else np.arange(len(thresholds))
    index = max(pool, key=lambda i: (f1[i], precision[i], thresholds[i]))
    threshold = float(thresholds[index])
    return threshold, _metrics(np.asarray(y), np.asarray(scores), threshold)


def per_type(markings, predictions):
    return [{'marking': int(t), 'name': TYPE_NAMES.get(int(t), str(t)),
             'support': int((markings == t).sum()),
             'detected': int(((markings == t) & predictions).sum()),
             'recall': float(((markings == t) & predictions).sum() / (markings == t).sum())}
            for t in sorted(set(markings) - {0})]


def _availability(lines):
    return pd.to_datetime(lines.entered_date, errors='raise').groupby(lines.posting_id.astype(str)).max()


def _partitions(lines):
    dates = _availability(lines)
    masks = {'train': dates.lt('2024-01-01'),
             'validation': dates.between('2024-01-01', '2024-06-30 23:59:59'),
             'test': dates.ge('2024-07-01')}
    if sum(int(v.sum()) for v in masks.values()) != len(dates) or not all(v.any() for v in masks.values()):
        raise ValueError('Unexpected availability dates for the prespecified split')
    return {k: set(dates.index[v]) for k, v in masks.items()}


def transform(lines, bundle, *, as_of=None):
    from .context import build_context_features
    from .core import canonical_lines, prepare_cents_lines
    numeric_policy = bundle.get('preprocessing_version',
                                getattr(bundle['train_reference'], 'numeric_policy', 'legacy'))
    if numeric_policy == 'cents_v1':
        lines = prepare_cents_lines(lines)
    elif numeric_policy == 'legacy' and not {'posting_id', 'cd_flag', 'amount', 'gl_account', 'user'} - set(lines.columns):
        lines = canonical_lines(lines)
    base, _ = build_features(lines, bundle['train_reference'], numeric_policy=numeric_policy)
    cutoff = pd.Timestamp(as_of) if as_of is not None else _availability(lines).max()
    context = build_context_features(lines, bundle['context_reference'], as_of=cutoff)
    features = base.join(context, how='left', validate='one_to_one')
    if 'peer_reference' in bundle:
        from .peers import build_peer_features
        features = features.join(build_peer_features(lines, bundle['peer_reference']), validate='one_to_one')
    if 'relation_reference' in bundle:
        from .relations import build_relation_features
        features = features.join(build_relation_features(lines, bundle['relation_reference'], as_of=cutoff), validate='one_to_one')
    if 'counterpart_reference' in bundle:
        from .counterparts import build_counterpart_features
        features = features.join(build_counterpart_features(lines, bundle['relation_reference'], bundle['counterpart_reference'], as_of=cutoff), validate='one_to_one')
    if 'habit_reference' in bundle:
        from .habits import build_habit_features
        features = features.join(build_habit_features(lines, bundle['habit_reference']), validate='one_to_one')
    if features.isna().any().any() or not np.isfinite(features.to_numpy(float)).all():
        raise ValueError('Incomplete or non-finite ledger context features')
    return features.loc[:, bundle['feature_columns']]


def score_batch(lines, bundle, *, as_of=None, mode=None):
    features = transform(lines, bundle, as_of=as_of)
    components = bundle['model'].components(features)
    result = features.copy()
    result.insert(0, 'entry_id', result.index.astype(str))
    result['score'] = np.max(np.column_stack(list(components.values())), axis=1)
    if mode is not None and mode not in bundle.get('operating_thresholds', {}):
        raise ValueError(f'Unknown operating mode: {mode}')
    threshold = bundle['operating_thresholds'][mode] if mode is not None else bundle['threshold']
    result['flag'] = result.score.ge(threshold)
    result['is_anomaly'] = result.flag
    result['detector'] = pd.DataFrame(components, index=features.index).idxmax(axis=1)
    for name, scores in components.items():
        result['component__' + name] = scores
    result.attrs['audit_as_of'] = str(pd.Timestamp(as_of) if as_of is not None else _availability(lines).max())
    result.attrs['operating_mode'], result.attrs['threshold'] = mode or 'balanced', float(threshold)
    return result


def _targets(lines, index):
    grouped = lines.groupby('posting_id', sort=False)
    if grouped[['label', 'marking']].nunique(dropna=False).gt(1).any().any():
        raise ValueError('Labels must be constant within each journal entry')
    truth = lines.drop_duplicates('posting_id').set_index('posting_id')
    truth.index = truth.index.astype(str)
    return truth.loc[index, 'label'].to_numpy(int), truth.loc[index, 'marking'].to_numpy(int)


def develop(root, output, *, numeric_policy='legacy'):
    from .context import fit_context, build_context_features
    output.mkdir(parents=True, exist_ok=True)
    source = root / 'outputs/ledger2026/journal_entries_4203.csv'
    if hashlib.md5(source.read_bytes()).hexdigest() != CSV_MD5:
        raise ValueError('Source file differs from the pinned publisher CSV')
    lines = load_dataset(source)
    partitions = _partitions(lines)
    train = lines.loc[lines.posting_id.isin(partitions['train'])].copy()
    validation_lines = lines.loc[lines.posting_id.isin(partitions['validation'])].copy()
    base_train, train_reference = build_features(train, fit=True, numeric_policy=numeric_policy)
    context_reference = fit_context(train)
    train_cutoff = _availability(train).max()
    validation_cutoff = _availability(validation_lines).max()
    train_x = base_train.join(build_context_features(train, context_reference, as_of=train_cutoff), validate='one_to_one')
    bundle = {'train_reference': train_reference, 'context_reference': context_reference,
              'feature_columns': list(train_x.columns), 'dataset_doi': DATASET_ID,
              'preprocessing_version': numeric_policy,
              'model_family': 'context_ledger', 'system2_used': False,
              'context_mode': 'retrospective completed snapshot with explicit audit cutoff'}
    val_x = transform(validation_lines, bundle, as_of=validation_cutoff)
    y_train, types_train = _targets(train, train_x.index)
    y_val, types_val = _targets(validation_lines, val_x.index)
    params = {'binary_lightgbm': {'n_estimators': 400, 'num_leaves': 15, 'max_depth': 5,
                                'min_child_samples': 15, 'learning_rate': .04},
              'binary_catboost': {'iterations': 450, 'depth': 6, 'learning_rate': .045,
                                  'l2_leaf_reg': 8},
              'specialist_lightgbm': {'n_estimators': 300, 'num_leaves': 15, 'max_depth': 5,
                                     'min_child_samples': 10, 'learning_rate': .04}}
    protocol = {'candidates': CANDIDATES, 'parameters': params, 'seed': RANDOM_SEED,
                'split': 'complete entries by maximum entered_date: 2023 train, 2024 H1 validation, H2 reused evaluation',
                'selection': 'one validation threshold per fixed family; prefer P>=.90 AND R>=.90, then F1, then AP',
                'specialist_training': 'one classifier per marking vs normal; other markings excluded from each fit; every classifier scores every entry; max scores without type routing',
                'weighting': 'fixed square-root negative/positive weighting for specialists; no type-specific threshold search',
                'source_md5': CSV_MD5, 'excluded_raw_features': EXCLUDED,
                'context': 'train-only amount/account norms; retrospective period-end reference relationships; raw IDs/text are never encoded as model features',
                'audit_cutoffs': {'train': str(train_cutoff), 'validation': str(validation_cutoff)},
                'history_policy': 'train lookup for H1; train and already-observed H1 lookup for H2, without refitting norms or models',
                'holdout_previously_inspected': True, 'test_features_scored': False,
                'test_labels_used_for_selection': False}
    (output / 'protocol.json').write_text(json.dumps(protocol, ensure_ascii=False, indent=2), encoding='utf-8')
    all_columns = list(train_x.columns)
    previous = joblib.load(root / 'outputs/ledger2026/models.joblib')
    fitted = {'previous': previous['model']}
    columns = {'previous': previous['feature_columns']}
    weights = (len(y_train) - y_train.sum()) / y_train.sum()
    print('context features ready: ' + str(train_x.shape), flush=True)
    started = time.monotonic()
    fitted['context_lightgbm'] = LGBMClassifier(**params['binary_lightgbm'], scale_pos_weight=np.sqrt(weights),
                                              random_state=RANDOM_SEED, n_jobs=4, verbosity=-1).fit(train_x, y_train)
    columns['context_lightgbm'] = all_columns
    for name, scale in [('context_catboost_sqrt', np.sqrt(weights)), ('context_catboost_balanced', weights)]:
        print('training ' + name, flush=True)
        fitted[name] = CatBoostClassifier(**params['binary_catboost'], class_weights=[1., float(scale)],
                                          random_seed=RANDOM_SEED, thread_count=4, verbose=False,
                                          allow_writing_files=False).fit(train_x, y_train)
        columns[name] = all_columns
    specialists = {}
    for t in range(1, 9):
        mask = (types_train == 0) | (types_train == t)
        truth = (types_train[mask] == t).astype(int)
        if not truth.sum():
            raise ValueError(f'No training examples of marking {t}')
        key = 'M' + str(t)
        print('training specialist ' + key + f' positives={truth.sum()}', flush=True)
        specialists[key] = LGBMClassifier(**params['specialist_lightgbm'],
                                         scale_pos_weight=np.sqrt((len(truth) - truth.sum()) / truth.sum()),
                                         random_state=RANDOM_SEED, n_jobs=4, verbosity=-1).fit(train_x.loc[mask], truth)
    candidates = {'previous_lightgbm': FrozenScoreModel('previous_lightgbm', {'previous': fitted['previous']}, {'previous': columns['previous']})}
    for name in CANDIDATES[1:4]:
        candidates[name] = FrozenScoreModel(name, {name: fitted[name]}, {name: columns[name]})
    candidates['specialists_max'] = FrozenScoreModel('specialists_max', specialists,
                                                    {k: all_columns for k in specialists})
    combined = {'previous': fitted['previous'], **specialists}
    candidates['baseline_specialists_max'] = FrozenScoreModel('baseline_specialists_max', combined,
                                                             {'previous': columns['previous'], **{k: all_columns for k in specialists}})
    scores, validation = {}, {}
    for name, model in candidates.items():
        scores[name] = model.predict_proba(val_x)[:, 1]
        threshold, measured = operating_point(y_val, scores[name])
        validation[name] = {**measured, 'per_type': per_type(types_val, scores[name] >= threshold)}
        print(name + ' ' + json.dumps({k: measured[k] for k in ['precision', 'recall', 'f1', 'threshold']}), flush=True)
    selected = max(CANDIDATES, key=lambda k: (validation[k]['meets_precision_recall_90'], validation[k]['f1'], validation[k]['average_precision']))
    plan = {**protocol, 'validation_metrics': validation, 'selected_model': selected,
            'threshold': validation[selected]['threshold'], 'feature_columns': all_columns,
            'train_entries': len(y_train), 'train_positives': int(y_train.sum()),
            'validation_entries': len(y_val), 'validation_positives': int(y_val.sum()),
            'training_seconds': time.monotonic() - started}
    (output / 'development.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    bundle.update(model=candidates[selected], model_name=selected, threshold=plan['threshold'])
    if numeric_policy == 'cents_v1':
        # The serving artifact is complete before its hash is frozen. H1 rows
        # are retained as label-free historical lookups for the retrospective
        # H2 audit; they never refit norms, features, or model parameters.
        bundle = include_h1_history(bundle, validation_lines)
    save_bundle(bundle, output / 'models.joblib')
    joblib.dump(candidates, output / 'candidate_models.joblib')
    val_export = pd.DataFrame({'entry_id': val_x.index, 'label': y_val, 'marking': types_val, **scores})
    val_export.to_parquet(output / 'validation_scores.parquet', index=False)
    print('FROZEN selected=' + selected + ' threshold=' + str(plan['threshold']), flush=True)
    return plan


def include_h1_history(bundle, validation_lines):
    """Add label-free H1 lookup snapshots to a serving bundle exactly once."""
    from .context import with_history
    history = validation_lines.drop(columns=['label', 'marking'], errors='ignore').copy()
    digest = hashlib.sha256(pd.util.hash_pandas_object(
        history.sort_values(['posting_id', 'entered_date'], kind='mergesort').reset_index(drop=True),
        index=False).values.tobytes()).hexdigest()
    if bundle.get('h1_history_sha256'):
        if bundle['h1_history_sha256'] != digest:
            raise ValueError('Serving bundle already contains a different H1 history snapshot')
        return bundle
    bundle['context_reference'] = with_history(bundle['context_reference'], history)
    if 'relation_reference' in bundle:
        from .relations import with_history as add_relation_history
        bundle['relation_reference'] = add_relation_history(bundle['relation_reference'], history)
    bundle['h1_history_sha256'] = digest
    bundle['h1_history_policy'] = 'label-free H1 snapshots; lookup only; no refit'
    return bundle


def finalize(root, output):
    plan_path = output / 'development.json'
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    bundle = joblib.load(output / 'models.joblib')
    if bundle['model_name'] != plan['selected_model'] or bundle['threshold'] != plan['threshold']:
        raise ValueError('Frozen model/evaluation plan mismatch')
    source = root / 'outputs/ledger2026/journal_entries_4203.csv'
    if hashlib.md5(source.read_bytes()).hexdigest() != plan['source_md5']:
        raise ValueError('Source data changed after development choices were frozen')
    lines = load_dataset(source)
    partitions = _partitions(lines)
    history = lines.loc[lines.posting_id.isin(partitions['validation'])].drop(columns=['label', 'marking'])
    if bundle.get('preprocessing_version') == 'cents_v1':
        if not bundle.get('h1_history_sha256'):
            raise ValueError('Frozen cents_v1 serving bundle must include label-free H1 history')
    else:
        # Keep legacy bundles byte-for-byte compatible with their old finalize path.
        from .context import with_history
        bundle['context_reference'] = with_history(bundle['context_reference'], history)
        if 'relation_reference' in bundle:
            from .relations import with_history as add_relation_history
            bundle['relation_reference'] = add_relation_history(bundle['relation_reference'], history)
    test = lines.loc[lines.posting_id.isin(partitions['test'])].copy()
    cutoff = _availability(test).max()
    # Retrospective audit sees only completed records available by this cutoff.
    predictions = score_batch(test, bundle, as_of=cutoff)
    y, markings = _targets(test, predictions.index)
    threshold = bundle['threshold']
    measured = _metrics(y, predictions.score.to_numpy(), threshold)
    predictions['label'], predictions['marking'] = y, markings
    predictions.to_parquet(output / 'predictions.parquet', index=False)
    predictions.to_csv(output / 'predictions.csv', index=False, encoding='utf-8-sig')
    if bundle.get('preprocessing_version') != 'cents_v1':
        save_bundle(bundle, output / 'models.joblib')
    old = json.loads((root / 'outputs/ledger2026/benchmark.json').read_text(encoding='utf-8'))
    report = {'dataset': old['dataset'], 'protocol': old['protocol'],
              'selected_model': plan['selected_model'], 'thresholds': {plan['selected_model']: threshold},
              'metrics': {plan['selected_model']: measured}, 'validation_metrics': plan['validation_metrics'],
              'development_sha256': hashlib.sha256(plan_path.read_bytes()).hexdigest(),
              'audit_as_of': str(cutoff), 'context_mode': bundle['context_mode'],
              'per_type': per_type(markings, predictions.flag.to_numpy()),
              'confidence_95': _confidence(y, predictions.flag.to_numpy()),
              'reference_cluster_confidence_95': cluster_confidence(
                  y, predictions.flag.to_numpy(), reference_component_ids(test, predictions.index)),
              'baseline': old['metrics'][old['selected_model']],
              'holdout_previously_inspected': True, 'system2_used': False,
              'limitations': old['limitations'] + [
                  'Reference features require supplied history/complete batches; unresolved links are missing context, not confirmed anomalies.',
                  'Retrospective period-end audit uses linked records available at the explicit audit cutoff; it is not streaming prediction at each source entry time.',
                  'Specialists use publisher markings as training targets; no true markings are used to route inference.',
                  'H1 validation has few examples per rare type; selection can overfit this period.',
                  'The same previously evaluated H2 period is reused; no untouched external validation is claimed.']}
    if 'reference_consistency' in bundle['model'].models:
        report['limitations'].append('Explicit reference control had only two H1 positives and no H1 false positives; this small support is not proof of fraud precision in another setting.')
        report['reference_control_h1_support'] = plan['control_support_h1']
    if 'user_hours' in bundle['model'].models:
        report['limitations'].append('Explicit working-hours control assumes the TRAIN user roster and habits stay valid; a new user or a changed shift pattern needs refitted habits before its flags mean anything.')
        report['hours_control_support'] = plan['hours_control_support']
    from .review_metrics import review_profile
    report['review_budgets'] = review_profile(predictions.entry_id, y, markings, predictions.score)
    (output / 'benchmark.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    text = '# System 1 — Bağlam ve referans ilişkileri\n\n'
    text += f"Seçilen model: **{plan['selected_model']}**; eşik {threshold:.6f}. Seçim yalnız 2023 eğitim / 2024 H1 doğrulama ile yapıldı. H2 daha önce kullanılmış geliştirme değerlendirmesidir.\n\n"
    text += '| Precision | Recall | F1 | Doğru tespit | Yanlış alarm | Kaçırılan |\n|---:|---:|---:|---:|---:|---:|\n'
    text += f"| %{measured['precision']*100:.1f} | %{measured['recall']*100:.1f} | {measured['f1']:.3f} | {measured['true_positive']} | {measured['false_positive']} | {measured['false_negative']} |\n\n"
    text += '## Tür kırılımı\n\n' + pd.DataFrame(report['per_type']).to_csv(index=False) + '\n'
    text += '\n## Sınırlar\n\n' + '\n'.join('- ' + s for s in report['limitations'])
    (output / 'report.md').write_text(text, encoding='utf-8')
    print(json.dumps(measured, indent=2), flush=True)
    return report


def freeze_operating_modes(output):
    """Persist all operating thresholds from H1 before any evaluation outcomes."""
    plan = json.loads((output / 'development.json').read_text(encoding='utf-8'))
    val = pd.read_parquet(output / 'validation_scores.parquet')
    name = plan['selected_model']
    y, scores = val.label.to_numpy(), val[name].to_numpy()
    precision, recall, thresholds = precision_recall_curve(y, scores)
    modes = {'balanced': {'name': 'Dengeli', 'threshold': plan['threshold'],
                           'selection': 'Maximum H1 validation F1, selected with the model'}}
    balanced = _metrics(y,scores,plan['threshold'])
    already_feasible = balanced['meets_precision_recall_90']
    coverage_target = min(.99,max(.95,balanced['recall']+.02)) if already_feasible else .90
    precision_target = min(.999,max(.98,balanced['precision']+.01)) if already_feasible else .90
    # The policy targets are fixed, rather than selected from H2 performance.
    for key, label, pool, priority in [
        ('coverage', 'Kapsamlı inceleme', np.flatnonzero((recall[:-1] >= coverage_target) & (thresholds <= plan['threshold'])),
         lambda i: (precision[i], recall[i], thresholds[i])),
        ('precision', 'Az yanlış alarm', np.flatnonzero((precision[:-1] >= precision_target) & (thresholds >= plan['threshold'])),
         lambda i: (recall[i], precision[i], thresholds[i])),
    ]:
        pool = [int(i) for i in pool if int(np.sum((scores >= thresholds[i]) & (y == 1))) >= 10]
        if not pool:
            continue
        i = max(pool, key=priority)
        modes[key] = {'name': label, 'threshold': float(thresholds[i]),
                      'target': coverage_target if key=='coverage' else precision_target,
                      'selection': f'H1 validation: recall >={coverage_target:.4f}, maximize precision; threshold no higher than balanced' if key == 'coverage'
                      else f'H1 validation: precision >={precision_target:.4f}, maximize recall; threshold no lower than balanced; minimum10 true hits'}
    for value in modes.values():
        value['validation'] = _metrics(y, scores, value['threshold'])
    frozen = {'selected_model': name, 'modes': modes, 'source': 'H1 validation scores only',
              'scope': 'Additional exploratory operating policies; H2 was previously inspected, not pristine blind testing',
              'validation_scores_sha256': hashlib.sha256((output / 'validation_scores.parquet').read_bytes()).hexdigest(),
              'test_scores_used_for_threshold_selection': False}
    path = output / 'operating_points.json'
    path.write_text(json.dumps(frozen, ensure_ascii=False, indent=2), encoding='utf-8')
    bundle = joblib.load(output / 'models.joblib')
    thresholds = {k:value['threshold'] for k,value in modes.items()}
    if bundle.get('operating_thresholds') != thresholds:
        bundle['operating_thresholds'] = thresholds
        save_bundle(bundle,output / 'models.joblib')
    return frozen


def add_operating_modes(output):
    """Measure pre-frozen H1 operating policies on reused H2."""
    path = output / 'operating_points.json'
    frozen = json.loads(path.read_text(encoding='utf-8')) if path.exists() else freeze_operating_modes(output)
    plan = json.loads((output / 'development.json').read_text(encoding='utf-8'))
    if frozen['selected_model'] != plan['selected_model'] or frozen['modes']['balanced']['threshold'] != plan['threshold']:
        raise ValueError('Operating policy does not match the frozen development model')
    if frozen.get('validation_scores_sha256') and frozen['validation_scores_sha256'] != hashlib.sha256((output / 'validation_scores.parquet').read_bytes()).hexdigest():
        raise ValueError('Validation scores changed after operating policies were frozen')
    modes = frozen['modes']
    predictions = pd.read_parquet(output / 'predictions.parquet')
    report = json.loads((output / 'benchmark.json').read_text(encoding='utf-8'))
    evaluated = {}
    for key, value in modes.items():
        flags = predictions.score.ge(value['threshold']).to_numpy()
        evaluated[key] = {**value, 'test': _metrics(predictions.label.to_numpy(), predictions.score.to_numpy(), value['threshold']),
                          'per_type': per_type(predictions.marking.to_numpy(), flags),
                          'confidence_95': _confidence(predictions.label.to_numpy(), flags),
                          'profile_slices': profile_slice_metrics(
                              predictions, predictions.label.to_numpy(), predictions.score.to_numpy(), value['threshold'])}
    report['operating_modes'] = evaluated
    report['operating_points_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    (output / 'benchmark.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    bundle = joblib.load(output / 'models.joblib')
    thresholds = {k: value['threshold'] for k, value in modes.items()}
    if bundle.get('operating_thresholds') != thresholds:
        bundle['operating_thresholds'] = thresholds
        save_bundle(bundle, output / 'models.joblib')
    with (output / 'report.md').open('a', encoding='utf-8') as handle:
        handle.write('\n\n## Doğrulamadan seçilen çalışma noktaları\n\n')
        handle.write('| Mod | VAL P / R | Test P / R | TP / FP / FN | Eşik |\n|---|---|---|---|---|\n')
        for value in evaluated.values():
            vm, tm = value['validation'], value['test']
            handle.write(f"| {value['name']} | %{vm['precision']*100:.1f} / %{vm['recall']*100:.1f} | %{tm['precision']*100:.1f} / %{tm['recall']*100:.1f} | {tm['true_positive']} / {tm['false_positive']} / {tm['false_negative']} | {value['threshold']:.6f} |\n")
        handle.write('\nPolitikalar H1 skorlarından seçildi. H2 geliştirmede daha önce görülmüştür; yeni kör test iddia edilmez.\n')
    print(json.dumps({k: v['test'] for k, v in evaluated.items()}, indent=2), flush=True)
    return evaluated


def export_example(root, output):
    """Illustrative H1 cases for file upload, never an independent accuracy test."""
    source = load_dataset(root / 'outputs/ledger2026/journal_entries_4203.csv')
    plan = json.loads((output / 'development.json').read_text(encoding='utf-8'))
    validation = pd.read_parquet(output / 'validation_scores.parquet')
    name = plan['selected_model']
    selected = []
    for t in [2, 3, 6, 8]:
        candidates = validation.loc[validation.marking.eq(t)].sort_values(name, ascending=False)
        if len(candidates):
            selected.append(str(candidates.iloc[0].entry_id))
    normal = validation.loc[validation.label.eq(0)].sort_values(name)
    selected.extend([str(normal.iloc[0].entry_id), str(normal.iloc[-1].entry_id)])
    fields = ['posting_id', 'document_date', 'posting_date', 'entered_date', 'gl_account',
              'amount', 'cd_flag', 'user', 'tax_rate', 'ref_id', 'text']
    sample = source.loc[source.posting_id.isin(selected), fields]
    sample.to_csv(output / 'etiketsiz_ornek.csv', sep=';', index=False, encoding='utf-8-sig')
    manifest = {'purpose': 'Illustrative upload cases selected from previously evaluated H1 synthetic ledger; not a new blind accuracy estimate',
                'source_doi': DATASET_ID, 'license': 'CC BY 4.0', 'rows': len(sample),
                'documents': len(selected), 'labels_in_file': False,
                'suggested_audit_as_of': plan['audit_cutoffs']['validation']}
    (output / 'example_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest
