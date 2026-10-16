"""Strictly past-only streaming features for invoice transactions.

Transaction, buyer, supplier and bank identifiers are used only as grouping
keys. Labels and generator metadata are intentionally never read.
"""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


RAW_FIELDS = (
    "timestamp", "buyer_id", "supplier_id", "amount", "payment_terms_days",
    "supplier_bank_account", "supplier_category", "buyer_country",
)
NUMERIC_COLUMNS = [
    "log_amount", "payment_terms_days", "amount_missing", "amount_negative",
    "payment_terms_missing", "bank_missing", "category_missing", "country_missing",
    "buyer_missing", "supplier_missing", "buyer_history_count", "buyer_age_days",
    "buyer_recency_days", "buyer_history_known", "supplier_history_count",
    "supplier_age_days_past", "supplier_recency_days", "supplier_history_known",
    "edge_history_count", "edge_age_days", "edge_recency_days", "edge_history_known",
    "edge_amount_history_count", "edge_amount_median", "edge_amount_std",
    "edge_amount_p95", "edge_amount_ratio_to_median", "edge_amount_zscore",
    "edge_amount_context_known", "edge_terms_history_count", "edge_terms_mean",
    "edge_terms_std", "edge_terms_delta", "edge_terms_context_known",
    "supplier_bank_changed", "edge_bank_changed", "bank_prior_supplier_count",
    "bank_prior_buyer_count", "bank_history_known", "edge_nearamount_7d_count",
    "edge_nearamount_7d_min_relative_gap", "edge_nearamount_7d_context_known",
    "edge_bank_prior_known", "supplier_bank_prior_known",
    "supplier_history_30d_count", "supplier_buyers_30d_count",
    "supplier_buyer_concentration_30d", "supplier_history_30d_known",
    "buyer_new_supplier_count_7d", "buyer_new_supplier_history_known",
]
CATEGORICAL_COLUMNS = ["supplier_category", "buyer_country"]
FEATURE_COLUMNS = [*NUMERIC_COLUMNS, *CATEGORICAL_COLUMNS]
NUMERIC_FEATURES = tuple(NUMERIC_COLUMNS)
CATEGORICAL_FEATURES = tuple(CATEGORICAL_COLUMNS)
FEATURE_LABELS = {name: name.replace("_", " ").capitalize() for name in FEATURE_COLUMNS}

_DAY = 86_400.0
_ROLLING_7D = 7 * _DAY
_ROLLING_30D = 30 * _DAY
_MISSING = object()


@dataclass
class _Node:
    key: float
    priority: int
    count: int = 1
    size: int = 1
    left: "_Node | None" = None
    right: "_Node | None" = None


def _size(node: _Node | None) -> int:
    return node.size if node is not None else 0


def _refresh(node: _Node) -> _Node:
    node.size = node.count + _size(node.left) + _size(node.right)
    return node


def _rotate_right(node: _Node) -> _Node:
    top = node.left
    assert top is not None
    node.left = top.right
    top.right = _refresh(node)
    return _refresh(top)


def _rotate_left(node: _Node) -> _Node:
    top = node.right
    assert top is not None
    node.right = top.left
    top.left = _refresh(node)
    return _refresh(top)


def _priority(key: float) -> int:
    """Stable pseudo-random treap priority from the float's IEEE bytes."""
    x = int(np.asarray(key, dtype=np.float64).view(np.uint64))
    x = (x + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return x ^ (x >> 31)


def _insert(node: _Node | None, key: float) -> _Node:
    if node is None:
        return _Node(key, _priority(key))
    if key == node.key:
        node.count += 1
    elif key < node.key:
        node.left = _insert(node.left, key)
        if node.left.priority < node.priority:
            node = _rotate_right(node)
    else:
        node.right = _insert(node.right, key)
        if node.right.priority < node.priority:
            node = _rotate_left(node)
    return _refresh(node)


def _merge(left: _Node | None, right: _Node | None) -> _Node | None:
    if left is None:
        return right
    if right is None:
        return left
    if left.priority < right.priority:
        left.right = _merge(left.right, right)
        return _refresh(left)
    right.left = _merge(left, right.left)
    return _refresh(right)


def _remove(node: _Node | None, key: float) -> _Node | None:
    if node is None:
        raise RuntimeError("rolling amount index lost an active value")
    if key < node.key:
        node.left = _remove(node.left, key)
    elif key > node.key:
        node.right = _remove(node.right, key)
    elif node.count > 1:
        node.count -= 1
    else:
        return _merge(node.left, node.right)
    return _refresh(node)


def _rank_lt(node: _Node | None, key: float) -> int:
    if node is None:
        return 0
    if key <= node.key:
        return _rank_lt(node.left, key)
    return _size(node.left) + node.count + _rank_lt(node.right, key)


def _rank_le(node: _Node | None, key: float) -> int:
    if node is None:
        return 0
    if key < node.key:
        return _rank_le(node.left, key)
    return _size(node.left) + node.count + _rank_le(node.right, key)


def _neighbors(node: _Node | None, key: float) -> tuple[float | None, float | None]:
    below = above = None
    while node is not None:
        if node.key < key:
            below, node = node.key, node.right
        elif node.key == key:
            return key, key
        else:
            above, node = node.key, node.left
    return below, above


def _near_bounds(amount: float) -> tuple[float, float]:
    if amount >= 1.0:
        return amount * .98, amount / .98
    lower = max(0.0, amount - .02)
    upper = amount + .02 if amount + .02 <= 1.0 else amount / .98
    return lower, upper


def _timestamps(values: pd.Series) -> np.ndarray:
    """Return finite epoch seconds without confusing numeric seconds for ns."""
    if pd.api.types.is_numeric_dtype(values.dtype):
        result = pd.to_numeric(values, errors="coerce").to_numpy(dtype=np.float64)
    else:
        parsed = pd.to_datetime(values, utc=True, errors="coerce")
        result = parsed.astype("int64", copy=False).to_numpy(dtype=np.float64) / 1e9
        result[parsed.isna().to_numpy()] = np.nan
    if not np.isfinite(result).all():
        raise ValueError("timestamp must contain only finite, parseable values")
    return result


def _numeric(values: pd.Series, name: str) -> tuple[np.ndarray, np.ndarray]:
    converted = pd.to_numeric(values, errors="coerce").to_numpy(dtype=np.float64, copy=True)
    missing = ~np.isfinite(converted)
    converted[missing] = 0.0
    return converted, missing


def _key(value: Any) -> Any:
    if pd.isna(value) or value == "":
        return _MISSING
    return str(value)


def _empty_numeric() -> dict[str, float]:
    return {name: 0.0 for name in NUMERIC_FEATURES}


def build_features(raw: pd.DataFrame) -> pd.DataFrame:
    """Build one row per transaction using only strictly earlier timestamps.

    The input may be unsorted. Transactions at an identical timestamp are
    scored against the same pre-timestamp state, then incorporated together.
    Returned rows retain input order and are indexed by the opaque transaction
    ID. Extra columns (including labels and generator fields) are ignored.
    """
    required = {"transaction_id", *RAW_FIELDS}
    absent = required.difference(raw.columns)
    if absent:
        raise ValueError("missing required columns: " + ", ".join(sorted(absent)))
    if raw["transaction_id"].isna().any() or raw["transaction_id"].astype(str).duplicated().any():
        raise ValueError("transaction_id must be non-missing and unique")

    # Select only the explicitly allowed fields. Identifier columns stay opaque
    # strings and are never parsed, ordered, or emitted as numeric predictors.
    frame = raw.loc[:, ["transaction_id", *RAW_FIELDS]].copy(deep=True)
    ts = _timestamps(frame["timestamp"])
    amount, amount_missing = _numeric(frame["amount"], "amount")
    terms, terms_missing = _numeric(frame["payment_terms_days"], "payment_terms_days")
    buyer = [_key(v) for v in frame["buyer_id"].to_numpy()]
    supplier = [_key(v) for v in frame["supplier_id"].to_numpy()]
    bank = [_key(v) for v in frame["supplier_bank_account"].to_numpy()]
    category = ["__MISSING__" if _key(v) is _MISSING else str(v)
                for v in frame["supplier_category"].to_numpy()]
    country = ["__MISSING__" if _key(v) is _MISSING else str(v)
               for v in frame["buyer_country"].to_numpy()]
    n = len(frame)
    result = [_empty_numeric() for _ in range(n)]

    # Histories keep only state needed to score the next timestamp. The 20-row
    # edge windows and supplier/buyer rolling windows avoid quadratic scans.
    buyer_state: dict[Any, dict[str, Any]] = {}
    supplier_state: dict[Any, dict[str, Any]] = {}
    edge_state: dict[tuple[Any, Any], dict[str, Any]] = {}
    bank_suppliers: dict[Any, set[Any]] = defaultdict(set)
    bank_buyers: dict[Any, set[Any]] = defaultdict(set)

    def recent_state(state_map, key, now, rolling_key=None, window=None):
        state = state_map.get(key)
        if state is None:
            return None
        if rolling_key:
            q = state[rolling_key]
            while q and now - q[0][0] > window:
                old = q.popleft()
                if rolling_key == "rolling":
                    state["buyer_counts"][old[1]] -= 1
                    if state["buyer_counts"][old[1]] == 0:
                        del state["buyer_counts"][old[1]]
        return state

    order = np.argsort(ts, kind="stable")
    first_seen_buyer: dict[Any, float] = {}
    first_seen_supplier: dict[Any, float] = {}
    first_seen_edge: dict[tuple[Any, Any], float] = {}

    pos = 0
    while pos < n:
        end = pos + 1
        now = ts[order[pos]]
        while end < n and ts[order[end]] == now:
            end += 1
        batch_positions = order[pos:end]
        batch_edges: set[tuple[Any, Any]] = set()
        batch_buyer_new_edges: set[tuple[Any, Any]] = set()

        # Prune rolling histories once per key before scoring this timestamp.
        batch_buyers = {buyer[i] for i in batch_positions if buyer[i] is not _MISSING}
        batch_suppliers = {supplier[i] for i in batch_positions if supplier[i] is not _MISSING}
        batch_edge_keys = {(buyer[i], supplier[i]) for i in batch_positions
                           if buyer[i] is not _MISSING and supplier[i] is not _MISSING}
        supplier_batch_banks: dict[Any, set[Any]] = defaultdict(set)
        edge_batch_banks: dict[tuple[Any, Any], set[Any]] = defaultdict(set)
        for i in batch_positions:
            if supplier[i] is not _MISSING and bank[i] is not _MISSING:
                supplier_batch_banks[supplier[i]].add(bank[i])
                if buyer[i] is not _MISSING:
                    edge_batch_banks[(buyer[i], supplier[i])].add(bank[i])
        bstates = {key: recent_state(buyer_state, key, now, "new_edges", _ROLLING_7D)
                   for key in batch_buyers}
        sstates = {key: recent_state(supplier_state, key, now, "rolling", _ROLLING_30D)
                   for key in batch_suppliers}
        estates = {key: edge_state.get(key) for key in batch_edge_keys}
        for key, state in estates.items():
            if state is not None:
                q = state["near7d"]
                while q and now - q[0][0] > _ROLLING_7D:
                    _, old_amount = q.popleft()
                    if old_amount is not None and old_amount > 0:
                        state["near_root"] = _remove(state["near_root"], old_amount)

        for i in batch_positions:
            row = result[i]
            b, s, bk, e = buyer[i], supplier[i], bank[i], (buyer[i], supplier[i])
            a, t = amount[i], terms[i]
            row["log_amount"] = float(np.sign(a) * np.log1p(abs(a))) if not amount_missing[i] else 0.0
            row["payment_terms_days"] = float(t) if not terms_missing[i] else 0.0
            row["amount_missing"] = float(amount_missing[i])
            row["amount_negative"] = float(not amount_missing[i] and a < 0)
            row["payment_terms_missing"] = float(terms_missing[i])
            row["bank_missing"] = float(bk is _MISSING)
            row["category_missing"] = float(category[i] == "__MISSING__")
            row["country_missing"] = float(country[i] == "__MISSING__")
            row["buyer_missing"] = float(b is _MISSING)
            row["supplier_missing"] = float(s is _MISSING)

            bs = bstates.get(b)
            if b is not _MISSING and bs is not None:
                row["buyer_history_count"] = float(bs["count"])
                row["buyer_age_days"] = max(0.0, (now - first_seen_buyer[b]) / _DAY)
                row["buyer_recency_days"] = max(0.0, (now - bs["last"]) / _DAY)
                row["buyer_history_known"] = 1.0
                row["buyer_new_supplier_count_7d"] = float(len(bs["new_edges"]))
                row["buyer_new_supplier_history_known"] = 1.0

            ss = sstates.get(s)
            if s is not _MISSING and ss is not None:
                row["supplier_history_count"] = float(ss["count"])
                row["supplier_age_days_past"] = max(0.0, (now - first_seen_supplier[s]) / _DAY)
                row["supplier_recency_days"] = max(0.0, (now - ss["last"]) / _DAY)
                row["supplier_history_known"] = 1.0
                active = len(ss["rolling"])
                row["supplier_history_30d_count"] = float(active)
                row["supplier_buyers_30d_count"] = float(len(ss["buyer_counts"]))
                row["supplier_buyer_concentration_30d"] = (
                    float(max(ss["buyer_counts"].values()) / active) if active else 0.0)
                row["supplier_history_30d_known"] = 1.0

            es = estates.get(e)
            if e[0] is not _MISSING and e[1] is not _MISSING and es is not None:
                row["edge_history_count"] = float(es["count"])
                row["edge_age_days"] = max(0.0, (now - first_seen_edge[e]) / _DAY)
                row["edge_recency_days"] = max(0.0, (now - es["last"]) / _DAY)
                row["edge_history_known"] = 1.0
                amounts = [x for x in es["amounts"] if x is not None]
                row["edge_amount_history_count"] = float(len(amounts))
                if amounts:
                    med = float(np.median(amounts))
                    std = float(np.std(amounts))
                    p95 = float(np.percentile(amounts, 95))
                    row["edge_amount_median"] = med
                    row["edge_amount_std"] = std
                    row["edge_amount_p95"] = p95
                    if not amount_missing[i] and med > 0:
                        row["edge_amount_ratio_to_median"] = float(a / med)
                        row["edge_amount_zscore"] = float((a - med) / max(std, abs(med) * .05, 1.0))
                        row["edge_amount_context_known"] = 1.0
                terms_history = [x for x in es["terms"] if x is not None]
                row["edge_terms_history_count"] = float(len(terms_history))
                if terms_history:
                    mean = float(np.mean(terms_history))
                    std = float(np.std(terms_history))
                    row["edge_terms_mean"] = mean
                    row["edge_terms_std"] = std
                    if not terms_missing[i]:
                        row["edge_terms_delta"] = float(t - mean)
                        row["edge_terms_context_known"] = 1.0

                if bk is not _MISSING and es["last_bank"] is not _MISSING:
                    row["edge_bank_changed"] = float(bk != es["last_bank"])
                    row["edge_bank_prior_known"] = 1.0
                if not amount_missing[i] and a > 0 and _size(es["near_root"]):
                    lower, upper = _near_bounds(float(a))
                    row["edge_nearamount_7d_count"] = float(
                        _rank_le(es["near_root"], upper) - _rank_lt(es["near_root"], lower))
                    below, above = _neighbors(es["near_root"], float(a))
                    gaps = [abs(a - x) / max(a, x, 1.0)
                            for x in (below, above) if x is not None]
                    row["edge_nearamount_7d_min_relative_gap"] = float(min(gaps))
                    row["edge_nearamount_7d_context_known"] = 1.0

            if s is not _MISSING and bk is not _MISSING:
                row["bank_prior_supplier_count"] = float(len(bank_suppliers.get(bk, ())))
                row["bank_prior_buyer_count"] = float(len(bank_buyers.get(bk, ())))
                row["bank_history_known"] = float(bool(bank_suppliers.get(bk) or bank_buyers.get(bk)))
                if ss is not None and ss["last_bank"] is not _MISSING:
                    row["supplier_bank_changed"] = float(bk != ss["last_bank"])
                    row["supplier_bank_prior_known"] = 1.0

            if e[0] is not _MISSING and e[1] is not _MISSING:
                batch_edges.add(e)
                if es is None:
                    batch_buyer_new_edges.add(e)

        # Update all state only after scoring the complete timestamp batch.
        for i in batch_positions:
            b, s, bk, e = buyer[i], supplier[i], bank[i], (buyer[i], supplier[i])
            if b is not _MISSING:
                state = buyer_state.setdefault(b, {"count": 0, "last": now, "new_edges": deque()})
                state["count"] += 1
                state["last"] = now
                first_seen_buyer.setdefault(b, now)
            if s is not _MISSING:
                state = supplier_state.setdefault(s, {
                    "count": 0, "last": now, "last_bank": _MISSING, "rolling": deque(),
                    "buyer_counts": Counter(),
                })
                state["count"] += 1
                state["last"] = now
                first_seen_supplier.setdefault(s, now)
                state["rolling"].append((now, b))
                if b is not _MISSING:
                    state["buyer_counts"][b] += 1
                if bk is not _MISSING:
                    bank_suppliers[bk].add(s)
                    if b is not _MISSING:
                        bank_buyers[bk].add(b)
            if e[0] is not _MISSING and e[1] is not _MISSING:
                state = edge_state.setdefault(e, {
                    "count": 0, "last": now, "amounts": deque(maxlen=20),
                    "terms": deque(maxlen=20), "last_bank": _MISSING,
                    "near7d": deque(), "near_root": None,
                })
                state["count"] += 1
                state["last"] = now
                first_seen_edge.setdefault(e, now)
                state["amounts"].append(None if amount_missing[i] else float(amount[i]))
                state["terms"].append(None if terms_missing[i] else float(terms[i]))
                current_amount = None if amount_missing[i] else float(amount[i])
                state["near7d"].append((now, current_amount))
                if current_amount is not None and current_amount > 0:
                    state["near_root"] = _insert(state["near_root"], current_amount)
        for e in batch_buyer_new_edges:
            # Record one new edge per buyer at this timestamp in the burst queue.
            buyer_state[e[0]]["new_edges"].append((now, e[1]))
        for supplier_id in batch_suppliers:
            banks = supplier_batch_banks.get(supplier_id, set())
            supplier_state[supplier_id]["last_bank"] = next(iter(banks)) if len(banks) == 1 else _MISSING
        for edge in batch_edge_keys:
            banks = edge_batch_banks.get(edge, set())
            edge_state[edge]["last_bank"] = next(iter(banks)) if len(banks) == 1 else _MISSING

        pos = end

    output = pd.DataFrame(result, index=pd.Index(raw["transaction_id"].astype(str), name="transaction_id"))
    for name in CATEGORICAL_FEATURES:
        output[name] = category if name == "supplier_category" else country
    output = output.loc[:, list(FEATURE_COLUMNS)]
    numeric = output.loc[:, list(NUMERIC_FEATURES)].to_numpy(dtype=np.float64, copy=False)
    if not np.isfinite(numeric).all():
        raise RuntimeError("feature builder produced non-finite numeric values")
    return output
