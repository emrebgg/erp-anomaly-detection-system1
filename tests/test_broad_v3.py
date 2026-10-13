import pandas as pd
import pytest

from procurement.broad_pipeline_v3 import fresh_test_references


def test_fresh_stress_excludes_all_sibling_cases_of_prior_document(monkeypatch):
    frame = pd.DataFrame({"case_id": ["seen", "sibling", "fresh"], "purchase_document": ["d1", "d1", "d2"]})
    monkeypatch.setattr("procurement.broad_pipeline_v3.reference_candidates", lambda frame: frame)
    result, excluded = fresh_test_references(frame, frame, [{"source_case_id": "seen", "family": "old result"}])
    assert result.case_id.tolist() == ["fresh"]
    assert excluded == {"d1"}
    with pytest.raises(ValueError, match="do not belong"):
        fresh_test_references(frame, frame, [{"source_case_id": "other_source"}])
