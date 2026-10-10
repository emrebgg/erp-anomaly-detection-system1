import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from ledger_benchmark.advanced import score_batch, transform
from ledger_benchmark.context import with_history
from ledger_benchmark.core import load_dataset
from ledger_benchmark.relations import with_history as relation_history

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('folder',['ledger2026_robust','ledger2026_relations','ledger2026_controls',
                                  'ledger2026_counterparts','ledger2026_counterparts_controls',
                                  'ledger2026_ensemble','ledger2026_ensemble_controls'])
def test_raw_h1_replay_with_complete_context_matches_frozen_validation(folder):
    output=ROOT/'outputs'/folder
    if not (output/'development.json').exists():
        pytest.skip('New development artifacts not available')
    plan=json.loads((output/'development.json').read_text(encoding='utf-8'))
    bundle=joblib.load(output/'models.joblib')
    validation=pd.read_parquet(output/'validation_scores.parquet')
    raw=load_dataset(ROOT/'outputs/ledger2026/journal_entries_4203.csv')
    # Only previously allowed H1 development entries become replay/history.
    history=raw.loc[raw.posting_id.isin(validation.entry_id)].copy()
    bundle['context_reference']=with_history(bundle['context_reference'],history)
    if 'relation_reference' in bundle:
        bundle['relation_reference']=relation_history(bundle['relation_reference'],history)
    chosen=validation.sort_values(plan['selected_model']).iloc[[0,len(validation)//2,-1]].entry_id
    sample=history.loc[history.posting_id.isin(chosen)].copy()
    result=score_batch(sample,bundle,as_of=plan['audit_cutoffs']['validation'])
    expected=validation.set_index('entry_id').loc[result.index,plan['selected_model']]
    np.testing.assert_allclose(result.score,expected,rtol=0,atol=1e-7)
    altered=sample.assign(label=1,marking=8,weekend=True,nwh=True,high_cash=True)
    altered=altered.sample(frac=1,random_state=4)
    changed=score_batch(altered,bundle,as_of=plan['audit_cutoffs']['validation'])
    np.testing.assert_allclose(result.score,changed.loc[result.index,'score'],rtol=0,atol=1e-12)
    assert not {'label','marking','weekend','nwh','high_cash','text','posting_id','ref_id'}&set(transform(sample,bundle,as_of=plan['audit_cutoffs']['validation']).columns)
