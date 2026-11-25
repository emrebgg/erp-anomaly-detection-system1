"""Frozen parent models on new publisher-generator networks; never fit or retune."""
from datetime import datetime, timezone
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import pickle

import joblib
import numpy as np
from threadpoolctl import threadpool_limits

from procurement_desktop.dataset_library import analysis, registry
from research_tools.benchmark_library_models_v4 import assessment, scores
from invoice_benchmark.augmentation_integrity_v3 import verify
from invoice_benchmark.pair_replication_v2 import obtain_generator
from invoice_benchmark.features import build_features, RAW_FIELDS
from invoice_benchmark.pair_features_v2 import build_pair_features
from invoice_benchmark.pair_models_v2 import COLUMNS
from invoice_benchmark.augmentation_protocol_v3 import ROLES
from invoice_benchmark.pair_protocol_v2 import SEEDS as OLD_SEEDS, REPLICA_ARGS, GENERATOR_SHA256

ROOT = Path(__file__).resolve().parents[1]
SEEDS = (2026111101, 2026111102, 2026111103)


def digest(path): return sha256(path.read_bytes()).hexdigest()
def dump(path, value): path.write_text(json.dumps(analysis.wire(value), ensure_ascii=False, indent=2), encoding='utf-8')


def prepare_cases(frame, entry):
    """Exact existing library operational context, computed without target columns."""
    local = frame.loc[:, ['buyer_id', 'supplier_id', 'invoice_id', 'transaction_id', 'supplier_bank_account', 'amount', 'payment_terms_days']].copy()
    result = {}
    result['buyer_invoice_repetitions'] = local.groupby(['buyer_id', 'invoice_id']).transaction_id.transform('size')
    result['buyer_amount_repetitions'] = local.groupby(['buyer_id', 'amount']).transaction_id.transform('size')
    result['buyer_bank_supplier_count'] = local.groupby(['buyer_id', 'supplier_bank_account']).supplier_id.transform('nunique')
    result['buyer_supplier_bank_count'] = local.groupby(['buyer_id', 'supplier_id']).supplier_bank_account.transform('nunique')
    result['buyer_supplier_transaction_count'] = local.groupby(['buyer_id', 'supplier_id']).transaction_id.transform('size')
    result['buyer_supplier_amount_ratio'] = local.amount / local.groupby(['buyer_id', 'supplier_id']).amount.transform('median').replace(0, np.nan)
    result['buyer_supplier_terms_delta'] = local.payment_terms_days - local.groupby(['buyer_id', 'supplier_id']).payment_terms_days.transform('median')
    import pandas as pd
    context = pd.DataFrame(result).to_dict('records')
    fields = ['transaction_id', 'invoice_id', 'datetime_utc', 'buyer_id', 'supplier_id', 'amount', 'payment_terms_days', 'supplier_bank_account', 'supplier_category', 'buyer_country', 'supplier_age_days']
    return [{'id': r['transaction_id'], 'group_id': r['buyer_id'], 'values': {k: r[k] for k in fields}, 'learning_values': c}
            for r, c in zip(frame.to_dict('records'), context, strict=True)]


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    if set(SEEDS) & (set(OLD_SEEDS) | {s for values in ROLES.values() for s in values}): raise ValueError('A previously used network seed was reused')
    parent = ROOT / 'outputs/synb2b_augmented_v3'; pair = ROOT / 'outputs/synb2b_pairs_v2'
    manifest = verify(ROOT, parent); frozen = json.loads((parent / 'freeze.json').read_text(encoding='utf-8'))
    previous = json.loads((pair / 'report.json').read_text(encoding='utf-8'))
    paths = {'past_v2': pair / (previous['selected_model'] + '.joblib'), 'past_v3': parent / (frozen['selected_model'] + '.joblib'),
             'library': ROOT / 'output/research/library-model-trial-v4/synb2b.pkl'}
    parent_model = ROOT / 'output/research/library-model-trial-v4/frozen.json'
    parent_choice = next(d for d in json.loads(parent_model.read_text(encoding='utf-8'))['datasets'] if d['dataset_id'] == 'synb2b')
    if digest(paths['library']) != parent_choice['model_file_sha256']: raise ValueError('Library model freeze changed')
    generator = obtain_generator(ROOT)
    if digest(generator) != GENERATOR_SHA256: raise ValueError('Publisher generator changed')
    cuts = {'past_v2': previous['selected_threshold'], 'past_v3': frozen['selected_threshold']}
    library = pickle.loads(paths['library'].read_bytes())['baseline']; cuts['library'] = library[3]
    binding = {'model_files': {k: digest(p) for k, p in paths.items()}, 'thresholds': cuts,
               'runner_sha256': digest(Path(__file__)), 'protocol_sha256': digest(ROOT / 'docs/RESEARCH_DESK_PROTOCOL_V5.md'),
               'parent_analysis_id': manifest['analysis_id'], 'generator_sha256': digest(generator), 'seeds': list(SEEDS),
               'arguments': REPLICA_ARGS, 'test_networks_generated_after_freeze': True, 'fit_or_threshold_tuning_performed': False,
               'same_generator_only': True, 'independent_real_world_test': False}
    dump(output / 'freeze.json', binding); freeze_sha = digest(output / 'freeze.json')
    spec = importlib.util.spec_from_file_location('publisher_generator_v5', generator); module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    models = {k: joblib.load(paths[k]) for k in ('past_v2', 'past_v3')}
    targets = []; pooled = {k: [] for k in paths}; networks = []; entry = registry.spec('synb2b')
    with threadpool_limits(limits=1):
        for seed in SEEDS:
            if digest(output / 'freeze.json') != freeze_sha: raise ValueError('Freeze changed')
            raw = module.generate(REPLICA_ARGS['n'], REPLICA_ARGS['fraud_rate'], seed, REPLICA_ARGS['span_days'], datetime(2024, 1, 1, tzinfo=timezone.utc))
            if len(raw) != 100000 or int(raw.fraud_injected.sum()) != 1500: raise ValueError('Unexpected generated network population')
            for field in ('transaction_id', 'invoice_id', 'buyer_id', 'supplier_id', 'supplier_bank_account'): raw[field] = str(seed) + ':' + raw[field].astype(str)
            folder = output / str(seed); folder.mkdir(); raw.to_parquet(folder / 'source.parquet', index=False)
            observable = raw.loc[:, ['transaction_id', *RAW_FIELDS]]
            features = build_features(observable).join(build_pair_features(observable)[0]).loc[:, COLUMNS]
            values = {k: model.scores(features) for k, model in models.items()}
            name, model, (reference, vectorizer, imputer), cut = library
            cases = prepare_cases(raw, entry)
            values['library'] = scores(name, model, imputer.transform(vectorizer.transform(reference.transform(cases))))
            y = raw.fraud_injected.to_numpy(dtype=bool); metrics = {k: assessment(y, p, cuts[k]) for k, p in values.items()}
            types = []
            for topology in sorted(raw.fraud_topology.dropna().unique()):
                mask = raw.fraud_topology.eq(topology).to_numpy(); support = int(mask.sum())
                types.append({'type': topology, 'support': support, 'models': {k: {'tp': int(np.sum((p >= cuts[k]) & mask)), 'fn': int(np.sum((p < cuts[k]) & mask)), 'recall': float(np.sum((p >= cuts[k]) & mask) / support)} for k, p in values.items()}})
            import pandas as pd
            pd.DataFrame({'case_id': raw.transaction_id, **{k: v for k, v in values.items()}}).to_parquet(folder / 'predictions.parquet', index=False)
            networks.append({'seed': seed, 'records': len(raw), 'metrics': metrics, 'topologies': types, 'input_sha256': digest(folder / 'source.parquet'), 'predictions_sha256': digest(folder / 'predictions.parquet')})
            targets.append(y)
            for key in pooled: pooled[key].append(values[key])
            print(json.dumps(analysis.wire({'seed': seed, 'metrics': metrics})), flush=True)
    if any(digest(paths[k]) != binding['model_files'][k] for k in paths) or digest(Path(__file__)) != binding['runner_sha256']: raise ValueError('Frozen implementation/model changed')
    result = {**binding, 'version': 'fresh_network_validation_v5', 'freeze_sha256': freeze_sha, 'networks': networks,
              'models': {key: assessment(np.concatenate(targets), np.concatenate(p), cuts[key]) for key, p in pooled.items()},
              'records': sum(len(y) for y in targets), 'positive_support': sum(int(y.sum()) for y in targets),
              'scope': 'Yeni sentetik ağlar; aynı yayıncı üreticisi. Bağımsız gerçek şirket doğrulaması değildir.',
              'feature_scope': {'library': 'Tam alıcı grubu içinde retrospektif; ileri işlem tahmini değildir.', 'past_v2': '74 yalnız daha eski işlem özelliği; ağ başlangıcında geçmiş boş.', 'past_v3': 'Aynı 74 geçmiş özelliği; ayrı öğrenme ve doğrulama ağlarıyla eğitilmiş donmuş model.'}}
    dump(output / 'validation.json', result)
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(); parser.add_argument('--output', type=Path, required=True); args = parser.parse_args(); run(args.output.resolve())
