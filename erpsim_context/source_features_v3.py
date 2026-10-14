"""Whitelisted source/economic ERPsim features for a later frozen experiment.

The underlying ERP benchmark feature implementation remains the source of truth.
This adapter freezes its row/document columns under a separate ``src_`` namespace
and keeps categorical source fields nominal, including vendor and material.
"""
from __future__ import annotations

import re

import pandas as pd

from erp_benchmark.advanced import EconomicFeatures, document_features
from erp_benchmark.pipeline import METADATA


EXCLUDED = set(METADATA) | {"is_fraud", "record_id", "document_id", "source_row"}
PREFIX = "src_"
SOURCE_CATEGORICAL = [
    "inventory account", "valuation class", "line item display possible",
    "P&L statement account type", "business unit", "group indicator", "IND EKBE",
    "IND items not copyable", "cost centre", "credit control area",
    "regular account assignment", "partner profit center", "profit center",
    "invoice reference", "debit/credit indicator", "blocking reason quantity",
    "tax code", "valuation area", "jurisdiction", "sales-related",
    "open item management", "plant", "terms of payment", "payment block",
    "alternative account number", "base unit of measure", "purchase order price unit",
    "stock posting", "order unit", "posting key", "posting line id", "unit of entry",
    "G/L account", "account type", "cost element", "vendor", "material",
    "price control", "general ledger account", "transaction", "G/L transaction type",
    "value string",
]
SOURCE_NUMERIC = [
    "amount in local currency", "amount", "amount_5", "total stock", "total value",
    "credit control amount", "quantity in order unit", "quantity in entry unit",
    "quantity", "cash discount base",
]


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


class SourceFeatures:
    """Fit normal-only economic references and expose stable row/document inputs.

    The default whitelist is the pinned publisher schema; callers may supply
    an explicit schema. The class never reads files or discovers columns.
    """

    def __init__(self, categorical=None, numeric=None):
        categorical = SOURCE_CATEGORICAL if categorical is None else categorical
        numeric = SOURCE_NUMERIC if numeric is None else numeric
        if isinstance(categorical, (str, bytes)) or isinstance(numeric, (str, bytes)):
            raise TypeError("categorical and numeric must be sequences of column names")
        self.categorical = list(categorical)
        self.numeric = list(numeric)
        if not self.categorical or not self.numeric:
            raise ValueError("Both categorical and numeric source schemas are required")
        if len(set(self.categorical)) != len(self.categorical) or len(set(self.numeric)) != len(self.numeric):
            raise ValueError("Source feature schemas must not contain duplicate columns")
        if set(self.categorical) & set(self.numeric):
            raise ValueError("A source column cannot be both categorical and numeric")
        if (set(self.categorical) | set(self.numeric)) & EXCLUDED:
            raise ValueError("Labels and identity/metadata columns cannot be model inputs")
        self.row_categorical = [_safe(name) for name in self.categorical]

    @staticmethod
    def _prefix(frame):
        result = frame.copy()
        result.columns = [PREFIX + str(name) for name in result.columns]
        return result

    @staticmethod
    def _unprefix(frame, expected):
        if not isinstance(frame, pd.DataFrame) or frame.columns.has_duplicates:
            raise ValueError("Cached row features must be a DataFrame with unique columns")
        if list(frame.columns) != expected:
            raise ValueError("Cached row feature schema or order changed")
        result = frame.copy()
        result.columns = [name[len(PREFIX):] for name in result.columns]
        return result

    def fit(self, normal_train):
        if not isinstance(normal_train, pd.DataFrame) or normal_train.empty:
            raise ValueError("Normal training documents are required")
        if "document_id" not in normal_train or normal_train.document_id.isna().any():
            raise ValueError("Run-qualified document IDs are required")
        if "is_fraud" in normal_train and normal_train.is_fraud.astype(bool).any():
            raise ValueError("Source feature references require entirely negative documents")
        missing = (set(self.categorical) | set(self.numeric)) - set(normal_train.columns)
        if missing:
            raise ValueError(f"Source frame is missing schema columns: {sorted(missing)}")

        self.engineer = EconomicFeatures(self.categorical, self.numeric).fit(normal_train)
        # Only column names are needed here; references above use all normal
        # training rows. Avoid repeating full aggregation just to infer names.
        sample = normal_train.iloc[:1]
        rows = self.engineer.transform(sample)
        docs, doc_categorical = document_features(sample, rows, self.categorical)
        self._row_columns = list(rows.columns)
        self._document_columns = list(docs.columns)
        self._row_categorical = [_safe(name) for name in self.categorical]
        self._document_categorical = list(doc_categorical)
        self._row_numeric = [name for name in self._row_columns if name not in self._row_categorical]
        self._document_numeric = [name for name in self._document_columns if name not in self._document_categorical]
        self._row_schema = {"categorical": [PREFIX + name for name in self._row_categorical],
                            "numeric": [PREFIX + name for name in self._row_numeric]}
        self._document_schema = {"categorical": [PREFIX + name for name in self._document_categorical],
                                 "numeric": [PREFIX + name for name in self._document_numeric]}
        return self

    def row_inputs(self, frame):
        if not hasattr(self, "engineer"):
            raise RuntimeError("SourceFeatures must be fitted before transforming")
        if "document_id" not in frame or frame.document_id.isna().any():
            raise ValueError("Run-qualified document IDs are required")
        rows = self.engineer.transform(frame)
        if list(rows.columns) != self._row_columns:
            raise ValueError("Source row feature schema changed after fit")
        result = self._prefix(rows)
        return result[self._row_schema["categorical"] + self._row_schema["numeric"]]

    def document_inputs(self, frame, rows=None):
        if not hasattr(self, "engineer"):
            raise RuntimeError("SourceFeatures must be fitted before transforming")
        if rows is None:
            raw_rows = self.engineer.transform(frame)
        else:
            if not rows.index.equals(frame.index):
                raise ValueError("Cached row features are not aligned to source rows")
            raw_rows = self._unprefix(rows, self._row_schema["categorical"] + self._row_schema["numeric"])
        docs, _ = document_features(frame, raw_rows, self.categorical)
        if list(docs.columns) != self._document_columns:
            raise ValueError("Source document feature schema changed after fit")
        result = self._prefix(docs)
        return result[self._document_schema["categorical"] + self._document_schema["numeric"]]

    def schema(self):
        if not hasattr(self, "engineer"):
            raise RuntimeError("SourceFeatures must be fitted before requesting its schema")
        return {"row": {key: list(value) for key, value in self._row_schema.items()},
                "document": {key: list(value) for key, value in self._document_schema.items()},
                "nominal_source_fields": list(self.categorical),
                "excluded": sorted(EXCLUDED)}
