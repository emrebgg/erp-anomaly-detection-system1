"""Pinned historical development evidence, separate from active run decisions."""
import json
from hashlib import sha256

from . import performance, registry

ARTIFACT_SHA256 = 'bdb2e22dc68589bfc1deafecfc08ec4089d14cebc89ec07d45e8cd426c3b55c6'
ARTIFACT_V5_SHA256 = '38bfff90e90ebd5c4c30fde494326a9692493961a28dfaabc86adab3a77999e0'


def load():
    raw = (registry.INDEX.parent / 'model-trial-v4.json').read_bytes()
    if sha256(raw).hexdigest() != ARTIFACT_SHA256:
        raise ValueError('Model deneyi kanıtı doğrulanamadı.')
    value = json.loads(raw)
    if value['version'] != 'development_model_trial_v4' or value['independent_blind_test'] or value['live_models_changed'] or value['selection_uses_evaluation_labels']:
        raise ValueError('Model deneyi kapsamı tutarsız.')
    if {d['dataset_id'] for d in value['datasets']} != {'synb2b', 'sap_accounting', 'sap_changes', 'erpsim', 'eu_cartels'} or len(value['datasets']) != 5:
        raise ValueError('Model deneyi kaynakları eksik.')
    for dataset in value['datasets']:
        entry = registry.spec(dataset['dataset_id'])
        if any(dataset[k] != entry[k] for k in ('input_sha256', 'labels_sha256')):
            raise ValueError('Model deneyi kaynak sürümü değişti.')
        for scope in ('baseline', 'expanded'):
            performance.rates(dataset['evaluation'][scope])
            if dataset['selected'][scope] not in dataset['candidates']:
                raise ValueError('Model deneyi seçimi bulunamadı.')
    return value


def load_v5():
    raw = (registry.INDEX.parent / 'model-trial-v5.json').read_bytes()
    if sha256(raw).hexdigest() != ARTIFACT_V5_SHA256:
        raise ValueError('V5 model deneyi kanıtı doğrulanamadı.')
    value = json.loads(raw)
    if (value.get('version') != 'development_model_trial_v5' or value.get('independent_blind_test')
            or value.get('live_models_changed') or value.get('selection_uses_evaluation_labels')
            or value.get('legal_validation') or value.get('semantic_validation')):
        raise ValueError('V5 model deneyi kapsamı tutarsız.')
    expected = {'synb2b', 'sap_accounting', 'sap_changes', 'erpsim', 'eu_cartels', 'card_payments_real', 'ieee_cis_real'}
    if {d['dataset_id'] for d in value['datasets']} != expected or len(value['datasets']) != 7:
        raise ValueError('V5 model deneyi kaynakları eksik.')
    for dataset in value['datasets']:
        entry = registry.spec(dataset['dataset_id'])
        if any(dataset[k] != entry[k] for k in ('input_sha256', 'labels_sha256')):
            raise ValueError('V5 model deneyi kaynak sürümü değişti.')
        performance.rates(dataset['baseline'])
        performance.rates(dataset['evaluation'])
    return value
