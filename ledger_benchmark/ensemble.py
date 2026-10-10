"""Average the five prespecified counterpart configurations instead of choosing one."""
import hashlib
import json
import shutil

import joblib
import pandas as pd

from .advanced import FrozenScoreModel, LogitMeanModel, operating_point, per_type, save_bundle

NAME = 'counterpart_ensemble'


def develop(root, output, *, parent='ledger2026_counterparts'):
    """Build the log-odds mean of the parent stage's fitted candidates; H1 sets the threshold."""
    source = root / 'outputs' / parent
    output.mkdir(parents=True, exist_ok=True)
    plan = json.loads((source / 'development.json').read_text(encoding='utf-8'))
    bundle = joblib.load(source / 'models.joblib')
    candidates = joblib.load(source / 'candidate_models.joblib')
    # Every fitted configuration of the parent stage is a member; none is picked by H1.
    members = {name: candidates[name].models[name] for name in sorted(candidates)}
    x = pd.read_parquet(source / 'validation_features.parquet')
    truth = pd.read_parquet(source / 'validation_scores.parquet').set_index('entry_id').loc[x.index]
    model = FrozenScoreModel(NAME, {NAME: LogitMeanModel(members)}, {NAME: plan['feature_columns']})
    scores = model.predict_proba(x)[:, 1]
    threshold, measured = operating_point(truth.label.to_numpy(), scores)
    updated = {**plan, 'selected_model': NAME, 'threshold': threshold,
               'parent_development_sha256': hashlib.sha256((source / 'development.json').read_bytes()).hexdigest(),
               'ensemble': 'log-odds mean of every prespecified configuration fitted in the parent stage; no member is selected',
               'ensemble_members': list(members),
               'validation_metrics': {**plan['validation_metrics'],
                                      NAME: {**measured, 'per_type': per_type(truth.marking.to_numpy(), scores >= threshold)}}}
    (output / 'development.json').write_text(json.dumps(updated, indent=2), encoding='utf-8')
    bundle.update(model=model, model_name=NAME, threshold=threshold)
    bundle.pop('operating_thresholds', None)
    save_bundle(bundle, output / 'models.joblib')
    shutil.copyfile(source / 'validation_features.parquet', output / 'validation_features.parquet')
    pd.DataFrame({'entry_id': x.index, 'label': truth.label.to_numpy(), 'marking': truth.marking.to_numpy(),
                  NAME: scores, **{name: truth[name].to_numpy() for name in members}}).to_parquet(
        output / 'validation_scores.parquet', index=False)
    print('FROZEN ' + NAME + ' ' + json.dumps({k: measured[k] for k in ['precision', 'recall', 'f1', 'threshold']}), flush=True)
    return updated
