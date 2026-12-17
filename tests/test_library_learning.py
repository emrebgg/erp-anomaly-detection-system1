from copy import deepcopy
from threading import Event

import numpy as np
import pytest

from procurement_desktop.dataset_library import analysis
from procurement_desktop.dataset_library.features import OperationalFeatures, partition_key
from procurement_desktop.dataset_library.learning import fit_select, threshold, SPECS


def corpus():
    cases=[]
    for i in range(400):
        cases.append({'id':f'C{i}','group_id':f'G{i//2}',
                      'values':{'amount':float(i%13),'category':'one' if i%3 else 'two'},
                      'records':[{'id':f'R{i}','values':{},'table':'test'}],'events':[]})
    entry={'id':'synb2b','numeric_fields':['amount'],'categorical_fields':['category']}
    splits=analysis.group_split(cases,entry)
    labels={c['id']:bool(c['values']['amount']>7) for c in cases}
    return cases,entry,splits,labels


def test_evaluation_labels_never_change_selection_scores_or_model():
    cases,entry,splits,labels=corpus()
    first,scores=fit_select(cases,entry,splits,labels,Event())
    for i in splits['evaluation']:labels[cases[i]['id']]=not labels[cases[i]['id']]
    again,second=fit_select(cases,entry,splits,labels,Event())
    assert first==again and scores==second
    assert first['evaluation_labels_used_for_selection'] is False
    assert first['labels_used_for_training'] is True
    original=deepcopy(SPECS)
    first['parameters']['random_state']=0
    if 'members' in first['parameters']:first['parameters']['members'].append('fake')
    assert SPECS==original


def test_validation_labels_change_selection_not_candidate_training_weights():
    cases,entry,splits,labels=corpus()
    first,_=fit_select(cases,entry,splits,labels,Event())
    for i in splits['calibration']:labels[cases[i]['id']]=not labels[cases[i]['id']]
    again,_=fit_select(cases,entry,splits,labels,Event())
    assert first['candidate_model_sha256']==again['candidate_model_sha256']
    assert first['selection']!=again['selection']


def test_inspection_does_not_change_selection_weights_scores_or_source(monkeypatch):
    from procurement_desktop.dataset_library import learning
    cases,entry,splits,labels=corpus();original=deepcopy(cases)
    first,scores=fit_select(cases,entry,splits,labels,Event())
    assert first['local_inspection']['inspected_cases']==sum(p>=first['threshold'] for p in scores.values())
    assert set(first['_local_inspection'])=={i for i,p in scores.items() if p>=first['threshold']}
    assert any(r['fields'] for r in first['_local_inspection'].values())
    monkeypatch.setattr(learning,'inspect',lambda matrix,*a:[[] for _ in matrix])
    second,again=fit_select(cases,entry,splits,labels,Event())
    assert scores==again and cases==original
    for key in ('candidate_model_sha256','selected_candidate','threshold','selection','tree_sha256','reference_sha256'):
        assert first[key]==second[key]


def test_group_leakage_and_nonbinary_targets_are_rejected():
    cases,entry,splits,labels=corpus()
    labels[cases[0]['id']]=2
    with pytest.raises(ValueError,match='ikili'):fit_select(cases,entry,splits,labels,Event())
    cases,entry,splits,labels=corpus()
    splits['calibration'].append(splits['train'][0])
    with pytest.raises(ValueError,match='kesiş'):fit_select(cases,entry,splits,labels,Event())


def test_unknown_fields_ids_and_evaluation_categories_do_not_fit_references():
    cases,entry,splits,labels=corpus()
    train=[cases[i] for i in splits['train']]
    transform=OperationalFeatures(entry).fit(train);before=transform.fingerprint()
    case=deepcopy(cases[splits['evaluation'][0]])
    original=transform.row(case)
    case.update(id='fake',template_id=999)
    case['values'].update(fraud_injected=True,expected_answer='yes',transaction_id='never_feature')
    assert transform.row(case)==original
    assert transform.fingerprint()==before
    with pytest.raises(ValueError):OperationalFeatures({**entry,'categorical_fields':['fraud_label']}).fit(train).row(case)


def test_few_or_single_class_labels_abstain_and_cancellation_is_honoured():
    cases,entry,splits,labels=corpus()
    result,scores=fit_select(cases,entry,splits,{k:False for k in labels},Event())
    assert result['state']=='insufficient_labels' and not scores
    event=Event();event.set()
    with pytest.raises(InterruptedError):fit_select(cases,entry,splits,labels,event)


def test_duplicate_ledger_patterns_and_cloned_templates_share_partitions():
    base={'id':'normal:1','group_id':'normal:1','values':{},'records':[{'id':'R1','values':{'Betrag Hauswaehr':10,'Menge':2,'Soll/Haben-Kennz_':'S'}}]}
    clone={**deepcopy(base),'id':'fraud:8','group_id':'fraud:8'}
    assert partition_key(base,{'id':'erpsim'})==partition_key(clone,{'id':'erpsim'})
    for c in (base,clone):c['partition_group_id']='same-template'
    assert partition_key(base,{'id':'sap_accounting'})==partition_key(clone,{'id':'sap_changes'})


def test_threshold_decision_and_reported_metrics_are_consistent():
    y=np.array([0,0,1,1,1]);scores=np.array([.1,.5,.5,.8,.9])
    chosen=threshold(y,scores);predicted=scores>=chosen['threshold']
    tp=int((predicted&(y==1)).sum());fp=int((predicted&(y==0)).sum());fn=int((~predicted&(y==1)).sum())
    assert chosen['f1']==pytest.approx(2*tp/(2*tp+fp+fn))


def test_legitimate_erpsim_controls_are_not_fraud_targets():
    from research_tools.prepare_dataset_library import erpsim_label
    for value in ('NonFraud','Mass_Discount','Individual_Discount','Scrap'):
        assert erpsim_label(value) is False
    for value in ('Corporate Injury','Invoice_Kickback_I','Larceny_IV'):
        assert erpsim_label(value) is True
    with pytest.raises(ValueError):erpsim_label('')


def test_chronological_split_preserves_order_and_blocks_duplicate_leakage():
    cases = []
    for i in range(20):
        pkey = 'dup_key' if i in (2, 17) else f'unique_{i}'
        cases.append({
            'id': f'C{i}',
            'group_id': f'G{i}',
            'partition_group_id': pkey,
            'values': {'Amount': float(i)},
            'records': [],
            'events': [],
        })
    splits = analysis.group_split(cases, {'id': 'card_payments_real', 'split_mode': 'chronological'})
    assert splits['evaluation'] == [16, 17, 18, 19]
    assert 2 not in splits['train'] and 2 not in splits['calibration']
    assert max(splits['train']) < min(splits['calibration']) < min(splits['evaluation'])
    pkeys = {s: {cases[i]['partition_group_id'] for i in idxs} for s, idxs in splits.items()}
    assert not (pkeys['train'] & pkeys['calibration'])
    assert not (pkeys['train'] & pkeys['evaluation'])
    assert not (pkeys['calibration'] & pkeys['evaluation'])


def test_eu_cartels_competition_features_fit_only_training_rows():
    train = [
        {'id': 'T1', 'group_id': 'G1', 'values': {
            'country': 'SE', 'tender_year': 2020, 'buyer_id': 'B1', 'bidder_id': 'S1',
            'lot_bidscount': 1, 'bid_price': 100.0, 'lot_estimatedprice': 100.0,
            'tender_estimatedprice': 200.0, 'tender_finalprice': 190.0}},
        {'id': 'T2', 'group_id': 'G2', 'values': {
            'country': 'SE', 'tender_year': 2020, 'buyer_id': 'B1', 'bidder_id': 'S2',
            'lot_bidscount': 3, 'bid_price': 200.0, 'lot_estimatedprice': 220.0,
            'tender_estimatedprice': 220.0, 'tender_finalprice': 200.0}},
    ]
    entry = {'id': 'eu_cartels', 'numeric_fields': ['lot_bidscount', 'bid_price', 'lot_estimatedprice', 'tender_estimatedprice', 'tender_finalprice'], 'categorical_fields': ['country']}
    op = OperationalFeatures(entry).fit(train)
    fp = op.fingerprint()
    ev = {'id': 'E1', 'group_id': 'G9', 'values': {
        'country': 'SE', 'tender_year': 2020, 'buyer_id': 'B1', 'bidder_id': 'S1',
        'lot_bidscount': 1, 'bid_price': 150.0, 'lot_estimatedprice': 100.0,
        'tender_estimatedprice': 300.0, 'tender_finalprice': 300.0}}
    row = op.row(ev)
    assert op.fingerprint() == fp
    assert row['pair_count'] == 1.0
    assert row['pair_share_buyer'] == 0.5
    assert row['buyer_distinct_bidders'] == 2.0
    assert row['bidder_single_bid_rate'] == 1.0
    assert row['relative_bid_country_year'] == pytest.approx(1.0)


def test_ieee_codes_and_domains_are_model_inputs_without_labels():
    entry = {'id': 'ieee_cis_real', 'numeric_fields': ['TransactionAmt', 'C1', 'C2', 'C13'], 'categorical_fields': []}
    case = {'id': 'I1', 'group_id': 'G1', 'values': {
        'TransactionAmt': 10.5, 'C1': 1, 'C2': 1, 'C13': 1, 'card1': '13926', 'addr1': '315',
        'P_emaildomain': 'gmail.com', 'R_emaildomain': None}}
    row = OperationalFeatures(entry).fit([case]).row(case)
    assert row['code:card1'] == 13926.0 and row['code:addr1'] == 315.0
    assert row['domain:P_emaildomain'] == 'gmail.com'
    assert row['domain:R_emaildomain'] == '__missing__'
    assert not any('fraud' in k.lower() or 'label' in k.lower() for k in row)


def test_deep_candidates_join_only_listed_sources():
    from procurement_desktop.dataset_library.learning import DEEP_SPECS, DEEP_DATASETS
    cases, entry, splits, labels = corpus()
    development = {cases[i]['id']: labels[cases[i]['id']] for s in ('train', 'calibration') for i in splits[s]}
    audit, _ = fit_select(cases, entry, splits, development, Event())
    assert entry['id'] not in DEEP_DATASETS
    assert not any(k.split('/', 1)[1] in DEEP_SPECS for k in audit['candidates'])
