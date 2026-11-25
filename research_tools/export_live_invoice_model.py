"""Export frozen V3 weights as data, never fit or select a threshold."""
from hashlib import sha256
import gzip
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def encode(value):
    if isinstance(value, (str, int, float, bool)) or value is None: return value
    if isinstance(value, (list, tuple)): return [encode(v) for v in value]
    if isinstance(value, dict): return {str(k): encode(v) for k, v in value.items()}
    return encode(vars(value))


def run():
    import joblib
    import pandas as pd
    from catboost import Pool
    from invoice_benchmark.augmentation_integrity_v3 import verify
    from invoice_benchmark.features import CATEGORICAL_COLUMNS, FEATURE_COLUMNS
    from invoice_benchmark.pair_features_v2 import PAIR_COLUMNS
    columns = [*FEATURE_COLUMNS, *PAIR_COLUMNS]
    binding = verify(ROOT)
    parent = ROOT/'outputs/synb2b_augmented_v3'
    freeze = json.loads((parent/'freeze.json').read_text(encoding='utf-8'))
    original = parent/(freeze['selected_model']+'.joblib')
    trained = joblib.load(original)
    features = pd.read_parquet(parent/'train_features.parquet', columns=columns)
    work = ROOT/'output/research/live-b2b-v1'; work.mkdir(parents=True, exist_ok=True)
    path = work/'exported_model.py'
    trained.model.save_model(str(path), format='python', pool=Pool(features, cat_features=CATEGORICAL_COLUMNS))
    spec = importlib.util.spec_from_file_location('frozen_export', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    model = module.catboost_model
    names = ('float_features_index', 'float_feature_borders', 'binary_feature_count', 'tree_depth',
             'tree_split_border', 'tree_split_feature_index', 'tree_split_xor_mask', 'leaf_values',
             'scale', 'biases', 'model_ctrs', 'ctr_feature_borders', 'dimension', 'one_hot_cat_feature_index')
    assert model.dimension == 1 and not model.one_hot_cat_feature_index
    numeric = [name for name in columns if name not in CATEGORICAL_COLUMNS]
    baseline = {name: float(features[name].median()) for name in numeric}
    baseline.update({name: str(features[name].mode().iloc[0]) for name in CATEGORICAL_COLUMNS})
    data = {'version': 1, 'columns': columns, 'numeric_columns': numeric,
            'categorical_columns': CATEGORICAL_COLUMNS, 'baseline': baseline,
            'hashes': module.cat_features_hashes, 'model': {name: encode(getattr(model, name)) for name in names}}
    target = ROOT/'procurement_desktop/datasets/live-invoices'; target.mkdir(exist_ok=True)
    raw = json.dumps(data, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
    blob = gzip.compress(raw, mtime=0)
    (target/'model.json.gz').write_bytes(blob)
    manifest = {'version': 1, 'name': freeze['selected_model'], 'threshold': freeze['selected_threshold'],
                'model_sha256': sha256(blob).hexdigest(), 'original_model_sha256': sha256(original.read_bytes()).hexdigest(),
                'parent_analysis_id': binding['analysis_id'], 'python_export_sha256': sha256(path.read_bytes()).hexdigest(),
                'feature_sources': {name: sha256((ROOT/name).read_bytes()).hexdigest() for name in
                    ('invoice_benchmark/features.py', 'invoice_benchmark/pair_features_v2.py')},
                'source': {'name': 'SynB2B Fraud', 'author': 'Abhishek Sharma', 'year': 2026,
                           'license': 'CC BY 4.0', 'url': 'https://zenodo.org/records/21668281'},
                'scope': 'same-generator synthetic B2B only', 'independent_real_world_test': False,
                'fit_or_threshold_tuning_performed': False}
    (target/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == '__main__': run()
