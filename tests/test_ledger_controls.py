import pandas as pd
import numpy as np
from ledger_benchmark.controls import ReferenceConsistencyControl


def test_reference_control_requires_resolved_disjoint_accounts_and_changed_amount():
    x=pd.DataFrame({'context_ref_resolved_count':[0,1,1,1],
                    'context_ref_account_compared_count':[0,1,1,1],
                    'context_ref_account_jaccard_mean':[0,0,.5,0],
                    'context_ref_amount_changed_fraction':[1,1,1,0]})
    np.testing.assert_array_equal(ReferenceConsistencyControl().predict_proba(x)[:,1],[0,1,0,0])
