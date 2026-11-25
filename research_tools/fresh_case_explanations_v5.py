"""Post-freeze explanations for a newly found target and an honest false alarm."""
import json
from pathlib import Path
from hashlib import sha256

import joblib
import numpy as np
import pandas as pd
from catboost import Pool

from invoice_benchmark.features import build_features, RAW_FIELDS, CATEGORICAL_COLUMNS
from invoice_benchmark.pair_features_v2 import build_pair_features
from invoice_benchmark.pair_models_v2 import COLUMNS


def cases(root: Path, folder: Path):
    validation = json.loads((folder / 'fresh/validation.json').read_text(encoding='utf-8'))
    network = validation['networks'][0]; location = folder / 'fresh' / str(network['seed'])
    for filename, key in (('source.parquet', 'input_sha256'), ('predictions.parquet', 'predictions_sha256')):
        if sha256((location / filename).read_bytes()).hexdigest() != network[key]: raise ValueError('Fresh explanation input changed')
    raw = pd.read_parquet(location / 'source.parquet').set_index('transaction_id', drop=False)
    predictions = pd.read_parquet(location / 'predictions.parquet').set_index('case_id')
    observable = raw.loc[:, ['transaction_id', *RAW_FIELDS]].reset_index(drop=True)
    pairs, references = build_pair_features(observable)
    features = build_features(observable).join(pairs).loc[:, COLUMNS]
    positive = raw.fraud_injected.eq(1) & raw.fraud_topology.eq('T2_invoice_cycling')
    flagged = predictions.past_v3.ge(float(validation['thresholds']['past_v3']))
    missed_before = predictions.library.lt(float(validation['thresholds']['library']))
    known = references.nearest_reference_id.notna()
    selected = [raw.index[positive & flagged & missed_before & known][0], raw.index[~raw.fraud_injected.astype(bool) & flagged & known][0]]
    parent = root / 'outputs/synb2b_augmented_v3'; original = json.loads((parent / 'freeze.json').read_text(encoding='utf-8'))
    model_file = parent / (original['selected_model'] + '.joblib')
    if sha256(model_file.read_bytes()).hexdigest() != validation['model_files']['past_v3']: raise ValueError('Frozen explanation model changed')
    model = joblib.load(model_file); matrix = features.loc[selected, COLUMNS]
    pool = Pool(matrix, cat_features=CATEGORICAL_COLUMNS)
    contributions = model.model.get_feature_importance(pool, type='ShapValues', thread_count=1)
    margins = np.asarray(model.model.predict(pool, prediction_type='RawFormulaVal', thread_count=1))
    if contributions.shape != (2, len(COLUMNS) + 1) or not np.allclose(contributions.sum(axis=1), margins, atol=1e-8): raise ValueError('SHAP additivity failed')
    actual_scores = model.scores(matrix)
    if not np.allclose(actual_scores, predictions.loc[selected, 'past_v3'], rtol=0, atol=1e-10): raise ValueError('Frozen case predictions changed')
    output = []
    for i, identity in enumerate(selected):
        ids = [identity] + [v for v in references.loc[identity].tolist() if isinstance(v, str)]
        ids = list(dict.fromkeys(ids)); previous = [key for key in ids if key != identity]
        if not previous or not all(raw.loc[key, 'timestamp'] < raw.loc[identity, 'timestamp'] for key in previous): raise ValueError('Future/same-time explanation reference')
        source = [{'id': 'transactions:' + key, 'table': 'Yeni sentetik ağ işlemleri', 'values': raw.loc[key].drop(labels=['fraud_injected', 'fraud_topology']).to_dict()} for key in ids]
        fields = sorted([{'feature': name, 'value': matrix.loc[identity, name], 'contribution': float(contributions[i, j])} for j, name in enumerate(COLUMNS)], key=lambda x: -abs(x['contribution']))
        score, cut = float(actual_scores[i]), float(validation['thresholds']['past_v3'])
        finding = {'id': 'past_context_classifier', 'origin': 'machine_learning', 'control': 'past_context_classifier', 'status': 'review_candidate',
                   'title': 'Geçmiş bağlamlı modelin inceleme adayı', 'expected': 'Kalibrasyonda dondurulmuş eşik: ' + format(cut, '.6g'),
                   'observation': 'Yeni ağdaki model skoru ' + format(score, '.6g') + '; dondurulmuş eşiğin üzerinde.',
                   'explanation': 'Gözlenen alanlar yalnız daha eski işlemlerle kurulan 74 özellik üzerinden puanlandı. Aşağıdaki ölçülmüş katkılar modelin ham logit skorunu açıklar; nedensellik, hile nedeni veya hukuk hükmü değildir. Skor kalibre edilmiş hile olasılığı değildir.',
                   'facts': [{'label': 'Model skoru', 'value': score}, {'label': 'Karar eşiği', 'value': cut},
                             *[{'label': key, 'value': matrix.loc[identity, key]} for key in ('edge_history_count', 'edge_nearamount_7d_count', 'pair_closest_7d_relative_gap', 'pair_same_context_7d_count')]],
                   'evidence_ids': [r['id'] for r in source]}
        output.append({'id': 'synb2b_fresh:' + identity, 'dataset_id': 'synb2b_fresh', 'dataset_name': 'SynB2B · yeni ağ ' + str(network['seed']),
                       'case_id': identity, 'analysis_sha256': validation['freeze_sha256'], 'outcome': 'tp' if bool(raw.loc[identity, 'fraud_injected']) else 'fp',
                       'source_label': bool(raw.loc[identity, 'fraud_injected']), 'predicted': True, 'findings': [finding],
                       'source_records': source, 'source_record_count': len(source), 'source_records_truncated': False,
                       'rag': {'state': 'scope_abstention', 'matches': [], 'reason': 'Yeni sentetik B2B ağında Türkiye kamu kurumu kapsamı doğrulanmadı.', 'legal_verdict_allowed': False},
                       'llm': {'state': 'not_requested', 'model': None, 'draft_text': '', 'explanation_sha256': None, 'binding_validation': None, 'semantic_accuracy': None, 'legal_accuracy': None},
                       'automated_checks': {'case_report_identity_verified': True, 'finding_evidence_resolves': True, 'displayed_source_context_complete': True,
                                            'all_legal_excerpts_verified': False, 'past_references_strictly_earlier': True, 'model_score_reproduced': True, 'shap_additivity_verified': True},
                       'score_explanation': {'method': 'TreeSHAP · raw logit', 'base_value': float(contributions[i, -1]), 'raw_score': float(margins[i]),
                                             'contributions': fields, 'causal': False, 'source_url': 'https://catboost.ai/docs/en/concepts/shap-values'},
                       'expert_review_state': 'pending', 'expert_identity_verified': False})
    return output
