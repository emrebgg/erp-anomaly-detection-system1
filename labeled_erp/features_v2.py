"""Versioned feature dispatch; frozen baseline features remain unchanged."""
from .features import feature_frame as baseline_frame, feature_schema as baseline_schema
from .account_features_v2 import feature_frame as account_frame, feature_schema as account_schema
from .change_features_v2 import feature_frame as change_frame, feature_schema as change_schema


def feature_frame(frame, table, version="context"):
    if version == "base":
        return baseline_frame(frame, table)
    if version != "context" or table not in {"accounting", "changes"}:
        raise ValueError("Unknown SAP context feature version/table")
    return account_frame(frame) if table == "accounting" else change_frame(frame)


def feature_schema(table, version="context"):
    if version == "base":
        return baseline_schema(table)
    if version != "context" or table not in {"accounting", "changes"}:
        raise ValueError("Unknown SAP context feature version/table")
    return account_schema() if table == "accounting" else change_schema()
