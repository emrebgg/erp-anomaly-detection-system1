"""Pinned research/teaching evidence; all human judgments start pending."""
from hashlib import sha256
import json

from . import registry, performance

ARTIFACT_SHA256 = '68becf0722230fd7ad3ae416965c52014f8ac51dbd2e008e34c71a10dd23455b'


def load(active_reports=None):
    raw = (registry.INDEX.parent / 'research-desk-v5.json').read_bytes()
    if sha256(raw).hexdigest() != ARTIFACT_SHA256: raise ValueError('Araştırma ve inceleme kanıtı doğrulanamadı.')
    value = json.loads(raw)
    if value['version'] != 'research_desk_v5' or value['semantic_accuracy'] is not None or value['legal_accuracy'] is not None:
        raise ValueError('Araştırma doğruluk kapsamı tutarsız.')
    validation = value['targeted_validation']
    if validation['independent_real_world_test'] or not validation['same_generator_only'] or validation['fit_or_threshold_tuning_performed']:
        raise ValueError('Yeni ağ değerlendirmesinin kapsamı tutarsız.')
    for metrics in validation['models'].values(): performance.rates(metrics)
    if len({c['id'] for c in value['review_queue']}) != len(value['review_queue']): raise ValueError('İnceleme kayıt kimlikleri tekrarlanıyor.')
    for case in value['review_queue']:
        if case['expert_review_state'] != 'pending' or case['expert_identity_verified'] or case['llm']['semantic_accuracy'] is not None or case['llm']['legal_accuracy'] is not None:
            raise ValueError('İnsan değerlendirmesi otomatik onaylanamaz.')
    kinds = {e['id']: e['kind'] for e in registry.index()['datasets']}
    for case in value['review_queue']:
        case['source_kind'] = 'synthetic_publisher' if case['dataset_id'] == 'synb2b_fresh' else kinds.get(case['dataset_id'], 'real_public')
        case['active_match'] = (active_reports or {}).get(case['dataset_id']) == case['analysis_sha256']
    return value
