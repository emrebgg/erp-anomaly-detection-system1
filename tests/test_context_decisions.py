import numpy as np
import pytest
from context_decisions import decide
from research_metrics import binary_metrics


def test_insufficient_evidence_stays_unknown_and_positive_is_not_removed():
    result=decide([.9,.1,.8],[True,False,False],.5)
    assert result['decisions'].tolist()==[True,None,None]
    assert result['route'].tolist()==['primary','insufficient_evidence','insufficient_evidence']
    metrics=binary_metrics([1,0,1],result['effective_scores'],.5,result['scored_mask'])
    assert metrics['positive_abstentions']==1 and metrics['all_positive_case_detection']==.5
    assert metrics['decision_coverage']==1/3 and result['abstained_records']==2


def test_fallback_uses_its_own_frozen_threshold_and_preserves_primary():
    result=decide([.6,.99,.01],[True,False,False],.5,[.01,.7,.85],.8)
    assert result['decisions'].tolist()==[True,False,True]
    assert result['route'].tolist()==['primary','fallback','fallback']
    assert result['decision_coverage']==1


@pytest.mark.parametrize('kwargs',[{'fallback_scores':[.1]}, {'fallback_threshold':.8},
    {'fallback_scores':[float('nan')],'fallback_threshold':.8}])
def test_partial_or_invalid_fallback_rejected(kwargs):
    with pytest.raises(ValueError): decide([.8],[False],.5,**kwargs)


def test_uncertified_availability_and_nonfinite_primary_rejected():
    with pytest.raises(ValueError): decide([.8],[1],.5)
    with pytest.raises(ValueError): decide([np.nan],[False],.5)
