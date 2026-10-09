"""Cross-run evaluation on external SAP ERPsim labels, without injected labels."""
import hashlib
import html
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, RobustScaler
from sklearn.svm import OneClassSVM
from sklearn.metrics import precision_recall_curve
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from sales_audit.detector import evaluate
from .ingest import obtain, sha256

BENIGN = {'NonFraud', 'Mass_Discount', 'Individual_Discount', 'Scrap'}
EXPECTED = {'normal_1': (54677, 0), 'normal_2': (32337, 0), 'fraud_1': (39430, 24),
            'fraud_2': (36778, 50), 'fraud_3': (37407, 86)}
METADATA = ['Label', 'Belegnummer', 'Position', 'Transaktionsart', 'Erfassungsuhrzeit']


def select_threshold(y, scores, precision_target=.9, minimum_recall=.2):
    # With 50 validation positives, 1 true positive must not establish a reliable 90% operating point.
    precision, recall, thresholds = precision_recall_curve(y, scores)
    p, r = precision[:-1], recall[:-1]
    f1 = 2 * p * r / np.maximum(p + r, 1e-12)
    positives = int(np.asarray(y).sum())
    eligible = (p >= precision_target) & (r >= minimum_recall) & (r * positives >= 10 - 1e-8)
    if eligible.any():
        candidates = np.where(eligible)[0]
        ix = candidates[np.lexsort((thresholds[candidates], p[candidates], r[candidates]))[-1]]
    else:
        ix = int(np.argmax(f1))
    return float(thresholds[ix]), {'precision_target_met': bool(eligible.any()),
        'validation_precision': float(p[ix]), 'validation_recall': float(r[ix]), 'validation_f1': float(f1[ix]),
        'minimum_recall_for_precision_claim': minimum_recall, 'minimum_true_positives_for_precision_claim': 10,
        'strategy': '90% precision with minimum support/recall, otherwise validation max F1; all unique validation thresholds'}


def load_run(raw, name):
    info = pd.read_csv(raw / 'column_information.csv', index_col=0).T
    frame = pd.read_csv(raw / f'{name}.csv', encoding='latin1', dtype=str)
    if len(frame.columns) != len(info):
        raise ValueError('Yayıncı sütun şeması ile CSV uyuşmuyor.')
    frame.columns = info.en.tolist()
    categorical = info.loc[info.cat.astype(float).eq(1), 'en'].tolist()
    numeric = info.loc[info.num.astype(float).eq(1), 'en'].tolist()
    for field in categorical:
        frame[field] = frame[field].fillna('__missing__').str.replace(r'\.0+$', '', regex=True)
    for field in numeric:
        frame[field] = pd.to_numeric(frame[field], errors='raise')
        if np.isinf(frame[field]).any():
            raise ValueError('Sonlu olmayan parasal/miktar alanı.')
    if frame.Label.isna().any():
        raise ValueError('Eksik yayıncı etiketi.')
    frame['is_fraud'] = ~frame.Label.isin(BENIGN)
    expected_rows, expected_frauds = EXPECTED[name]
    if len(frame) != expected_rows or int(frame.is_fraud.sum()) != expected_frauds:
        raise ValueError(f'{name}: sayımlar yayıncı makalesinden farklı.')
    frame['source_row'] = np.arange(len(frame))
    # Publisher joins can repeat a BSEG document/position; source row is the local record ID.
    frame['record_id'] = name + ':row:' + frame.source_row.astype(str)
    frame['document_id'] = name + ':' + frame.Belegnummer
    if frame.record_id.duplicated().any():
        raise ValueError('Koşu içindeki belge/satır kimliği tekrarlı.')
    return frame, categorical, numeric


class MarginalRarity:
    """Transparent, unsupervised rarity; missing values remain a separate category."""
    def fit(self, frame, categorical, numeric):
        self.categorical, self.numeric = categorical, numeric
        self.counts = {k: frame[k].value_counts().to_dict() for k in categorical}
        self.sorted = {k: np.sort(frame[k].dropna().to_numpy()) for k in numeric}
        self.n = len(frame)
        return self

    def contributions(self, frame):
        result = pd.DataFrame(index=frame.index)
        for field, counts in self.counts.items():
            probability = (frame[field].map(counts).fillna(0).to_numpy() + .5) / (self.n + .5 * (len(counts) + 1))
            result[field] = -np.log(probability)
        for field, reference in self.sorted.items():
            values = frame[field].fillna(0).to_numpy()
            low = np.searchsorted(reference, values, side='left')
            high = np.searchsorted(reference, values, side='right')
            # Tie-aware tails keep common zero/constant values from being labelled rare.
            probability = (2 * np.minimum(high + .5, len(reference) - low + .5) / (len(reference) + 1)).clip(1e-12, 1)
            result[field] = np.where(frame[field].isna(), 0, -np.log(probability))
        return result

    def score_samples(self, frame):
        values = self.contributions(frame).to_numpy()
        return np.sort(values, axis=1)[:, -3:].mean(axis=1)


def ranking_metrics(y, scores):
    # Stable source ordering resolves ties; rank metrics are descriptive at these fixed budgets.
    order = np.argsort(-np.asarray(scores), kind='stable')
    truth = np.asarray(y, dtype=int)
    return {str(k): {'reviewed': min(k, len(truth)), 'found': int(truth[order[:k]].sum()),
                     'precision': float(truth[order[:k]].mean()),
                     'recall': float(truth[order[:k]].sum() / max(truth.sum(), 1))} for k in [20, 50, 100, 500]}


def features_only(frame, categorical, numeric):
    fields = categorical + numeric
    if set(fields) & set(METADATA + ['is_fraud', 'record_id', 'document_id', 'source_row']):
        raise ValueError('Etiket/kimlik alanı model girdisine giremez.')
    return frame[fields]


def run(root):
    raw = obtain(root)
    out = root / 'outputs' / 'erpsim'
    out.mkdir(parents=True, exist_ok=True)
    runs = {}
    for name in EXPECTED:
        runs[name], cat, num = load_run(raw, name)
    normal, prior, validation, test = [runs[k] for k in ['normal_2', 'fraud_1', 'fraud_2', 'fraud_3']]
    supervised = pd.concat([normal, prior], ignore_index=True)
    # Each entire simulation run is kept separate; document IDs are qualified by run.
    partitions = [set(supervised.record_id), set(validation.record_id), set(test.record_id)]
    assert all(partitions[i].isdisjoint(partitions[j]) for i in range(3) for j in range(i))
    preprocessor = ColumnTransformer([
        ('categorical', OneHotEncoder(handle_unknown='ignore', sparse_output=False, dtype=np.float32), cat),
        ('numeric', Pipeline([('missing', SimpleImputer(strategy='median', add_indicator=True)),
                              ('scale', RobustScaler())]), num)])
    preprocessor.fit(features_only(supervised, cat, num))
    matrices = {name: preprocessor.transform(features_only(frame, cat, num)).astype(np.float32)
                for name, frame in [('normal', normal), ('supervised', supervised), ('validation', validation), ('test', test)]}
    # The unsupervised models have their own transform fitted only on normal_2.
    from sklearn.base import clone
    unsup_preprocessor = clone(preprocessor).fit(features_only(normal, cat, num))
    unsup_matrices = {name: unsup_preprocessor.transform(features_only(frame, cat, num)).astype(np.float32)
                     for name, frame in [('normal', normal), ('validation', validation), ('test', test)]}
    ratio = (~supervised.is_fraud).sum() / supervised.is_fraud.sum()
    models = {
        'isolation_forest': IsolationForest(n_estimators=250, max_samples=512, random_state=42, n_jobs=2),
        'one_class_svm': OneClassSVM(nu=.01, gamma='scale'),
        'xgboost': XGBClassifier(n_estimators=180, max_depth=3, learning_rate=.05, subsample=.85,
                                 colsample_bytree=.85, scale_pos_weight=float(ratio), random_state=42, n_jobs=2),
        'lightgbm': LGBMClassifier(n_estimators=180, max_depth=3, num_leaves=7, min_child_samples=10,
                                   learning_rate=.05, class_weight='balanced', random_state=42, n_jobs=2, verbosity=-1)}
    score_sets = {'validation': {}, 'test': {}}
    thresholds, selections, timings = {}, {}, {}
    for name, model in models.items():
        start = time.monotonic()
        print(f'ERPsim: {name} eğitim', flush=True)
        unsupervised = name in ['isolation_forest', 'one_class_svm']
        if unsupervised:
            data = unsup_matrices['normal']
            if name == 'one_class_svm':
                data = data[np.random.default_rng(42).choice(len(data), min(5000, len(data)), replace=False)]
            model.fit(data)
        else:
            model.fit(matrices['supervised'], supervised.is_fraud.astype(int))
        for phase in score_sets:
            matrix = unsup_matrices[phase] if unsupervised else matrices[phase]
            score_sets[phase][name] = -model.score_samples(matrix) if unsupervised else model.predict_proba(matrix)[:, 1]
        timings[name] = time.monotonic() - start
    rarity = MarginalRarity().fit(normal, cat, num)
    for phase, frame in [('validation', validation), ('test', test)]:
        score_sets[phase]['marginal_rarity'] = rarity.score_samples(frame)
    models['marginal_rarity'] = rarity
    metrics, doc_metrics, budget_metrics, per_scenario = {}, {}, {}, []
    predictions = test[['record_id', 'document_id', 'source_row', 'Belegnummer', 'Position', 'Transaktionsart', 'Label', 'is_fraud']].copy()
    for name in models:
        thresholds[name], selections[name] = select_threshold(validation.is_fraud.astype(int), score_sets['validation'][name])
        scores = score_sets['test'][name]
        metrics[name] = evaluate(test.is_fraud.astype(int), scores, thresholds[name])
        predictions[f'{name}_score'] = scores
        predictions[f'{name}_flag'] = scores >= thresholds[name]
        budget_metrics[name] = ranking_metrics(test.is_fraud, scores)
        doc = pd.DataFrame({'document': test.document_id, 'label': test.is_fraud, 'score': scores}).groupby('document').agg(label=('label', 'max'), score=('score', 'max'))
        doc_metrics[name] = {**evaluate(doc.label.astype(int), doc.score.to_numpy(), thresholds[name]),
                             'ranking': ranking_metrics(doc.label, doc.score.to_numpy())}
        for scenario, positions in test.groupby('Label').groups.items():
            if scenario in BENIGN:
                continue
            idx = np.array(list(positions))
            per_scenario.append({'model': name, 'scenario': scenario, 'rows': len(idx),
                                 'detected': int((scores[idx] >= thresholds[name]).sum())})
    # Select a model with validation average precision only, before reporting test metrics.
    validation_ap = {name: evaluate(validation.is_fraud.astype(int), score_sets['validation'][name], thresholds[name])['average_precision'] for name in models}
    selected = max(validation_ap, key=validation_ap.get)
    predictions['review_score'] = predictions[f'{selected}_score']
    predictions['review_flag'] = predictions[f'{selected}_flag']
    predictions.to_parquet(out / 'predictions.parquet', index=False)
    predictions.sort_values('review_score', ascending=False).to_csv(out / 'predictions.csv', index=False, encoding='utf-8-sig')
    manifest = json.loads((raw / 'manifest.json').read_text(encoding='utf-8'))
    manifest['files'] = {f'{name}.csv': {'sha256': sha256(raw / f'{name}.csv'),
                                      'rows': len(runs[name]), 'fraud_rows': int(runs[name].is_fraud.sum()),
                                      'documents': int(runs[name].document_id.nunique()),
                                      'fraud_documents': int(runs[name][runs[name].is_fraud].document_id.nunique()),
                                      'repeated_document_position_rows': int(runs[name].duplicated(['Belegnummer', 'Position'], keep=False).sum())} for name in runs}
    feature_hash_train = set(pd.util.hash_pandas_object(features_only(supervised, cat, num), index=False))
    test_hashes = pd.util.hash_pandas_object(features_only(test, cat, num), index=False)
    overlap = test_hashes.isin(feature_hash_train)
    novel_metrics = {name: evaluate(test.loc[~overlap, 'is_fraud'].astype(int), score_sets['test'][name][~overlap], thresholds[name]) for name in models}
    report = {'schema_version': '1.0', 'dataset': manifest, 'seed': 42,
              'label_origin': 'publisher annotations of ERPsim simulated fraud, independent of our rules',
              'protocol': {'unsupervised_train': ['normal_2'], 'supervised_train': ['normal_2', 'fraud_1'],
                           'validation': 'fraud_2', 'test': 'fraud_3',
                           'split_unit': 'complete simulation run; no within-document random split',
                           'supervised_positive_train_rows': int(supervised.is_fraud.sum()),
                           'svm_training_sample': 5000, 'metadata_used_as_features': False,
                           'expert_feature_annotations_used_as_features': False,
                           'threshold_minimum_support': '10 validation true positives and >=20% recall before claiming precision target met'},
              'features': cat + num, 'metadata_excluded': METADATA,
              'metrics': metrics, 'document_metrics': doc_metrics, 'ranking_metrics': budget_metrics,
              'per_scenario': per_scenario, 'thresholds': thresholds, 'threshold_selection': selections,
              'validation_average_precision': validation_ap, 'selected_model': selected,
              'selection_basis': 'highest validation AP, not test performance',
              'cross_run_feature_overlap': {'test_rows_seen_in_training': int(overlap.sum()),
                                            'test_fraud_rows_seen_in_training': int((overlap & test.is_fraud).sum()),
                                            'novel_test_rows': int((~overlap).sum()),
                                            'novel_test_metrics': novel_metrics},
              'timings_seconds': timings, 'system2_used': False,
              'limitations': ['Publisher simulation labels are not verified real-company fraud.',
                              'Only 24 fraudulent rows train supervised models; unseen fraud families are challenging.',
                              'Rows in one document are correlated; document metrics are reported separately.',
                              'Independent runs are not a chronological deployment validation.',
                              'Repeated feature patterns can occur across independent runs; overlap is quantified.',
                              'Raw-data license was not specified in the downloaded README; no redistribution license is assumed.',
                              'ERPsim and BPI schemas differ; these models do not transfer to BPI without an adapter and evaluation.']}
    (out / 'benchmark.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    joblib.dump({'models': models, 'preprocessor': preprocessor, 'unsup_preprocessor': unsup_preprocessor,
                 'thresholds': thresholds, 'categorical': cat, 'numeric': num, 'selected_model': selected}, out / 'models.joblib')
    export_report(report, out)
    print(json.dumps({'selected_model': selected, 'metrics': metrics}, indent=2), flush=True)
    return report


def export_report(report, out):
    metrics = pd.DataFrame(report['metrics']).T[['precision', 'recall', 'f1', 'average_precision', 'tp', 'fp', 'fn']].round(4)
    docs = pd.DataFrame({k: {f: v[f] for f in ['precision', 'recall', 'tp', 'fp', 'fn']} for k, v in report['document_metrics'].items()}).T.round(4)
    text = f'''# System 1 — Bağımsız ERPsim değerlendirmesi

Yayıncı: {report['dataset']['publisher']}
Makale: {report['dataset']['paper']}
Kaynak arşiv SHA256: {report['dataset']['archive_sha256']}

## Veri ve etiketler

SAP ERPsim ortamında oluşturulmuş kamuya açık simülasyon kayıtları. Hile etiketleri yayıncıdan gelir; kendi kurallarımızdan veya sonradan yaptığımız enjeksiyondan türetilmedi. Gerçek şirket hilesi veya Türk mevzuatı doğrulaması değildir.

{pd.DataFrame(report['dataset']['files']).T.to_string()}

## Deney protokolü

Etiketsiz yöntemler normal_2 üzerinde; denetimli yöntemler normal_2 + fraud_1 üzerinde eğitilir. fraud_2 eşik ve model seçimi, fraud_3 son testtir. Aynı belge rastgele bölünmez; bütün koşular ayrıdır. Ön işleme ilgili eğitim verisinde öğrenilir. Etiket, belge/satır kimliği, işlem açıklaması, kayıt saati ve uzman açıklama dosyaları özellik değildir. Simülasyon saatleri gerçek bir takvim zaman ayrımı olarak yorumlanmaz.

Denetimli eğitimde yalnız 24 hileli satır vardır. SVM 5.000 normal satırlık sabit örnekle eğitilir. Model seçimi yalnız doğrulama AP değerine göre: **{report['selected_model']}**. %90 precision için doğrulamada en az 10 doğru tespit ve %20 recall aranır; tek pozitif satır hedefin sağlandığı anlamına gelmez. Koşullar sağlanamazsa eşik doğrulama F1'e göre seçilir. Eşiklerin tamamı yalnız doğrulama skorlarından incelenir.

## Satır düzeyinde son test

{metrics.to_string()}

## Belge düzeyinde son test

Belge skoru satır skorlarının maksimumu; bir satır hileliyse belge pozitiftir. Satırlar bağımsız hile vakaları olarak sayılmaz.

{docs.to_string()}

## İnceleme kapasitesine göre sıralama

Seçilen model için ilk N satır:

{pd.DataFrame(report['ranking_metrics'][report['selected_model']]).T.to_string()}

Seçilen model için ilk N belge:

{pd.DataFrame(report['document_metrics'][report['selected_model']]['ranking']).T.to_string()}

İlk N sıralaması otomatik alarm eşiğinin performansı değildir. Aynı belgenin çok sayıda satırı olabilir; satır sayısı bağımsız hile olayı sayısı olarak yorumlanmaz.

## Örtüşme ve sınırlar

Testte eğitimdekiyle aynı özellik vektörüne sahip satır: {report['cross_run_feature_overlap']['test_rows_seen_in_training']}; bunların hileli sayısı: {report['cross_run_feature_overlap']['test_fraud_rows_seen_in_training']}. Yeni özellik vektörlerindeki ek sonuçlar benchmark.json içinde. Aynı özelliklerin bağımsız koşularda tekrar etmesi mümkündür; bu oran gizlenmez.

''' + '\n'.join('- ' + x for x in report['limitations'])
    (out / 'ERP_SIM_RAPORU.md').write_text(text, encoding='utf-8')
    (out / 'report.html').write_text('<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>System 1 ERPsim raporu</title><style>body{font:16px/1.6 Segoe UI,sans-serif;background:#f2f6fa;color:#16324b;margin:30px}pre{white-space:pre-wrap;overflow-wrap:anywhere}table{border-collapse:collapse;background:white}td,th{padding:10px;border-bottom:1px solid #cbd8e5}.scroll{overflow:auto}</style><h1>System 1 · ERPsim</h1><p>Yayıncı etiketli SAP simülasyonu; gerçek şirket doğruluğu iddiası yok.</p><div class="scroll">' + metrics.to_html(border=0) + '</div><pre>' + html.escape(text) + '</pre></html>', encoding='utf-8')
