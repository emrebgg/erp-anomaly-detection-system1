"""Context-feature development experiment on the explicitly reused IEEE period."""
import argparse
import gc
import hashlib
import importlib.metadata
import platform
import subprocess
import time
from pathlib import Path

import joblib
import pandas as pd

from anomaly_recognition.integrity import bind_files, json_bytes, sha256, write_json
from erpsim_context.integrity_v2 import read
from payment_benchmark.recall_policy_v2 import MODES, evaluate_policy, select_models
from .context_features_v2 import NewContextFeatures as IeeeFeatures
from .ingest import obtain, load_data
from .integrity_v2 import verify
from .models_v2 import CANDIDATES, ENSEMBLES, PARAMETERS, ContextLearner as IeeeLearner, ensemble_scores
from .splits import split_data

VERSION = 'ieee_context_recall_v2'
OUTPUT = 'outputs/ieee_context_recall_v2'
CODE = ['ieee_benchmark/' + file for file in ('__init__.py', 'ingest.py', 'splits.py', 'features.py',
        'models.py', 'pipeline.py', 'integrity.py', 'context_features_v2.py', 'models_v2.py', 'pipeline_v2.py', 'integrity_v2.py')]
CODE += ['payment_benchmark/recall_policy_v2.py', 'payment_benchmark/metrics.py',
         'anomaly_recognition/integrity.py', 'erpsim_context/integrity_v2.py']
PROTOCOL = {
    'time_windows': 'Relative to first source event: first120days train, next30days validation, all remaining days final test',
    'duplicates': 'Verified equal raw predictors excluding ID/time/target; remove earlier-window copies, retain all final test rows',
    'features': 'Train-only composite-key frequencies, leave-one-out amount contexts, observed cyclic time and mathematical time/D offsets; no target encoding, raw ID/time or labels',
    'candidates': 'Small GPU CatBoost baseline, two stronger GPU CatBoost and two CPU LightGBM fixed sets; equal mean and maximum of all five scores',
    'selection': 'Validation only: precision90, balanced80, recall90 policies with min10TP; infeasible fallback is explicit maxF2',
    'primary_policy': 'balanced80: maximize recall subject to validation precision>=.80, at least10TP',
    'fit': 'All retained training rows; no negative downsampling, SMOTE, early stopping, tuning loop, refit, or calibration',
    'test': 'REUSED previously seen IEEE final period; development comparison only. No v2 transform/prediction before new classifier/feature/policy freeze',
    'prior_test_seen': True,
    'independent_test': False,
    'preflight': 'Source labels and partition class counts known for schema/adequacy only; no test scores used for selection',
}
LIMITATIONS = [
    'Bu dönem v1 sonucunda görüldü: v2 geliştirme karşılaştırmasıdır, bağımsız kör test değildir.',
    'Birleşik anahtarlar gerçek müşteri kimliği değildir. Matematiksel zaman/D farkları hesap açılış tarihi diye yorumlanmaz.',
    'Gerçek Vesta e-ticaret ödemesi; ERP muhasebe veya Türk mevzuatı doğrulaması değildir.',
    'OpenML yarışma verisinin aynasıdır; orijinal Kaggle/IEEE-CIS kullanım koşulları korunur. Ham veri dağıtılmaz.',
    'Yaklaşık altı aylık anonim örneklem; güncel üretim veya başka şirket başarısı garanti edilmez.',
    'Satır kimliği kaynak sırasıdır; müşteri/kart kimliği veya bağımsız müşteri ayrımı kanıtı değildir.',
    'Girdi tekrarı temizliği sonraki etiketsiz X değerlerini kullanır; çevrimdışı zaman değerlendirmesidir.',
    'Yayıncı türetilmiş V/C/D alanlarının geçmiş hesaplama kapsamı bağımsız doğrulanamaz.',
    'Eşik ve model doğrulamada seçilir; doğrulama sonucu iyimser olabilir. Test sonrası ayar yapılmaz.',
    'Recall hedefi doğrulamada sağlansa bile sonraki zamanda sağlanmayabilir; FP ve precision birlikte okunmalıdır.',
    'Skorlar kalibre edilmez; ortalama/maksimum skorlar da hile olasılığı değildir. Katkılar nedensel/hukuki kanıt değildir.',
    'GPU CatBoost eğitimi bit düzeyinde deterministik değildir; bu tamamlanan koşu hash ile sabitlenir.',
]


def atomic_json(path, payload):
    temporary = path.with_suffix('.json.tmp')
    write_json(temporary, payload)
    temporary.replace(path)


def check_dependencies(root, plan):
    for section in ('code_sha256', 'source_sha256'):
        if bind_files(root, list(plan[section])) != plan[section]:
            raise ValueError('IEEE dependency changed during experiment: ' + section)


def store_inputs(output, tables, feature_builder, state):
    if 'inputs' in state:
        if bind_files(output, list(state['inputs'])) != state['inputs']:
            raise ValueError('IEEE input checkpoint changed')
        for name, frame in tables.items():
            pd.testing.assert_frame_equal(pd.read_parquet(output / name), frame, check_dtype=False)
        saved = joblib.load(output / 'features.joblib')
        if saved.output_columns_ != feature_builder.output_columns_:
            raise ValueError('IEEE feature schema checkpoint changed')
        return saved
    if any((output / name).exists() for name in [*tables, 'features.joblib']):
        raise ValueError('Preserve unregistered IEEE feature artifacts')
    for name, frame in tables.items():
        frame.to_parquet(output / name)
    joblib.dump(feature_builder, output / 'features.joblib')
    state['inputs'] = bind_files(output, [*tables, 'features.joblib'])
    atomic_json(output / 'progress.json', state)
    return feature_builder


def fit(name, x, y, categorical, output, state):
    path = output / (name + '.joblib')
    hashes = bind_files(output, ['train_features.parquet', 'train_truth.parquet'])
    if name in state:
        if state[name]['inputs'] != hashes or sha256(path) != state[name]['model_sha256']:
            raise ValueError('IEEE model checkpoint changed')
        return joblib.load(path)
    if path.exists():
        raise ValueError('Preserve unregistered IEEE classifier')
    started = time.monotonic()
    model = IeeeLearner(name, categorical).fit(x, y)
    temporary = path.with_suffix('.joblib.tmp')
    model.save(temporary)
    temporary.replace(path)
    state[name] = {'inputs': hashes, 'model_sha256': sha256(path), 'training_rows': len(x),
                   'training_positives': int(y.sum()), 'seconds': time.monotonic() - started}
    atomic_json(output / 'progress.json', state)
    return model


def run(root, output=None):
    root = Path(root).resolve()
    output = root / OUTPUT if output is None else Path(output).resolve()
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()) and not (output / 'plan.json').exists():
        raise ValueError('Preserve unregistered IEEE output')
    source = obtain(root)
    plan = {'version': VERSION, 'protocol': PROTOCOL, 'limitations': LIMITATIONS,
            'candidates': CANDIDATES + list(ENSEMBLES), 'parameters': PARAMETERS, 'ensembles': ENSEMBLES,
            'code_sha256': bind_files(root, CODE), 'source_sha256': bind_files(root, [
                source.relative_to(root).as_posix(), (source.parent / 'source_metadata.json').relative_to(root).as_posix(),
                'docs/benchmarks/ieee_real_recall_v1/report.json']),
            'environment': {'python': platform.python_version(), 'system': platform.system(),
                'gpu': subprocess.check_output(['nvidia-smi', '--query-gpu=name,memory.total,driver_version',
                    '--format=csv,noheader'], text=True).strip(),
                'packages': {name: importlib.metadata.version(name) for name in (
                    'numpy', 'pandas', 'scikit-learn', 'scipy', 'catboost', 'lightgbm', 'pyarrow', 'joblib', 'requests')}}}
    # JSON normalizes class_weight integer dictionary keys. Bind that same representation.
    plan = __import__('json').loads(json_bytes(plan))
    if (output / 'plan.json').exists() and read(output / 'plan.json') != plan:
        raise ValueError('IEEE partial experiment plan differs')
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / 'plan.json', plan)
    state = read(output / 'progress.json') if (output / 'progress.json').exists() else {}
    frame = load_data(source)
    assignment, groups, summary = split_data(frame)
    print('IEEE split preflight: ' + str(summary), flush=True)
    raw_x = frame.drop(columns=['isFraud', 'TransactionID'], errors='ignore')
    train_ids, validation_ids = assignment.index[assignment.eq('train')], assignment.index[assignment.eq('validation')]
    if not (output / 'freeze.json').exists():
        builder = IeeeFeatures()
        train_x = builder.fit_transform(raw_x.loc[train_ids])
        validation_x = builder.transform(raw_x.loc[validation_ids])
        builder = store_inputs(output, {'train_features.parquet': train_x,
            'train_truth.parquet': frame.loc[train_ids, ['isFraud']], 'validation_features.parquet': validation_x,
            'validation_truth.parquet': frame.loc[validation_ids, ['isFraud']],
            'splits.parquet': pd.DataFrame({'split': assignment, 'group': groups})}, builder, state)
        scores = pd.DataFrame(index=validation_ids)
        for name in CANDIDATES:
            print('IEEE training: ' + name, flush=True)
            model = fit(name, train_x, frame.loc[train_ids, 'isFraud'], builder.categorical, output, state)
            scores[name] = model.scores(validation_x)
            del model
            gc.collect()
        scores = ensemble_scores(scores)
        selections = select_models(frame.loc[validation_ids, 'isFraud'], {name: scores[name] for name in scores})
        candidate_selections = {name: select_models(frame.loc[validation_ids, 'isFraud'],
                                {name: scores[name]}) for name in scores}
        scores.to_parquet(output / 'validation_scores.parquet')
        write_json(output / 'validation_selection.json', selections)
        frozen = {**plan, 'split_summary': summary, 'selections': selections,
                  'candidate_validation_selections': candidate_selections,
                  'feature_schema': {'columns': list(train_x.columns), 'categorical': builder.categorical,
                                     'dropped_train_allnull': builder.dropped_columns_},
                  'model_sha256': bind_files(output, [name + '.joblib' for name in CANDIDATES] + ['features.joblib']),
                  'development_sha256': bind_files(output, sorted(path.name for path in output.glob('*.parquet')))}
        check_dependencies(root, plan)
        write_json(output / 'freeze.json', frozen)
        del train_x, validation_x
        gc.collect()
    else:
        frozen = read(output / 'freeze.json')
        if any(frozen.get(key) != value for key, value in plan.items()):
            raise ValueError('IEEE freeze differs from plan')
        for section in ('model_sha256', 'development_sha256'):
            if bind_files(output, list(frozen[section])) != frozen[section]:
                raise ValueError('IEEE frozen artifacts changed')
        builder = joblib.load(output / 'features.joblib')
    # First test transform and predictions only after all classifier/policy choices freeze.
    test_ids = assignment.index[assignment.eq('test')]
    test_x = builder.transform(raw_x.loc[test_ids])
    scores = pd.DataFrame(index=test_ids)
    for name in CANDIDATES:
        model = joblib.load(output / (name + '.joblib'))
        scores[name] = model.scores(test_x)
        del model
        gc.collect()
    scores = ensemble_scores(scores)
    test_x.to_parquet(output / 'test_features.parquet')
    frame.loc[test_ids, ['TransactionDT', 'isFraud']].to_parquet(output / 'test_truth.parquet')
    scores.to_parquet(output / 'test_scores.parquet')
    metrics = {mode: evaluate_policy(frame.loc[test_ids, 'isFraud'], scores[frozen['selections'][mode]['model']],
                                   frozen['selections'][mode]['threshold']) for mode in MODES}
    # All fixed candidates at their own validation-selected policy cutoffs remain inspectable.
    candidate_selections = frozen['candidate_validation_selections']
    candidate_metrics = {name: {mode: evaluate_policy(frame.loc[test_ids, 'isFraud'], scores[name],
        candidate_selections[name][mode]['threshold']) for mode in MODES} for name in frozen['candidates']}
    check_dependencies(root, plan)
    identity = hashlib.sha256(json_bytes(frozen)).hexdigest()
    report = {**frozen, 'analysis_id': identity, 'evaluation_kind': 'reused_ieee_forward_time_development_v2',
              'erp_performance': None, 'legal_compliance': None, 'system2_used': False,
              'test_metrics': metrics, 'candidate_test_metrics': candidate_metrics, 'primary_policy': 'balanced80'}
    write_json(output / 'report.json', report)
    write_json(output / 'manifest.json', {'schema_version': 1, 'analysis_id': identity,
               'files': bind_files(output, sorted(path.name for path in output.iterdir() if path.is_file()))})
    (output / 'manifest.sha256').write_bytes((sha256(output / 'manifest.json') + '\n').encode('ascii'))
    return verify(root, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = run(args.root)
    print({'selections': result['selections'], 'test_metrics': result['test_metrics']}, flush=True)
