"""Expert-labelled public procurement text pilot, separate from unsupervised experiments."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import unicodedata

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, f1_score, precision_score, recall_score
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import FeatureUnion, Pipeline

from .pipeline import write
from .source import digest

COMMIT = '7dd1c1fc7fa8e4187bd25d6462be38c5947e3943'
SOURCES = {
    'train': (1454, 4437827, '6cb02246394428fff054e0822f5af7fd69a9af2d4213169b60e2cebc3b71eeb3'),
    'validation': (182, 605039, '3ff97a5b4386b64071c3d6caadd86ea36c1910234505863ee8eb602f769e1751'),
    'test': (182, 604373, '454181021c1cd19acb1a2f204abb5df48bf383a62dbf4889e31bb17465082496'),
}
LABELS = ['certidao_protesto', 'certificado_boas_praticas', 'comprovante_localizacao',
          'idoneidade_financeira', 'integralizado', 'licenca_ambiental', 'n_min_max_limitacao_atestados']
MODELS = ['word_tfidf', 'word_char_tfidf']
CODE = ['general_benchmark/' + n for n in ['bidcorpus.py', 'pipeline.py', 'source.py']]
THRESHOLDS = [round(.1 + i * .05, 2) for i in range(17)]


def normalized_text_hash(text):
    value = re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', text).casefold()).strip()
    return hashlib.sha256(value.encode('utf8')).hexdigest()


def obtain(root, split):
    rows, size, checksum = SOURCES[split]
    filename = split + '-00000-of-00001.parquet'
    path = root / 'data/general_adbench/bidcorpus_audit' / filename
    if not path.exists():
        url = f'https://huggingface.co/datasets/tcepi/bidCorpus/resolve/{COMMIT}/bidCorpus_gold/{filename}'
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        if len(response.content) != size or hashlib.sha256(response.content).hexdigest() != checksum:
            raise ValueError('BidCorpus download checksum differs')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    if path.stat().st_size != size or digest(path) != checksum:
        raise ValueError('Preserve changed BidCorpus source')
    frame = pd.read_parquet(path)
    if len(frame) != rows or list(frame.columns) != ['text'] + LABELS or frame.isna().any().any():
        raise ValueError('Unexpected BidCorpus schema')
    if not all(isinstance(t, str) and t.strip() for t in frame.text) or not frame[LABELS].isin([0, 1]).all().all():
        raise ValueError('Unexpected BidCorpus text/targets')
    return path, frame


def estimator(name):
    if name not in MODELS:
        raise ValueError('Unknown fixed text estimator')
    word = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=30000, sublinear_tf=True, strip_accents='unicode')
    features = word if name == 'word_tfidf' else FeatureUnion([
        ('word', word), ('char', TfidfVectorizer(analyzer='char_wb', ngram_range=(3, 5), min_df=2,
            max_features=60000, sublinear_tf=True, strip_accents='unicode'))])
    return Pipeline([('features', features), ('classifier', OneVsRestClassifier(
        LogisticRegression(C=4, solver='liblinear', max_iter=1000, random_state=42), n_jobs=1))])


def choose_threshold(y, scores):
    if y.shape != scores.shape or not np.isfinite(scores).all():
        raise ValueError('Aligned finite validation scores required')
    return max(THRESHOLDS, key=lambda threshold: (f1_score(y, scores >= threshold, average='micro', zero_division=0), threshold))


def evaluate(y, score, threshold):
    if y.shape != score.shape or not np.isfinite(score).all():
        raise ValueError('Aligned finite multilabel scores required')
    predicted = score >= threshold
    result = {'documents': len(y), 'threshold': threshold, 'subset_accuracy': float(accuracy_score(y, predicted))}
    for average in ('micro', 'macro'):
        for name, function in [('precision', precision_score), ('recall', recall_score), ('f1', f1_score)]:
            result[name + '_' + average] = float(function(y, predicted, average=average, zero_division=0))
    result['per_label'] = {}
    for i, label in enumerate(LABELS):
        truth, flags = y[:, i].astype(bool), predicted[:, i]
        result['per_label'][label] = {'positives': int(truth.sum()), 'tp': int((truth & flags).sum()),
            'fp': int((~truth & flags).sum()), 'fn': int((truth & ~flags).sum()),
            'f1': float(f1_score(truth, flags, zero_division=0)),
            'average_precision': float(average_precision_score(truth, score[:, i])) if truth.any() else None}
    return result


def verify(root, output):
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    for base, key in [(root, 'code_sha256'), (root, 'source_sha256'), (output, 'files_sha256')]:
        for name, checksum in manifest[key].items():
            if digest(base / name) != checksum:
                raise ValueError('Frozen BidCorpus artifact differs: ' + name)
    return json.loads((output / 'report.json').read_text(encoding='utf8'))


def run(root):
    root = Path(root).resolve()
    output = root / 'outputs/bidcorpus_text_v1'
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Preserve partial BidCorpus experiment; inspect before starting another version')
    frames, source_paths = {}, []
    for split in SOURCES:
        path, frames[split] = obtain(root, split)
        source_paths.append(path.relative_to(root).as_posix())
    groups = {split: set(frame.text.map(normalized_text_hash)) for split, frame in frames.items()}
    overlaps = {a + '__' + b: len(groups[a] & groups[b]) for a, b in [('train', 'validation'), ('train', 'test'), ('validation', 'test')]}
    if any(overlaps.values()):
        raise ValueError('Exact normalized text overlaps official splits; define a separate protocol before training')
    output.mkdir(parents=True, exist_ok=True)
    code_hashes = {p: digest(root / p) for p in CODE}
    source_hashes = {p: digest(root / p) for p in source_paths}
    plan = {'version': 'bidcorpus_text_v1', 'dataset_commit': COMMIT, 'subset': 'bidCorpus_gold',
        'source': 'https://huggingface.co/datasets/tcepi/bidCorpus', 'license': 'apache-2.0', 'labels': LABELS,
        'supervision': 'Expert-labelled multilabel procurement red flags, NOT confirmed fraud',
        'split': 'Published HF train/validation/test 1454/182/182; not the paper five-fold average',
        'normalized_text_overlaps': overlaps, 'models': {n: repr(estimator(n)) for n in MODELS},
        'primary': 'word_char_tfidf', 'baseline': 'word_tfidf', 'model_selection': None,
        'threshold_selection': 'One global threshold per fixed model; max validation micro F1; ties higher threshold',
        'thresholds': THRESHOLDS, 'training': 'Train split only; no train+validation refit; TFIDF vocabulary/IDF train only',
        'paper_table_9': {'jurisbert_f1': .9293, 'evaluation': 'Five-fold average; metric averaging not verified; not a same-split comparator'},
        'code_sha256': code_hashes, 'source_sha256': source_hashes,
        'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'scikit-learn', 'pandas', 'joblib']}}
    write(output / 'plan.json', plan)
    models, thresholds, validation = {}, {}, {}
    for name in MODELS:
        model = estimator(name).fit(frames['train'].text, frames['train'][LABELS].to_numpy())
        scores = model.predict_proba(frames['validation'].text)
        threshold = choose_threshold(frames['validation'][LABELS].to_numpy(), scores)
        thresholds[name] = threshold
        validation[name] = evaluate(frames['validation'][LABELS].to_numpy(), scores, threshold)
        models[name] = model
        joblib.dump(model, output / (name + '.joblib'))
        print('fit and calibrate', name, flush=True)
    write(output / 'freeze.json', {'plan_sha256': digest(output / 'plan.json'), 'thresholds': thresholds,
        'validation': validation, 'models_sha256': {n: digest(output / (n + '.joblib')) for n in MODELS}, 'test_predictions_computed': False})
    if {p: digest(root / p) for p in CODE} != code_hashes:
        raise ValueError('Code changed before BidCorpus test')
    truth = frames['test'][LABELS].to_numpy()
    results = {}
    predictions = {'y': truth}
    for name in MODELS:
        scores = models[name].predict_proba(frames['test'].text)
        results[name] = evaluate(truth, scores, thresholds[name])
        predictions[name] = scores
    np.savez_compressed(output / 'test_predictions.npz', **predictions)
    report = {'version': 'bidcorpus_text_v1', 'plan': plan, 'validation': validation, 'test': results,
        'published_result_beaten': None, 'confirmed_fraud_performance': None,
        'primary_micro_f1_delta_pp': (results['word_char_tfidf']['f1_micro'] - results['word_tfidf']['f1_micro']) * 100,
        'limitations': ['Text red-flag labels are not confirmed corruption or fraud.',
            'Only 182 test notices; rare labels have as few as two positives.',
            'Exact normalized text overlap is zero, but near-duplicate templates/buyer independence cannot be excluded.',
            'The paper reports five-fold averages; this is one HF published split, so direct numerical superiority is not established.',
            'Portuguese/Brazilian tender qualification clauses, not Turkish law, hospital invoices or ERP event logs.']}
    write(output / 'report.json', report)
    write(output / 'manifest.json', {'code_sha256': code_hashes, 'source_sha256': source_hashes,
        'files_sha256': {p.name: digest(p) for p in output.iterdir() if p.is_file()}})
    return verify(root, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    report = run(args.root)
    print(json.dumps({name: {k: v for k, v in metrics.items() if k != 'per_label'} for name, metrics in report['test'].items()}, indent=2))
