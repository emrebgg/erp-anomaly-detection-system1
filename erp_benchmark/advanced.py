"""Document-grouped development; all choices frozen before reused-run evaluation."""
import argparse
import html
import json
import re
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import precision_recall_curve
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

from .pipeline import load_run, features_only, ranking_metrics
from .ingest import obtain, sha256
from sales_audit.detector import evaluate

SEED = 42
DEVELOPMENT_RUNS = ['normal_2', 'fraud_1', 'fraud_2']
# Prespecified candidates; no holdout input is loaded during candidate selection.
CANDIDATES = ['catboost_balanced', 'catboost_sqrt', 'lightgbm', 'extra_trees']


def operating_point(y, scores):
    p, r, t = precision_recall_curve(y, scores)
    p, r = p[:-1], r[:-1]
    f = 2 * p * r / np.maximum(p + r, 1e-12)
    eligible = (p >= .9) & (r >= .9)
    indices = np.flatnonzero(eligible) if eligible.any() else np.arange(len(t))
    # Both targets matter; otherwise optimize their harmonic mean.
    i = indices[np.lexsort((t[indices], p[indices], f[indices]))[-1]]
    return float(t[i]), {'both_90_targets_met': bool(eligible.any()),
                         **evaluate(y, scores, float(t[i])),
                         'strategy': 'precision AND recall >=90%, otherwise max OOF F1; tie: precision then threshold'}


def document_folds(frame, n_splits=3):
    truth = frame.groupby('document_id', sort=True).is_fraud.max()
    assignments = {}
    for fold, (_, validation) in enumerate(StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=SEED).split(truth, truth)):
        assignments.update({doc: fold for doc in truth.index[validation]})
    return frame.document_id.map(assignments).to_numpy(), truth.index.to_series().map(assignments).to_numpy()


def safe_ratio(a, b):
    return a.abs().div(b.abs().where(b.abs() > 1e-9)).replace([np.inf, -np.inf], np.nan)


class EconomicFeatures:
    """Whitelisted source features and training-only normal economic reference."""
    def __init__(self, categorical, numeric):
        self.categorical, self.numeric = categorical, numeric

    def base(self, frame):
        x = features_only(frame, self.categorical, self.numeric).copy()
        local, amount, qty = x['amount in local currency'], x['amount'], x['quantity']
        for field in self.numeric:
            x['logabs_' + field] = np.log1p(x[field].abs())
            x['missing_' + field] = x[field].isna().astype(float)
        x['unit_local'] = safe_ratio(local, qty)
        x['unit_amount'] = safe_ratio(amount, qty)
        x['unit_stock'] = safe_ratio(x['total value'], x['total stock'])
        x['local_amount_ratio'] = safe_ratio(local, amount)
        x['quantity_stock_ratio'] = safe_ratio(qty, x['total stock'])
        x['local_stock_value_ratio'] = safe_ratio(local, x['total value'])
        x['amount5_local_ratio'] = safe_ratio(x['amount_5'], local)
        x['discount_local_ratio'] = safe_ratio(x['cash discount base'], local)
        x['amount_log_gap'] = (np.log1p(local.abs()) - np.log1p(amount.abs())).abs()
        x['quantity_entry_gap'] = (qty - x['quantity in entry unit']).abs()
        x['quantity_order_gap'] = (qty - x['quantity in order unit']).abs()
        return x

    def fit(self, normal):
        x = self.base(normal)
        self.reference = {}
        for groups in [('material', 'base unit of measure', 'transaction'), ('transaction', 'account type')]:
            for value in ['unit_local', 'unit_amount', 'logabs_quantity', 'logabs_amount in local currency']:
                grouped = x.groupby(list(groups))[value]
                med = grouped.median()
                deviation = (x[value] - x.set_index(list(groups)).index.map(med)).abs()
                spread = pd.DataFrame({'value': deviation.to_numpy(), 'key': list(x.set_index(list(groups)).index)}).groupby('key').value.median()
                global_median = float(x[value].median())
                global_mad = float((x[value] - global_median).abs().median())
                self.reference[(groups, value)] = (med.to_dict(), spread.to_dict(), grouped.count().to_dict(), global_median, global_mad)
        self.columns = self.transform(normal.iloc[:1]).columns.tolist()
        return self

    def transform(self, frame):
        x = self.base(frame)
        for (groups, value), (med, mad, count, fallback, global_mad) in self.reference.items():
            keys = pd.Series(list(x.set_index(list(groups)).index), index=x.index)
            support = keys.map(count).fillna(0)
            center = keys.map(med).where(support >= 10, fallback)
            scale = keys.map(mad).where(support >= 10, global_mad).fillna(0).clip(lower=.01 * max(abs(fallback), 1) + .01)
            name = 'peer_' + '_'.join(groups) + '_' + value
            x[name + '_deviation'] = ((x[value] - center).abs() / scale).clip(upper=1e6)
            x[name + '_support'] = np.log1p(support)
        # Document snapshots are available at scoring time; no labels enter these aggregates.
        group = x.assign(_doc=frame.document_id.to_numpy()).groupby('_doc')
        x['doc_source_rows'] = frame.document_id.map(frame.document_id.value_counts()).to_numpy()
        for field in ['amount in local currency', 'quantity', 'unit_local', 'unit_amount', 'amount_log_gap']:
            for stat in ['min', 'max', 'mean', 'std']:
                x['doc_' + field + '_' + stat] = group[field].transform(stat).to_numpy()
        for field in ['material', 'vendor', 'transaction', 'account type']:
            x['doc_' + field + '_nunique'] = group[field].transform('nunique').to_numpy()
        # Avoid unsupported JSON punctuation in LightGBM feature names.
        x.columns = [re.sub(r'[^A-Za-z0-9_]', '_', c) for c in x.columns]
        return x


def document_features(frame, rows, categorical):
    cat = [re.sub(r'[^A-Za-z0-9_]', '_', c) for c in categorical]
    group = rows.assign(_doc=frame.document_id.to_numpy()).groupby('_doc', sort=True)
    numeric = [c for c in rows if c not in cat]
    values = group[numeric].agg(['min', 'max', 'mean', 'std'])
    values.columns = [a + '__' + b for a, b in values.columns]
    categories = {}
    for field in cat:
        # Sorted unique category sets are order invariant, unlike the first joined row.
        if rows[field].nunique() == 1:
            categories[field] = pd.Series(rows[field].iloc[0], index=values.index)
        else:
            categories[field] = group[field].unique().map(lambda v: '|'.join(sorted(v)))
        categories[field + '__distinct'] = group[field].nunique()
    return pd.concat([values, pd.DataFrame(categories)], axis=1), cat


def train_model(name, x, y, categorical):
    if name.startswith('catboost'):
        model = CatBoostClassifier(iterations=350, depth=5, learning_rate=.06, l2_leaf_reg=8,
                    auto_class_weights='Balanced' if name.endswith('balanced') else 'SqrtBalanced',
                    random_seed=SEED, thread_count=2, verbose=False, allow_writing_files=False)
        data = x.copy()
        numeric = [c for c in data if c not in categorical]
        data[numeric] = data[numeric].fillna(-999999)
        model.fit(data, y, cat_features=categorical)
        return {'model': model, 'categorical': categorical, 'native': True}
    numeric = [c for c in x if c not in categorical]
    transform = ColumnTransformer([('cat', OneHotEncoder(handle_unknown='ignore', dtype=np.float32), categorical),
                     ('num', SimpleImputer(strategy='median', add_indicator=True, keep_empty_features=True), numeric)], sparse_threshold=1)
    matrix = transform.fit_transform(x)
    if name == 'lightgbm':
        model = LGBMClassifier(n_estimators=350, max_depth=4, num_leaves=15, min_child_samples=5,
                              learning_rate=.04, reg_lambda=8, class_weight='balanced', random_state=SEED, n_jobs=2, verbosity=-1)
    else:
        model = ExtraTreesClassifier(n_estimators=250, min_samples_leaf=1, max_features=.8,
                                     class_weight='balanced', random_state=SEED, n_jobs=2)
    model.fit(matrix, y)
    return {'model': model, 'transform': transform, 'native': False}


def predict(bundle, x):
    if bundle['native']:
        data = x.copy()
        num = [c for c in x if c not in bundle['categorical']]
        data[num] = data[num].fillna(-999999)
    else:
        data = bundle['transform'].transform(x)
    return bundle['model'].predict_proba(data)[:, 1]


def develop(root):
    out = root / 'outputs/erpsim_advanced'
    out.mkdir(parents=True, exist_ok=True)
    frames = []
    for name in DEVELOPMENT_RUNS:
        f, cat, num = load_run(root / 'data/erpsim/raw', name)
        frames.append(f)
    frame = pd.concat(frames, ignore_index=True)
    row_folds, doc_folds = document_folds(frame)
    doc_truth = frame.groupby('document_id', sort=True).is_fraud.max()
    oof = {unit: {name: np.zeros(len(frame) if unit == 'row' else len(doc_truth)) for name in CANDIDATES} for unit in ['row', 'document']}
    fold_reports = []
    for fold in range(3):
        train = frame.loc[row_folds != fold].copy()
        validation = frame.loc[row_folds == fold].copy()
        engineer = EconomicFeatures(cat, num).fit(train.loc[~train.is_fraud])
        train_rows, validation_rows = engineer.transform(train), engineer.transform(validation)
        train_docs, doc_cat = document_features(train, train_rows, cat)
        validation_docs, _ = document_features(validation, validation_rows, cat)
        train_doc_truth = train.groupby('document_id', sort=True).is_fraud.max()
        validation_doc_truth = validation.groupby('document_id', sort=True).is_fraud.max()
        row_cat = [re.sub(r'[^A-Za-z0-9_]', '_', c) for c in cat]
        assert set(train.document_id).isdisjoint(validation.document_id)
        for unit in ['row', 'document']:
            tx, vx, ty, vy, cats = (train_rows, validation_rows, train.is_fraud, validation.is_fraud, row_cat) if unit == 'row' else (train_docs, validation_docs, train_doc_truth, validation_doc_truth, doc_cat)
            for name in CANDIDATES:
                start = time.monotonic()
                print(f'fold={fold} unit={unit} model={name}', flush=True)
                bundle = train_model(name, tx, ty.astype(int), cats)
                scores = predict(bundle, vx)
                oof[unit][name][row_folds == fold if unit == 'row' else doc_folds == fold] = scores
                m = evaluate(vy.astype(int), scores, .5)
                fold_reports.append({'fold': fold, 'unit': unit, 'model': name, 'seconds': time.monotonic() - start, 'positive_train': int(ty.sum()), 'positive_validation': int(vy.sum()), **m})
                print(json.dumps(fold_reports[-1]), flush=True)
    choices, metrics = {}, {}
    for unit, truth in [('row', frame.is_fraud), ('document', doc_truth)]:
        metrics[unit] = {}
        for name, scores in oof[unit].items():
            threshold, m = operating_point(truth.astype(int), scores)
            metrics[unit][name] = {'threshold': threshold, **m}
        # Both precision and recall determine the final operating point; AP breaks ties.
        choices[unit] = max(CANDIDATES, key=lambda name: (metrics[unit][name]['both_90_targets_met'], metrics[unit][name]['f1'], metrics[unit][name]['average_precision']))
    plan = {'seed': SEED, 'development_runs': DEVELOPMENT_RUNS, 'development_rows': len(frame),
            'development_fraud_rows': int(frame.is_fraud.sum()), 'development_documents': len(doc_truth),
            'development_fraud_documents': int(doc_truth.sum()), 'candidates': CANDIDATES,
            'folds': 3, 'split': 'stratified document groups; no row of one document crosses folds',
            'metrics': metrics, 'fold_results': fold_reports, 'selected': choices,
            'holdout_run': 'fraud_3', 'holdout_previously_inspected': True,
            'system2_used': False, 'features': 'economic ratios, normal-training peer residuals, source categories, within-document aggregates',
            'limitations': ['OOF scores are development model/threshold selection results, not an unbiased final test.',
                            'Only 18 positive development documents; three folds test within-run document generalization.',
                            'Final fraud_3 was evaluated in earlier development; it is a reused holdout, not a pristine blind test.',
                            'Same feature patterns can repeat across documents and runs.',
                            'Class-weighted scores are uncalibrated; full-refit score scales can differ from OOF scores.',
                            'Features require complete document snapshots; this is offline batch analysis, not streaming detection.',
                            'Document aggregates describe joined source-row distributions, not deduplicated postings or financial exposure; repeated source rows affect means/counts.',
                            'ERPsim is a publisher-labelled SAP simulation, not real-company or Turkish-law validation.']}
    # Persist selection before final evaluation can read fraud_3.
    (out / 'development.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    np.savez_compressed(out / 'oof_scores.npz', **{unit + '__' + name: s for unit, models in oof.items() for name, s in models.items()}, row_fold=row_folds, document_fold=doc_folds)
    print(json.dumps({'selected': choices, 'metrics': metrics}, indent=2), flush=True)
    return plan


def cluster_intervals(frame, scores, threshold, unit, draws=1000):
    p = pd.DataFrame({'document': frame.document_id, 'y': frame.is_fraud.astype(int), 'flag': scores >= threshold})
    if unit == 'document':
        p = p.groupby('document').agg(y=('y', 'max'), flag=('flag', 'max')).reset_index()
    p['tp'], p['fp'], p['fn'] = p.y.eq(1) & p.flag, p.y.eq(0) & p.flag, p.y.eq(1) & ~p.flag
    groups = p.groupby('document').agg(label=('y', 'max'), tp=('tp', 'sum'), fp=('fp', 'sum'), fn=('fn', 'sum'))
    rng, samples = np.random.default_rng(SEED), []
    positives, negatives = [groups.loc[groups.label.eq(v), ['tp', 'fp', 'fn']].to_numpy() for v in [1, 0]]
    if len(positives) == 0 or len(negatives) == 0 or draws < 1:
        raise ValueError('Bootstrap requires both positive and negative documents and at least one draw.')
    for _ in range(draws):
        tp, fp, fn = (positives[rng.integers(len(positives), size=len(positives))].sum(axis=0) + negatives[rng.integers(len(negatives), size=len(negatives))].sum(axis=0))
        samples.append([tp / max(tp + fp, 1), tp / max(tp + fn, 1)])
    lo, hi = np.quantile(samples, [.025, .975], axis=0)
    return {'method': f'{draws} stratified document-cluster bootstrap draws; observed positive document count fixed',
            'precision': [float(lo[0]), float(hi[0])], 'recall': [float(lo[1]), float(hi[1])]}


def finalize(root):
    raw = obtain(root)
    out = root / 'outputs/erpsim_advanced'
    plan = json.loads((out / 'development.json').read_text(encoding='utf-8'))
    frame = []
    for name in plan['development_runs']:
        f, cat, num = load_run(root / 'data/erpsim/raw', name)
        frame.append(f)
    frame = pd.concat(frame, ignore_index=True)
    engineer = EconomicFeatures(cat, num).fit(frame.loc[~frame.is_fraud])
    rows = engineer.transform(frame)
    docs, doc_cat = document_features(frame, rows, cat)
    bundles = {}
    for unit, name in plan['selected'].items():
        x, y, cats = (rows, frame.is_fraud.astype(int), [re.sub(r'[^A-Za-z0-9_]', '_', c) for c in cat]) if unit == 'row' else (docs, frame.groupby('document_id', sort=True).is_fraud.max().astype(int), doc_cat)
        print(f'full refit {unit} {name}', flush=True)
        bundles[unit] = train_model(name, x, y, cats)
    # Final evaluation begins only after model names and thresholds were frozen in development.json.
    test, _, _ = load_run(root / 'data/erpsim/raw', plan['holdout_run'])
    test_rows = engineer.transform(test)
    test_docs, _ = document_features(test, test_rows, cat)
    scores = {'row': predict(bundles['row'], test_rows), 'document': predict(bundles['document'], test_docs)}
    doc_truth = test.groupby('document_id', sort=True).is_fraud.max()
    result, predictions = {}, test[['record_id', 'document_id', 'source_row', 'Label', 'is_fraud']].copy()
    for unit, truth in [('row', test.is_fraud), ('document', doc_truth)]:
        threshold = plan['metrics'][unit][plan['selected'][unit]]['threshold']
        result[unit] = {'model': plan['selected'][unit], 'threshold': threshold,
                        **evaluate(truth.astype(int), scores[unit], threshold), 'ranking': ranking_metrics(truth, scores[unit])}
        row_scores = scores[unit] if unit == 'row' else test.document_id.map(pd.Series(scores[unit], index=test_docs.index)).to_numpy()
        predictions[unit + '_score'], predictions[unit + '_flag'] = row_scores, row_scores >= threshold
        result[unit]['confidence_95'] = cluster_intervals(test, row_scores, threshold, unit)
    per_scenario = []
    for label, positions in test.loc[test.is_fraud].groupby('Label').groups.items():
        ix = np.array(list(positions))
        per_scenario.append({'scenario': label, 'fraud_rows': len(ix), 'row_detected': int(predictions.loc[ix, 'row_flag'].sum()),
                             'fraud_documents': test.loc[ix].document_id.nunique(),
                             'document_detected': test.loc[ix, 'document_id'][predictions.loc[ix, 'document_flag']].nunique()})
    train_hash = set(pd.util.hash_pandas_object(features_only(frame, cat, num), index=False))
    seen = pd.util.hash_pandas_object(features_only(test, cat, num), index=False).isin(train_hash)
    report = {'development': plan, 'development_sha256': sha256(out / 'development.json'),
              'source_sha256': {name: sha256(raw / (name + '.csv')) for name in plan['development_runs'] + [plan['holdout_run']]},
              'test_rows': len(test), 'test_fraud_rows': int(test.is_fraud.sum()),
              'test_documents': len(doc_truth), 'test_fraud_documents': int(doc_truth.sum()), 'results': result,
              'model_parameters': {u: b['model'].get_params() for u, b in bundles.items()},
              'row_feature_names': list(rows.columns), 'document_feature_names': list(docs.columns),
              'per_scenario': per_scenario, 'overlap': {'seen_rows': int(seen.sum()), 'seen_fraud_rows': int((seen & test.is_fraud).sum()),
                 'novel_row_metrics': evaluate(test.loc[~seen, 'is_fraud'].astype(int), scores['row'][~seen], result['row']['threshold'])},
              'system2_used': False}
    predictions.to_parquet(out / 'predictions.parquet', index=False)
    predictions.to_csv(out / 'predictions.csv', index=False, encoding='utf-8-sig')
    joblib.dump({'models': bundles, 'engineer': engineer, 'categorical': cat, 'numeric': num,
                 'thresholds': {u: result[u]['threshold'] for u in result}}, out / 'models.joblib')
    (out / 'benchmark.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    export_report(report, out)
    print(json.dumps(result, indent=2), flush=True)
    return report


def export_report(report, out):
    dev = report['development']
    text = '# System 1 — Geliştirilmiş ERPsim prototipi\n\n'
    text += 'Kaynak: [Yayıncı veri sayfası](https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/) · [Makale](https://arxiv.org/abs/2206.04460)\n\n'
    text += f"Geliştirme: {dev['development_rows']:,} satır, {dev['development_fraud_rows']} hileli satır, {dev['development_fraud_documents']} hileli belge. Normal_2 + fraud_1 + fraud_2; üç belge gruplu kat. Dört algoritma, satır ve belge modelleri ayrı: sekiz önceden belirlenmiş aday. Model ve eşik yalnız OOF geliştirme sonuçlarıyla seçilir; son koşu seçimden sonra açılır.\n\n"
    text += '## Dondurulmuş modellerin yeniden kullanılan son koşudaki sonuçları\n\n'
    text += '```text\n' + pd.DataFrame({u: {k: m[k] for k in ['model', 'precision', 'recall', 'f1', 'average_precision', 'tp', 'fp', 'fn']} for u, m in report['results'].items()}).T.to_string() + '\n```\n\n'
    text += f"Son koşu: {report['test_rows']:,} satır, {report['test_fraud_rows']} hileli satır; {report['test_documents']:,} belge, {report['test_fraud_documents']} hileli belge. Belge kararı bütün satırlarına gösterilir; bu kararlar satır tespit başarısı olarak sayılmaz.\n\n"
    for unit in ['row', 'document']:
        text += f"## {unit} geliştirme OOF sonuçları (seçim verisi)\n\n```text\n" + pd.DataFrame(dev['metrics'][unit]).T[['precision', 'recall', 'f1', 'average_precision', 'threshold']].to_string() + '\n```\n\n'
        text += f"%95 belge bootstrap aralığı: {json.dumps(report['results'][unit]['confidence_95'], ensure_ascii=False)}\n\n"
    text += '## Sınırlar\n\n' + '\n'.join('- ' + s for s in dev['limitations'])
    text += '\n\nEğitim/test özellik örtüşmesi: ' + json.dumps(report['overlap'], ensure_ascii=False) + '\n'
    (out / 'GELISTIRILMIS_PROTOTIP_RAPORU.md').write_text(text, encoding='utf-8')
    (out / 'report.html').write_text('<!doctype html><html lang="tr"><meta charset="utf-8"><title>System 1 deney raporu</title><style>body{font:16px/1.6 Segoe UI;background:#f5f7fa;color:#172c43;margin:32px}pre{white-space:pre-wrap}</style><h1>System 1 · Geliştirilmiş prototip</h1><pre>' + html.escape(text) + '</pre></html>', encoding='utf-8')


if __name__ == '__main__':
    # Use canonical module classes so joblib can load the artifact in Streamlit.
    from erp_benchmark.advanced import develop as module_develop, finalize as module_finalize
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=['develop', 'finalize', 'all'], default='all')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.phase in ['develop', 'all']:
        obtain(root)
        module_develop(root)
    if args.phase in ['finalize', 'all']:
        module_finalize(root)
