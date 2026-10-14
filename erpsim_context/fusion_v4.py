"""Prespecified score fusion; no learned weights or probability calibration."""
from __future__ import annotations

import numpy as np
import pandas as pd

PARENTS = {"v2": "outputs/erpsim_account_v2", "v3": "outputs/erpsim_source_v3_complete"}
MEMBERS = ["v2::doc_account_cb", "v2::row_account_cb_max",
           "v3::doc_source_cb", "v3::row_source_account_cb_max", "v2::doc_context_cb"]
FAMILIES = {
    "doc_pair": (MEMBERS[0], MEMBERS[2]),
    "row_pair": (MEMBERS[1], MEMBERS[3]),
    "cross": (MEMBERS[1], MEMBERS[2]),
    "other_cross": (MEMBERS[0], MEMBERS[3]),
    "four": tuple(MEMBERS[:4]),
    "context_source": (MEMBERS[4], MEMBERS[2]),
}
SPECS = {family + "_" + operation: {"operation": operation, "members": list(members)}
         for family, members in FAMILIES.items() for operation in ("mean", "max")}
CANDIDATES = list(SPECS)


def align(frame: pd.DataFrame, index: pd.Index, description="scores") -> pd.DataFrame:
    if (frame.index.has_duplicates or index.has_duplicates or frame.index.hasnans or index.hasnans
            or set(frame.index) != set(index)):
        raise ValueError(description + " must cover every unique document exactly once")
    return frame.reindex(index)


def component_frame(parent_scores: dict[str, pd.DataFrame], index: pd.Index, *, suffix="") -> pd.DataFrame:
    result = {}
    for member in MEMBERS:
        version, model = member.split("::", 1)
        if version not in parent_scores:
            raise ValueError("Missing parent scores: " + version)
        parent = align(parent_scores[version], index, version)
        column = model + suffix
        if column not in parent:
            raise ValueError("Missing component score: " + member)
        result[member] = parent[column].to_numpy(dtype=float)
    result = pd.DataFrame(result, index=index)
    validate_components(result)
    return result


def validate_components(frame):
    if (not isinstance(frame, pd.DataFrame) or frame.index.has_duplicates or frame.index.hasnans
            or frame.columns.has_duplicates or list(frame.columns) != MEMBERS):
        raise ValueError("Fusion component schema/identity changed")
    scores = frame.to_numpy(dtype=float)
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError("Fusion needs finite component scores in [0,1]")


class FusionRules:
    """Serialized fixed configuration, not a newly fitted classifier."""

    def __init__(self):
        self.specs = {name: {"operation": spec["operation"], "members": list(spec["members"])}
                      for name, spec in SPECS.items()}

    def transform(self, components):
        validate_components(components)
        if self.specs != SPECS:
            raise ValueError("Prespecified fusion rules changed")
        values = {}
        for name, spec in self.specs.items():
            scores = components[spec["members"]].to_numpy(dtype=float)
            values[name] = scores.mean(axis=1) if spec["operation"] == "mean" else scores.max(axis=1)
        return pd.DataFrame(values, index=components.index)


def select(selections):
    if set(selections) != set(CANDIDATES):
        raise ValueError("Every prespecified candidate must be evaluated")
    return max(CANDIDATES, key=lambda name: (
        selections[name]["both_90_targets_met"], selections[name]["f1"] or 0,
        selections[name]["average_precision"] or 0, selections[name]["precision"] or 0, name))
