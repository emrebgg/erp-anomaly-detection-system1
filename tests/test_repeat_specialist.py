from copy import deepcopy
import json

import numpy as np
import pandas as pd
import pytest

from repeat_specialist import core,metrics,pipeline
from finrca_benchmark.core import write_once


def test_budget_objective_and_fresh_role_separation():
    from payables_model_v2 import core as v2
    from payables_model_v3 import core as v3
    assert len(list(core.fits()))==6 and len(core.SEEDS)==3
    assert core.PARAMETERS['catboost']['loss_function']=='Logloss'
    expected=deepcopy(v2.PARAMETERS); expected['catboost']['loss_function']='Logloss'
    assert core.PARAMETERS==expected and v2.PARAMETERS['catboost']['loss_function']=='MultiClass'
    assert len(core.TEST)*core.WORLD_ROWS==250000
    old=set(v2.SOURCE_CAL+v2.SOURCE_TEST+v3.SOURCE_CAL+v3.SOURCE_TEST)
    assert not (set(core.TEST+core.CALIBRATION)&old)
    assert not (set(core.TEST)&set(core.CALIBRATION))


def test_threshold_requires_precision_and_minimum_tp_in_every_world():
    y=np.r_[np.ones(12,int),np.zeros(12,int)]
    good=np.r_[np.full(12,.9),np.full(12,.1)]
    point=metrics.operating_point([(y,good),(y,good)])
    assert point['feasible'] and point['threshold']==.9 and point['macro_recall']==1
    bad=np.full(24,.9)
    impossible=metrics.operating_point([(y,good),(y,bad)])
    assert impossible=={'threshold':None,'feasible':False,'macro_precision':None,'macro_recall':0.}
    few=np.r_[np.ones(9,int),np.zeros(10,int)]
    assert metrics.operating_point([(few,np.r_[np.full(9,.9),np.full(10,.1)])])['feasible'] is False


def test_null_threshold_does_not_relax_to_a_low_precision_operating_point():
    y=np.array([1,0,4,5]); scores=np.array([.8,.9,.7,.6])
    result=metrics.summary(y,scores,None,['a','b','c','d'])
    assert result['alarm_count']==0 and result['precision'] is None
    assert result['recall']==0 and result['fn']==1 and result['operating_point_available'] is False


def test_other_anomalies_and_outside_enter_focal_false_positive_denominator():
    result=metrics.summary(np.array([1,0,4,5]),np.array([.9,.8,.7,.6]),.5,['a','b','c','d'])
    assert result['tp']==1 and result['fp']==3 and result['precision']==.25
    assert result['other_anomaly_alarms']==result['outside_alarms']==1
    assert result['normal_alarms_per_1000']==1000


def test_ties_use_stable_identity_for_review_budget_and_are_permutation_invariant():
    y=np.r_[1,np.zeros(99,int)].astype(int); scores=np.ones(100)*.5
    ids=np.array(['A']+[f'B{i:03}' for i in range(99)])
    first=metrics.summary(y,scores,.5,ids)
    permutation=np.random.default_rng(11).permutation(100)
    assert first==metrics.summary(y[permutation],scores[permutation],.5,ids[permutation])
    assert first['capacities'][0]['repeat_recall']==1


@pytest.mark.parametrize('y,scores',[
    ([],[]),([1],[np.nan]),([1],[1.1]),([1],[-.1]),([2],[.5]),([1,0],[.5]),
])
def test_invalid_scores_and_unexpected_source_classes_fail(y,scores):
    with pytest.raises(ValueError): metrics.summary(np.asarray(y),np.asarray(scores),.5,[str(i) for i in range(len(y))])


def test_macro_precision_does_not_silently_drop_no_alarm_runs():
    a=metrics.summary(np.array([1,0]),np.array([.9,.1]),.5,['a','b'])
    b=metrics.summary(np.array([1,0]),np.array([.9,.1]),None,['a','b'])
    report=metrics.mean([a,b]); assert report['precision'] is None and report['recall']==.5
    assert report['feasible_runs']==1 and report['runs']==2


def test_paired_interval_uses_world_count_and_is_reproducible():
    first=metrics.paired_interval([.01,.02,.03,.04,.05])
    assert first==metrics.paired_interval([.01,.02,.03,.04,.05])
    assert first['worlds']==5 and first['low']>0 and first['mean']==pytest.approx(.03)
    with pytest.raises(ValueError): metrics.paired_interval([.1])


def test_binary_and_multiclass_native_class_mapping():
    class Model:
        classes_=np.array([0,1,4,5])
        def predict_proba(self,x): return np.tile([.1,.7,.1,.1],(len(x),1))
    x=pd.DataFrame({'x':[1,2]}); info={'classes':[0,1,4,5],'features':['x']}
    assert np.array_equal(pipeline.score(Model(),x,info),[.7,.7])
    info['classes']=[0,1]
    with pytest.raises(ValueError,match='class_order'): pipeline.score(Model(),x,info)


def test_legacy_six_class_reference_has_an_explicit_verified_order():
    from pathlib import Path
    from payables_model_v3.pipeline import control,load
    root=Path(__file__).resolve().parents[1]
    if not (root/'outputs/payables_model_v1').exists():
        pytest.skip('Local V1 fitted reference models not installed')
    info=control(root,'v1_hgb_fixed',11); model=load(root,info)
    assert list(map(int,model.classes_))==list(range(6))
    info['classes']=list(range(6))
    x=pd.DataFrame(np.zeros((2,len(info['features']))),columns=info['features'])
    with __import__('threadpoolctl').threadpool_limits(limits=1):
        assert np.isfinite(pipeline.score(model,x,info)).all()


def test_world_generation_cannot_precede_model_or_threshold_locks(tmp_path,monkeypatch):
    with pytest.raises(FileNotFoundError): pipeline.generate_world(tmp_path,core.CALIBRATION[0],'calibration')
    out=tmp_path/'outputs'/core.VERSION; out.mkdir(parents=True)
    monkeypatch.setattr(pipeline,'models_locked',lambda root:(tmp_path,out,{},{}))
    with pytest.raises(FileNotFoundError): pipeline.generate_world(tmp_path,core.TEST[0],'test')
    with pytest.raises(ValueError,match='unregistered_world_role'): pipeline.generate_world(tmp_path,core.TEST[0],'calibration')
    (out/'freeze.json').write_text('{}')
    with pytest.raises(ValueError,match='calibration_closed'): pipeline.generate_world(tmp_path,core.CALIBRATION[0],'calibration')


def test_no_retraining_or_recalibration_after_locks(tmp_path,monkeypatch):
    out=tmp_path/'outputs'/core.VERSION; out.mkdir(parents=True)
    monkeypatch.setattr(pipeline,'registered',lambda root:(tmp_path,out,{}))
    (out/'models_lock.json').write_text('{}')
    with pytest.raises(ValueError,match='already_locked'): pipeline.train(tmp_path,11)
    monkeypatch.setattr(pipeline,'models_locked',lambda root:(tmp_path,out,{},{}))
    (out/'freeze.json').write_text('{}')
    with pytest.raises(FileExistsError,match='already_frozen'): pipeline.calibrate(tmp_path)


def test_real_binary_learners_handle_native_missing_features_and_weights():
    from catboost import CatBoostClassifier
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.pipeline import Pipeline
    from threadpoolctl import threadpool_limits
    from payables_model_v2.preprocessing import EmptyColumnFiller
    x=pd.DataFrame({'a':np.arange(60,dtype=float),'absent':np.nan}); y=np.array([0]*30+[1]*30); w=np.ones(60)
    models=[CatBoostClassifier(iterations=3,depth=2,thread_count=1,verbose=False,loss_function='Logloss',allow_writing_files=False),
            Pipeline([('empty',EmptyColumnFiller()),('model',HistGradientBoostingClassifier(max_iter=3,min_samples_leaf=5,early_stopping=False))])]
    with threadpool_limits(limits=1):
        models[0].fit(x,y,sample_weight=w); models[1].fit(x,y,model__sample_weight=w)
        for model in models:
            scores=pipeline.score(model,x,{'features':list(x),'classes':[0,1]})
            assert len(scores)==60 and np.isfinite(scores).all()
