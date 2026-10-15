import pandas as pd
import pytest

from anomaly_recognition.integrity import bind_files
from erpsim_context.resume_grouped_v6 import equivalent_development_frames


def test_storage_string_dtype_can_differ_but_values_and_bound_bytes_must_match(tmp_path):
    source = pd.DataFrame({"group": pd.Series(["a", "b"], dtype=object)}, index=[0, 1])
    path = tmp_path / "groups.parquet"
    source.to_parquet(path)
    state = {"development_artifacts": {"files": bind_files(tmp_path, [path.name])}}
    equivalent_development_frames(tmp_path, {path.name: source}, state)
    changed = source.copy()
    changed.loc[1, "group"] = "changed"
    with pytest.raises(AssertionError):
        equivalent_development_frames(tmp_path, {path.name: changed}, state)
    path.write_bytes(b"modified")
    with pytest.raises(ValueError, match="checkpoint differs"):
        equivalent_development_frames(tmp_path, {path.name: source}, state)


def test_unregistered_base_frames_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="checkpoint differs"):
        equivalent_development_frames(tmp_path, {}, {})
