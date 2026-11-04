import numpy as np
import pytest
from payables_model_v2 import core, metrics, pipeline, worlds


def test_budget_and_fresh_roles_are_disjoint():
    from payables_model import core as old
    fits=list(core.fits())
    assert len(fits)==21 and len({x[0] for x in fits})==21
    assert set(core.cohorts('calibration')).isdisjoint(core.cohorts('test'))
    assert set(core.cohorts('test')).isdisjoint(old.cohorts('test')+old.cohorts('calibration'))
    assert core.fit_name('shared_catboost',11,'finrca')==core.fit_name('shared_catboost',11,'synb2b')
    assert core.fit_name('specialist_hgb',11,'finrca')!=core.fit_name('specialist_hgb',11,'synb2b')


def test_specialist_native_class_order_maps_to_shared_contract():
    class Fake:
        classes_=np.array([0,1,4,5])
        def predict_proba(self,x):return np.tile([.1,.2,.3,.4],(len(x),1))
    p=pipeline.probabilities(Fake(),np.zeros((2,1)))
    np.testing.assert_allclose(p,[[.1,.2,0,0,.3,.4]]*2)


def test_calibration_penalizes_outside_and_requires_every_world():
    # Twenty targets have scores above 20 normals and an off-target anomaly.
    y=np.r_[np.ones(20,int),np.zeros(20,int),5]
    scores=np.r_[np.linspace(.7,.9,20),np.linspace(.1,.4,20),.65]
    p=np.zeros((41,6));p[:,1]=scores;p[:,0]=1-scores
    data=(y,p,np.repeat('synb2b',41))
    cut=metrics.threshold([data,data])
    assert cut['precision_gate_met']
    m=metrics.summary(y,p,'synb2b',cut['threshold'])
    assert m['target_precision']>=.92 and m['target_recall']==1
    # One development world with only outside cases makes the constraint infeasible.
    other=(np.repeat(5,41),p,np.repeat('synb2b',41))
    assert not metrics.threshold([data,other])['precision_gate_met']


def test_world_interval_resamples_world_means_without_inflating_seed_count():
    result=metrics.interval([.1,.2,.3,.4,.5])
    assert result['worlds']==5
    assert result['low']<result['mean']<result['high']
    assert metrics.interval([.25]*5)['low']==.25
    with pytest.raises(ValueError):metrics.interval([.3])


def test_fresh_calibration_cannot_be_generated_before_selection(tmp_path):
    from finrca_benchmark.core import write_once
    out=tmp_path/'outputs'/core.VERSION
    write_once(out/'plan.json',{'code_sha256':{}})
    with pytest.raises(ValueError,match='selection'):
        worlds.generate(tmp_path,'synb2b',core.SOURCE_CAL[0],'calibration')


def test_test_worlds_cannot_be_generated_before_freeze(tmp_path):
    from finrca_benchmark.core import write_once
    write_once(tmp_path/'outputs'/core.VERSION/'plan.json',{'code_sha256':{}})
    with pytest.raises(FileNotFoundError):
        worlds.generate(tmp_path,'synb2b',core.SOURCE_TEST[0],'test')


def test_source_empty_columns_are_constant_and_partial_missingness_retained():
    import pandas as pd
    from payables_model_v2.preprocessing import EmptyColumnFiller
    x=pd.DataFrame({'absent':[np.nan]*3,'partial':[1.,np.nan,2.]})
    transform=EmptyColumnFiller().fit(x)
    result=transform.transform(x)
    assert result.absent.eq(0).all() and result.partial.isna().sum()==1
    future=pd.DataFrame({'absent':[99.],'partial':[3.]})
    assert transform.transform(future).absent.iloc[0]==0
    with pytest.raises(ValueError):transform.transform(future[['partial','absent']])
