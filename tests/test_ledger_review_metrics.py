import numpy as np
import pytest
from ledger_benchmark.review_metrics import review_profile, wilson_interval


def test_review_profile_preserves_negative_denominator_and_type_blind_spot():
    profile=review_profile(['a','b','c','d'],[1,0,1,0],[1,0,8,0],[.9,.8,.7,.1],budgets=(2,4))
    assert profile[0]['precision']==.5
    assert profile[0]['recall']==.5
    assert profile[0]['type_coverage']==1
    assert profile[0]['macro_type_recall']==.5
    assert profile[0]['per_type'][1]['first_hit_rank']==3
    assert profile[1]['precision']==.5
    assert profile[1]['type_coverage']==2


def test_budget_ties_deterministic_under_input_permutation():
    ids=np.array(['b','a','c']); y=np.array([0,1,1]); t=np.array([0,1,8]); s=np.ones(3)
    first=review_profile(ids,y,t,s,budgets=(1,))
    order=[2,0,1]
    assert first==review_profile(ids[order],y[order],t[order],s[order],budgets=(1,))
    assert first[0]['true_positive']==1


def test_five_examples_do_not_support_precise_type_recall_claim():
    low,high=wilson_interval(1,5)
    assert low<.04 and high>.62
    assert wilson_interval(0,0)==[None,None]
    with pytest.raises(ValueError):
        review_profile(['same','same'],[0,1],[0,8],[.1,.9])
