from copy import deepcopy
import math

import pytest

from procurement_desktop.dataset_library.features import OperationalFeatures
from procurement_desktop.dataset_library.reference import GroupReference, training_rows


def corpus():
    cases=[{'id':f'C{i}','group_id':f'B{i//2}','values':{
        'buyer_id':f'B{i//2}','invoice_id':f'I{i}','supplier_id':'shared','supplier_bank_account':'bank',
        'amount':i+1.},'records':[],'events':[]} for i in range(40)]
    return cases,{'id':'synb2b','numeric_fields':['amount'],'categorical_fields':[]}


def test_training_reference_never_contains_held_group_and_preserves_source():
    cases,entry=corpus();before=deepcopy(cases)
    legacy=OperationalFeatures(entry).fit(cases).transform(cases)
    rows=training_rows(cases,entry,list(range(len(cases))))
    assert all(r['reference_count:buyer_id']>0 for r in legacy)
    assert all(r['reference_fraction:buyer_id']==r['reference_fraction:invoice_id']==0 for r in rows)
    assert all(math.isnan(r['relative_amount:buyer_id']) for r in rows)
    assert all(r['reference_fraction:supplier_id']==1 for r in rows)
    assert cases==before


def test_own_group_cannot_change_its_reference_denominator():
    cases,entry=corpus();indices=list(range(len(cases)));before=training_rows(cases,entry,indices)
    cases[0]['values']['amount']*=100;cases[1]['values']['amount']*=100
    after=training_rows(cases,entry,indices)
    assert after[0]['relative_amount:supplier_id']==pytest.approx(before[0]['relative_amount:supplier_id']*100)
    assert after[0]['reference_fraction:supplier_id']==before[0]['reference_fraction:supplier_id']


def test_unknown_entity_keys_are_not_a_shared_fake_entity():
    cases,entry=corpus()
    for c in cases:
        c['values'].update(buyer_id=None,invoice_id='',supplier_id=' ',supplier_bank_account=None)
    ref=GroupReference(entry).fit(cases);row=ref.row(cases[0])
    assert all(not values for values in ref.counts.values())
    assert row['supplier_bank_reference_known']==0
    assert row['reference_fraction:buyer_id']==row['reference_fraction:supplier_id']==0
    assert math.isnan(row['relative_amount:buyer_id'])


def test_single_training_group_abstains_and_checkpoint_is_used():
    cases,entry=corpus()
    for c in cases:c['group_id']='same'
    with pytest.raises(ValueError,match='reference unavailable'):training_rows(cases,entry,list(range(len(cases))))
    def stop():raise InterruptedError('cancelled')
    with pytest.raises(InterruptedError):training_rows(cases,entry,[0],stop)
