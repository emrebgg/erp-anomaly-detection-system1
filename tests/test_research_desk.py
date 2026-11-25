from copy import deepcopy
from hashlib import sha256
import json

import pandas as pd
import pytest

from procurement_desktop.dataset_library import research_desk
from research_tools.research_error_v5 import cohort_summary, outcomes
from research_tools.fresh_network_validation_v5 import prepare_cases


def test_unknown_or_unscored_targets_are_not_negative_and_positive_only_precision_is_undefined():
    rows = [{'case_id': str(i), 'model_scored': i != 4, 'findings': [{'origin': 'machine_learning'}] if i % 2 == 0 else []} for i in range(5)]
    assert outcomes(rows, {'0': True, '1': True, '2': False, '3': None, '4': True}) == {'0': 'tp', '1': 'fn', '2': 'fp'}
    groups = {('scenario', 'positive only'): {'tp': 3, 'fn': 1}, ('country', 'mixed'): {'tp': 3, 'fn': 1, 'fp': 1, 'tn': 4}}
    result = {(c['field'], c['value']): c for c in cohort_summary(groups)}
    assert result['scenario', 'positive only']['precision'] is None
    assert result['scenario', 'positive only']['recall'] == .75
    assert result['country', 'mixed']['precision'] == .75


def test_fresh_library_context_never_consumes_labels_or_scenarios():
    frame = pd.DataFrame([{'transaction_id':str(i),'invoice_id':str(i),'datetime_utc':'2024-01-01','buyer_id':'buyer','supplier_id':'supplier','amount':100+i,
              'payment_terms_days':30,'supplier_bank_account':'bank','supplier_category':'services','buyer_country':'GB','supplier_age_days':i,'fraud_injected':i,'fraud_topology':'type'} for i in range(2)])
    original = frame.copy(deep=True); baseline = prepare_cases(frame, {})
    frame['fraud_injected'] = 999; frame['fraud_topology'] = 'changed'
    assert prepare_cases(frame,{}) == baseline
    assert 'fraud_injected' not in str(baseline) and 'fraud_topology' not in str(baseline)
    assert original.fraud_injected.tolist() == [0,1]


def test_actual_pinned_evidence_and_active_links_do_not_approve_human_judgments(monkeypatch, tmp_path):
    value = research_desk.load(); before = deepcopy(value)
    assert value['targeted_validation']['records'] == 300000
    assert len(value['review_queue']) == len({c['id'] for c in value['review_queue']})
    explained = [c for c in value['review_queue'] if c['dataset_id'] == 'synb2b_fresh']
    assert len(explained) == 2 and {c['outcome'] for c in explained} == {'tp', 'fp'}
    for c in explained:
        details = c['score_explanation']
        assert not details['causal'] and len(details['contributions']) == 74
        assert float(details['base_value']) + sum(float(f['contribution']) for f in details['contributions']) == pytest.approx(float(details['raw_score']), abs=1e-8)
        assert c['automated_checks']['model_score_reproduced'] and c['automated_checks']['past_references_strictly_earlier']
        assert all('fraud' not in f['feature'] and 'label' not in f['feature'] for f in details['contributions'])
    first = value['review_queue'][0]
    linked = research_desk.load({first['dataset_id']: first['analysis_sha256']})
    assert next(c for c in linked['review_queue'] if c['id']==first['id'])['active_match']
    assert all(c['expert_review_state']=='pending' and not c['expert_identity_verified'] for c in linked['review_queue'])
    assert research_desk.load() == before
    path = tmp_path/'research-desk-v5.json'; raw = json.dumps(value).encode(); path.write_bytes(raw)
    monkeypatch.setattr(research_desk.registry, 'INDEX', tmp_path/'catalog.json')
    monkeypatch.setattr(research_desk, 'ARTIFACT_SHA256', sha256(raw).hexdigest())
    path.write_bytes(raw+b' ')
    with pytest.raises(ValueError, match='doğrulanamadı'): research_desk.load()
    value['review_queue'][0]['expert_identity_verified'] = True
    raw = json.dumps(value).encode(); path.write_bytes(raw); monkeypatch.setattr(research_desk,'ARTIFACT_SHA256',sha256(raw).hexdigest())
    with pytest.raises(ValueError, match='otomatik'): research_desk.load()
