"""Train-only account support and dimensionless price/stock consistency.

Account numbers are nominal chart categories. Document/position, vendor and
material IDs never become model inputs. Material is used only as a peer key.
Economic discrepancies are statistical inputs, not deterministic fraud rules.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ACCOUNTS = ["G/L account", "general ledger account", "inventory account",
            "alternative account number", "cost element"]
ROLES = ["transaction", "account type", "debit/credit indicator", "posting key"]
ECONOMIC = ["acct_unit_price_ratio", "acct_price_log_ratio", "acct_price_abs_log_ratio",
            "acct_local_unit_price_log", "acct_stock_unit_price_log", "acct_price_comparable",
            "acct_amount_negative", "acct_quantity_negative", "acct_stock_nonpositive"]
PEER_VALUES = ["acct_price_log_ratio", "acct_local_unit_price_log", "acct_stock_unit_price_log"]
ROLE_TYPES = ("S", "M", "D", "K")


def category(frame, name):
    values = frame[name] if name in frame else pd.Series(pd.NA, index=frame.index)
    text = values.astype("string").str.strip().replace("", pd.NA)
    return text.mask(text.str.casefold().isin(["__missing__", "nan", "none", "<na>"]))


def number(frame, name):
    values = frame[name] if name in frame else pd.Series(np.nan, index=frame.index)
    return pd.to_numeric(values, errors="coerce").astype(float).replace([np.inf, -np.inf], np.nan)


def key(frame, names):
    """Tuples avoid delimiter collisions; a missing component invalidates a key."""
    columns = [category(frame, name).to_numpy(dtype=object, na_value=None) for name in names]
    return [tuple(values) if all(value is not None for value in values) else None
            for values in zip(*columns)]


def economic(frame):
    local = number(frame, "amount in local currency")
    quantity = number(frame, "quantity")
    stock = number(frame, "total stock")
    value = number(frame, "total value")
    known_unit = category(frame, "base unit of measure").notna()
    local_price = local.abs().div(quantity.abs().where(quantity.abs().gt(1e-12)))
    stock_price = value.div(stock.where(stock.gt(1e-12))).where(value.gt(1e-12))
    comparable = known_unit & local_price.gt(1e-12) & stock_price.gt(1e-12)
    ratio = local_price.div(stock_price).where(comparable).replace([np.inf, -np.inf], np.nan).clip(1e-12, 1e12)
    log_ratio = np.log(ratio)
    return pd.DataFrame({
        "acct_unit_price_ratio": ratio,
        "acct_price_log_ratio": log_ratio,
        "acct_price_abs_log_ratio": log_ratio.abs(),
        "acct_local_unit_price_log": np.log1p(local_price.where(known_unit).clip(upper=1e12)),
        "acct_stock_unit_price_log": np.log1p(stock_price.where(known_unit).clip(upper=1e12)),
        "acct_price_comparable": comparable.astype(float),
        "acct_amount_negative": local.lt(0).astype(float).where(local.notna()),
        "acct_quantity_negative": quantity.lt(0).astype(float).where(quantity.notna()),
        "acct_stock_nonpositive": stock.le(0).astype(float).where(stock.notna()),
    }, index=frame.index)


class AccountFeatures:
    MIN_SUPPORT = 8

    @staticmethod
    def schema():
        categorical = [f"acct_code_{i}" for i in range(len(ACCOUNTS))]
        support = [f"acct_{scope}_{i}_{stat}" for i in range(len(ACCOUNTS))
                   for scope in ("account", "role") for stat in ("support_log", "rarity", "unseen")]
        peers = [f"acct_peer_{level}_{i}_{stat}" for level in ("role", "material")
                 for i in range(len(PEER_VALUES)) for stat in ("log_gap", "robust_deviation", "support_log", "fallback")]
        numeric = [*ECONOMIC, *support, *peers]
        doc_categorical = ["set_" + name for name in categorical]
        doc_numeric = [name + "_" + stat for name in numeric for stat in ("min", "max", "median")]
        doc_numeric += ["unique_" + name for name in categorical]
        doc_numeric += [f"acct_document_role_{role}_rows" for role in ROLE_TYPES]
        doc_numeric += [f"acct_document_role_{role}_price_{stat}" for role in ROLE_TYPES
                        for stat in ("min", "max", "median")]
        return {"row": {"categorical": categorical, "numeric": numeric},
                "document": {"categorical": doc_categorical, "numeric": doc_numeric},
                "nominal_account_sources": ACCOUNTS, "grouping_only": ["material", "document_id"],
                "excluded": ["Label", "is_fraud", "record_id", "source_row", "Belegnummer", "Position", "vendor"]}

    def fit(self, normal_train):
        if normal_train.document_id.isna().any() or not len(normal_train):
            raise ValueError("Normal training documents are required")
        if "is_fraud" in normal_train and normal_train.is_fraud.any():
            raise ValueError("Account reference fit requires entirely negative documents")
        self.normal_documents = int(normal_train.document_id.nunique())
        self.support = {}
        for i, name in enumerate(ACCOUNTS):
            for scope, names in (("account", [name]), ("role", [name, *ROLES])):
                keys = key(normal_train, names)
                pairs = pd.DataFrame({"_key": keys, "_doc": normal_train.document_id.to_numpy()})
                counts = pairs.dropna(subset=["_key"]).drop_duplicates().groupby("_key", sort=False).size()
                self.support[(scope, i)] = counts.to_dict()
        base = economic(normal_train)
        self.peers = {}
        for level, names in (("role", ["transaction", "account type", "G/L account", "base unit of measure"]),
                             ("material", ["transaction", "account type", "G/L account", "base unit of measure", "material"])):
            keys = key(normal_train, names)
            for i, field in enumerate(PEER_VALUES):
                work = pd.DataFrame({"_key": keys, "_doc": normal_train.document_id.to_numpy(),
                                     "_value": base[field].to_numpy()}).dropna(subset=["_value"]).drop_duplicates()
                # Each normal document contributes once per peer group. Joined
                # row repetitions cannot increase support or weight a median.
                local = work.dropna(subset=["_key"]).groupby(["_key", "_doc"], sort=False)._value.median().reset_index()
                stats = {}
                for group_key, values in local.groupby("_key", sort=False)._value:
                    median = float(values.median())
                    stats[group_key] = (median, float((values - median).abs().median()), len(values))
                global_values = work.groupby("_doc", sort=False)._value.median()
                median = float(global_values.median()) if len(global_values) else 0.0
                mad = float((global_values - median).abs().median()) if len(global_values) else 0.0
                self.peers[(level, i)] = {"groups": stats, "global": (median, mad, len(global_values))}
        return self

    def row_inputs(self, frame):
        if not hasattr(self, "support"):
            raise RuntimeError("AccountFeatures must be fitted before transforming")
        if frame.document_id.isna().any():
            raise ValueError("A run-qualified document ID is required")
        output = {}
        base = economic(frame)
        for i, name in enumerate(ACCOUNTS):
            output[f"acct_code_{i}"] = category(frame, name).fillna("__MISSING__").to_numpy()
            for scope, names in (("account", [name]), ("role", [name, *ROLES])):
                keys = key(frame, names)
                counts = self.support[(scope, i)]
                count = np.array([counts.get(value, 0) if value is not None else np.nan for value in keys], dtype=float)
                prefix = f"acct_{scope}_{i}_"
                output[prefix + "support_log"] = np.log1p(count)
                # Relative support among normal documents with Laplace smoothing.
                output[prefix + "rarity"] = -np.log((count + 1) / (self.normal_documents + 1))
                output[prefix + "unseen"] = np.where(np.isnan(count), np.nan, (count == 0).astype(float))
        for name in ECONOMIC:
            output[name] = base[name].to_numpy()
        for level, names in (("role", ["transaction", "account type", "G/L account", "base unit of measure"]),
                             ("material", ["transaction", "account type", "G/L account", "base unit of measure", "material"])):
            keys = key(frame, names)
            for i, field in enumerate(PEER_VALUES):
                reference = self.peers[(level, i)]
                groups, global_stats = reference["groups"], reference["global"]
                selected = [groups.get(value, global_stats) for value in keys]
                fallback = np.array([value not in groups or groups[value][2] < self.MIN_SUPPORT for value in keys])
                selected = [global_stats if fall else stats for fall, stats in zip(fallback, selected)]
                medians = np.array([stats[0] for stats in selected])
                mad = np.array([stats[1] for stats in selected])
                # Report actual local support even when global statistics are used.
                support = np.array([groups.get(value, (0, 0, 0))[2] for value in keys], dtype=float)
                gap = base[field].to_numpy() - medians
                prefix = f"acct_peer_{level}_{i}_"
                output[prefix + "log_gap"] = gap
                output[prefix + "robust_deviation"] = np.clip(np.abs(gap) / np.maximum(1.4826 * mad, .1), 0, 1e6)
                output[prefix + "support_log"] = np.log1p(support)
                output[prefix + "fallback"] = fallback.astype(float)
        result = pd.DataFrame(output, index=frame.index)
        spec = self.schema()["row"]
        return result[spec["categorical"] + spec["numeric"]]

    def document_inputs(self, frame, row_features=None):
        rows = self.row_inputs(frame) if row_features is None else row_features
        if len(frame) != len(rows) or not frame.index.equals(rows.index):
            raise ValueError("Account document input row alignment differs")
        rows = rows.reset_index(drop=True).copy()
        documents = frame.document_id.to_numpy()
        rows["_document"] = documents
        spec = self.schema()["row"]
        grouped = rows.groupby("_document", sort=True)
        numeric = grouped[spec["numeric"]].agg(["min", "max", "median"])
        numeric.columns = [name + "_" + stat for name, stat in numeric.columns]
        categories = {}
        for name in spec["categorical"]:
            pairs = rows[["_document", name]].drop_duplicates().sort_values(["_document", name], kind="stable")
            categories["set_" + name] = pairs.groupby("_document", sort=True)[name].agg("|".join)
        counts = grouped[spec["categorical"]].nunique().rename(columns=lambda name: "unique_" + name)
        result = pd.concat([pd.DataFrame(categories), numeric, counts], axis=1)
        roles = category(frame, "account type").to_numpy(dtype=object, na_value=None)
        for role in ROLE_TYPES:
            work = rows.loc[roles == role, ["_document", "acct_price_log_ratio"]]
            local = work.groupby("_document", sort=True)
            result[f"acct_document_role_{role}_rows"] = local.size().reindex(result.index, fill_value=0)
            for stat in ("min", "max", "median"):
                result[f"acct_document_role_{role}_price_{stat}"] = local.acct_price_log_ratio.agg(stat).reindex(result.index)
        doc_schema = self.schema()["document"]
        result.index.name = "_document"
        return result[doc_schema["categorical"] + doc_schema["numeric"]]
