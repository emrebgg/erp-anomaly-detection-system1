"""NumPy evaluation of one pinned binary CatBoost export; no native CatBoost."""
from functools import lru_cache
from hashlib import sha256
import gzip
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT/'procurement_desktop/datasets/live-invoices'
# Updated only by a deliberate, independently verified model export.
MANIFEST_SHA256 = 'b92e4b54bc1452ccd0d6766872d3f782c0c39a127273726d0555d94ce255b228'


@lru_cache(maxsize=1)
def load():
    raw = (ARTIFACT/'manifest.json').read_bytes()
    if sha256(raw).hexdigest() != MANIFEST_SHA256: raise ValueError('Canlı model bildirimi değişmiş.')
    manifest = json.loads(raw)
    blob = (ARTIFACT/'model.json.gz').read_bytes()
    if sha256(blob).hexdigest() != manifest['model_sha256']: raise ValueError('Canlı model ağırlıkları doğrulanamadı.')
    for name, expected in manifest['feature_sources'].items():
        if sha256((ROOT/name).read_bytes()).hexdigest() != expected: raise ValueError('Geçmiş özellik motoru değişmiş.')
    data = json.loads(gzip.decompress(blob))
    return manifest, data


def _binary(frame):
    """Match CatBoost float32 input and categorical projection lookups."""
    _, data = load(); model = data['model']; n = len(frame)
    binary = np.zeros((n, model['binary_feature_count']), dtype=np.uint16)
    floats = frame.loc[:, data['numeric_columns']].to_numpy(dtype=np.float32)
    cursor = 0
    for index, borders in zip(model['float_features_index'], model['float_feature_borders'], strict=True):
        if not borders: continue
        # Left: equality remains below the split. NaNs compare false in export.
        binary[:, cursor] = np.searchsorted(np.asarray(borders, dtype=np.float32), floats[:, index], side='left')
        binary[np.isnan(floats[:, index]), cursor] = 0
        cursor += 1
    hashed = np.column_stack([np.array([data['hashes'].get(str(v), 0x7fffffff) for v in frame[name]],
                                       dtype=np.int64).astype(np.uint64) for name in data['categorical_columns']])
    magic = np.uint64(0x4906ba494954cb65)
    ctr_data = model['model_ctrs']['ctr_data']['learn_ctrs']
    ctr_index = 0
    for group in model['model_ctrs']['compressed_model_ctrs']:
        projection = group['projection']; hashes = np.zeros(n, dtype=np.uint64)
        for index in projection['transposed_cat_feature_indexes']:
            hashes = magic * (hashes + magic * hashed[:, index])
        for item in projection['binarized_indexes']:
            x = binary[:, item['bin_index']]
            bit = x == item['value'] if item['check_value_equal'] else x >= item['value']
            hashes = magic * (hashes + magic * bit.astype(np.uint64))
        unique, inverse = np.unique(hashes, return_inverse=True)
        for ctr in group['model_ctrs']:
            table = ctr_data[str(ctr['base_hash'])]; values = []
            kind = ctr['base_ctr_type']
            if kind not in ('Borders', 'FeatureFreq'): raise ValueError('Desteklenmeyen model dönüşümü.')
            for key in unique:
                bucket = table['index_hash_viewer'].get(str(int(key)))
                if bucket is None: good, total = 0, 0
                elif kind == 'FeatureFreq': good, total = table['ctr_total'][bucket], table['counter_denominator']
                else:
                    if table['target_classes_count'] != 2: raise ValueError('Desteklenmeyen hedef sayısı.')
                    good = table['ctr_total'][bucket*2+1]
                    total = table['ctr_total'][bucket*2]+good
                values.append(((good+ctr['prior_num'])/(total+ctr['prior_denom'])+ctr['shift'])*ctr['scale'])
            binary[:, cursor] = np.searchsorted(np.asarray(model['ctr_feature_borders'][ctr_index], dtype=np.float32),
                                                 np.asarray(values, dtype=np.float32)[inverse], side='left')
            cursor += 1; ctr_index += 1
    if cursor != binary.shape[1]: raise ValueError('Model özellik sayısı eşleşmedi.')
    return binary


def raw_scores(frame):
    """Sum leaves in the original tree order, preserving double precision."""
    _, data = load(); model = data['model']; n = len(frame)
    binary = _binary(frame)
    leaves = np.asarray(model['leaf_values'], dtype=float)[:, 0]
    result = np.zeros(n); split_offset = leaf_offset = 0
    for depth in model['tree_depth']:
        indices = np.zeros(n, dtype=np.int64)
        for level in range(depth):
            k = split_offset+level
            condition = (binary[:, model['tree_split_feature_index'][k]] ^ model['tree_split_xor_mask'][k]) >= model['tree_split_border'][k]
            indices |= condition.astype(np.int64) << level
        result += leaves[leaf_offset+indices]
        split_offset += depth; leaf_offset += 1 << depth
    return model['scale']*result + model['biases'][0]


def scores(frame):
    raw = raw_scores(frame)
    # Stable sigmoid; never round before threshold comparison.
    result = np.exp(-np.logaddexp(0., -raw))
    if not np.isfinite(result).all(): raise ValueError('Model geçersiz skor üretti.')
    return result
