from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from research_phase2.common import threshold,capacity_mask,checked
from research_phase2.robustness import corrupt,dropout
from research_phase2.dataco import prepare_orders,temporal_customer_split,predictor_frame,encode_fit,encode,CATEGORIES,NUMERIC
from research_phase2.external import component_groups,cartel_splits,remove_empty_training_features
from research_phase2.sampling import stratified_sample,summarize_annotations


def test_capacity_ties_do_not_use_labels_or_input_order():
    ids=np.array(['c','a','b','d']); scores=np.array([.5,.5,.5,.2])
    chosen=ids[capacity_mask(scores,ids,.5)].tolist()
    assert set(chosen)=={'a','b'}
    order=np.array([2,3,0,1])
    assert set(ids[order][capacity_mask(scores[order],ids[order],.5)])=={'a','b'}
    assert capacity_mask(scores,ids,.01).sum()==1


@pytest.mark.parametrize('scores,ids,fraction',[([np.nan],['a'],.05),([.2,.4],['a','a'],.05),([.2],['a'],0)])
def test_bad_capacity_input_rejected(scores,ids,fraction):
    with pytest.raises(ValueError): capacity_mask(scores,ids,fraction)


def test_calibration_includes_exact_ties_and_respects_precision():
    y=np.r_[np.ones(12),np.zeros(20)]; scores=np.r_[np.repeat(.8,12),np.repeat(.2,20)]
    cut=threshold(y,scores)
    assert cut==.8 and np.mean(y[scores>=cut])==1


def context_frame():
    return pd.DataFrame({'base':np.arange(40),**{f'context__{i}':np.ones(40) for i in range(72)},'context_observed':np.ones(40)},dtype='float32')


def test_dropout_keeps_row_budget_identity_and_original_data():
    x=context_frame(); changed=dropout(x,11)
    assert len(changed)==len(x) and changed.index.equals(x.index)
    assert changed.base.equals(x.base) and x.notna().all().all()
    assert changed.context_observed.eq(0).sum()==10
    assert changed.isna().sum(axis=1).eq(36).sum()==10
    pd.testing.assert_frame_equal(changed,dropout(x,11))
    assert corrupt(x,'missing').filter(like='context__').isna().all().all()


def public_orders():
    rows=[]
    for i in range(100):
        row={'Order Id':i,'Order Item Id':i,'Customer Id':i,'order date (DateOrders)':
             (pd.Timestamp('2016-01-01')+pd.Timedelta(days=i)).strftime('%m/%d/%Y %H:%M'),
             'Order Status':'SUSPECTED_FRAUD' if i%5==0 else 'COMPLETE',
             **{c:'TRANSFER' if c=='Type' else 'A' for c in CATEGORIES},**{c:2. for c in NUMERIC},
             'Delivery Status':'Shipping canceled','Customer Password':'SECRET','Late_delivery_risk':1}
        rows.append(row)
    return pd.DataFrame(rows)


def test_dataco_order_aggregation_excludes_outcomes_and_ids():
    raw=public_orders(); extra=raw.iloc[[0]].copy(); extra['Order Item Id']=1000
    orders,audit=prepare_orders(pd.concat([raw,extra],ignore_index=True))
    x=predictor_frame(orders)
    assert len(orders)==100 and orders.loc['0','num__item_count']==2
    assert orders.loc['0','num__Order Item Total']==4
    assert audit['suspected_orders']==20
    assert not any(c in x for c in ['target','order_time','customer_id','Order Id','Order Status','Delivery Status','Customer Password','Late_delivery_risk'])
    altered=raw.copy(); altered['Delivery Status']='other'; altered['Customer Password']='changed'
    pd.testing.assert_frame_equal(predictor_frame(prepare_orders(raw)[0]),predictor_frame(prepare_orders(altered)[0]))


def test_dataco_rejects_duplicate_item_and_conflicting_order():
    raw=public_orders()
    with pytest.raises(ValueError,match='Duplicate'): prepare_orders(pd.concat([raw,raw.iloc[[0]]]))
    extra=raw.iloc[[0]].copy(); extra['Order Item Id']=1001; extra['Customer Id']=9999
    with pytest.raises(ValueError,match='Conflicting'): prepare_orders(pd.concat([raw,extra]))


def test_dataco_purges_later_customers_and_never_splits_timestamp():
    raw=public_orders(); raw.loc[0,'Customer Id']=90; raw.loc[60,'Customer Id']=91
    orders,_=prepare_orders(raw); role,audit=temporal_customer_split(orders)
    assert role.loc['0']=='purged' and role.loc['60']=='purged'
    assert set(audit['customer_overlap'].values())=={0}
    changed=orders.copy(); changed['target']=1-changed.target
    pd.testing.assert_series_equal(temporal_customer_split(changed)[0],role)


def test_train_only_categories_do_not_learn_from_future():
    orders,_=prepare_orders(public_orders()); x=predictor_frame(orders)
    state=encode_fit(x.iloc[:60]); before=encode(x.iloc[:60],state)
    x.loc[x.index[80:],'Market']='FUTURE_CATEGORY'
    assert list(encode(x.iloc[80:],state))==list(before)
    assert 'FUTURE_CATEGORY' not in state['categories']['Market']
    assert 'Type' not in predictor_frame(orders,True)


def test_empty_feature_selection_uses_train_only_and_is_shared_by_learners():
    parts={'train':pd.DataFrame({'empty':[np.nan,np.nan],'observed':[1.,2.]}),
           'calibration':pd.DataFrame({'empty':[100.],'observed':[np.nan]}),
           'test':pd.DataFrame({'empty':[200.],'observed':[np.nan]})}
    cleaned,removed=remove_empty_training_features(parts)
    assert removed==['empty']
    assert all(list(frame)==['observed'] for frame in cleaned.values())
    assert cleaned['test'].observed.isna().all()


def test_supplier_bridge_unions_distinct_cartels():
    f=pd.DataFrame({'cartel_id':['c1','c2','c2','c3','c4'],'bidder_id':['s1','s1','s2','s2',None]})
    groups=component_groups(f)
    assert groups.iloc[:4].nunique()==1 and groups.iloc[4]!=groups.iloc[0]


def test_cartel_component_split_never_shares_supplier_or_cartel():
    f=pd.DataFrame({'cartel_id':[f'c{i}' for i in range(30)],'bidder_id':[f's{i}' for i in range(30)],'tender_year':np.arange(1990,2020)})
    f.loc[1,'bidder_id']='s0'
    role=cartel_splits(f)['supplier_cartel_components']
    for column in ['cartel_id','bidder_id']:
        assert f.groupby(column).apply(lambda g:role.loc[g.index].nunique(),include_groups=False).max()==1


def test_sampling_rejects_duplicate_annotations_and_bad_weights():
    population=pd.DataFrame({'case_id':['a','b'],'entity_type':['invoice','invoice'],'score':[.8,.2]})
    sample=stratified_sample(population,2,.5); sample['annotation']=1
    duplicated=pd.concat([sample,sample.iloc[[0]]],ignore_index=True)
    with pytest.raises(ValueError,match='unique'): summarize_annotations(duplicated)
    sample.loc[0,'sampling_weight']=2
    with pytest.raises(ValueError,match='weight'): summarize_annotations(sample)


def test_hash_guard_rejects_changed_artifact(tmp_path):
    from finrca_benchmark.core import sha
    p=tmp_path/'model.bin'; p.write_bytes(b'original'); hashes={'model.bin':sha(p)}
    checked(tmp_path,hashes); p.write_bytes(b'changed')
    with pytest.raises(ValueError,match='differs'): checked(tmp_path,hashes)


def test_indexed_public_extractor_matches_original_and_does_not_patch_globals():
    from finrca_benchmark import source
    from joint_finance.features import snapshot
    from research_phase2.fast_finrca import extractor_class
    root=Path(__file__).resolve().parents[1]
    if not (root/'data/finrca/raw'/source.COMMIT).exists():
        pytest.skip('Pinned local FinRCA publisher source not installed')
    origin,_=source.pinned(root); modules=source.modules(origin)
    directory=root/'outputs/joint_finance_v3/worlds/finrca_2026102241/full'
    data=snapshot(directory,modules); module=modules['features']; original=module.parse_date
    indexed=extractor_class(module)(data); reference=module.FeatureExtractor(data)
    for kind,table,key in [('invoice','invoices','invoice_id'),('payment','payments','payment_id'),
                           ('bank_transaction','bank_transactions','bank_transaction_id'),('gl_journal','gl_entries','journal_id')]:
        for row in data.tables[table][:2]:
            route={'case_id':'sample','primary_entity_type':kind,'primary_entity_id':row[key]}
            pd.testing.assert_series_equal(pd.Series(indexed.extract(route)),pd.Series(reference.extract(route)),check_exact=True)
    assert module.parse_date is original
