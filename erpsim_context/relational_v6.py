"""Label-free, posting-level SAP ERPsim document relations.

Publisher joins can repeat a BSEG position. This module first collapses only
consistent document/Position groups, then summarizes signed amount relations.
It does not fit references, read labels, or expose document/material/vendor IDs.
Negative amounts are surfaced in coverage features and withhold directional
totals because the source's reversal convention is not verified. The schema
has no currency identifier, so within-document currency consistency is unknown.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


REQUIRED = [
    "document_id", "Position", "amount in local currency", "amount", "quantity in entry unit",
    "debit/credit indicator", "account type", "transaction", "material",
    "unit of entry",
]
NUMERIC = ["amount in local currency", "amount", "quantity in entry unit"]
CATEGORICAL = ["debit/credit indicator", "account type", "transaction", "material", "unit of entry"]
ACCOUNT_TYPES = ("S", "M", "D", "K")  # SAP G/L, material, customer, vendor account classes.
TRANSACTIONS = ("BSX", "GBB", "WRX")  # Inventory, offsetting entry, GR/IR clearing.


def schema() -> list[str]:
    """Stable numeric feature names, independent of the values in a frame."""
    names = [
        "rel_source_rows", "rel_position_count", "rel_duplicate_rows",
        "rel_missing_position_rows", "rel_conflicted_positions",
        "rel_position_coverage", "rel_local_posting_coverage", "rel_amount_posting_coverage",
        "rel_local_negative_posting_share", "rel_amount_negative_posting_share",
        "rel_local_gross_share_known", "rel_local_net_share",
        "rel_local_balance_residual", "rel_amount_net_share",
        "rel_amount_balance_residual", "rel_debit_local_share", "rel_credit_local_share",
        "rel_local_debit_credit_ratio", "rel_local_net_to_debit_ratio",
        "rel_local_net_to_credit_ratio", "rel_multi_line_material_groups",
        "rel_material_price_log_mad_mean", "rel_material_price_log_range_max",
        "rel_material_price_line_coverage",
        "rel_bsX_to_wrx_debit_ratio", "rel_vendor_credit_to_inventory_debit_ratio",
        "rel_vendor_net_to_inventory_net_ratio", "rel_inventory_bsX_net_share",
        "rel_vendor_net_share", "rel_unknown_direction_position_share",
    ]
    for account in ACCOUNT_TYPES:
        names.extend((f"rel_account_{account}_debit_share", f"rel_account_{account}_credit_share",
                      f"rel_account_{account}_net_share"))
    for transaction in TRANSACTIONS:
        names.extend((f"rel_transaction_{transaction}_debit_share",
                      f"rel_transaction_{transaction}_credit_share",
                      f"rel_transaction_{transaction}_net_share"))
    return names


FEATURES = schema()


def _category(series: pd.Series) -> pd.Series:
    value = series.astype("string").str.strip()
    return value.mask(value.eq("") | value.str.casefold().isin(["nan", "none", "<na>", "__missing__"]))


def _number(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype(float).replace([np.inf, -np.inf], np.nan)


def _ratio_series(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    denominator = denominator.where(denominator.abs() > 1e-12)
    return numerator.div(denominator).replace([np.inf, -np.inf], np.nan)


def _document_positions(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return one row per unambiguous keyed position and one document quality table."""
    w = pd.DataFrame(index=np.arange(len(frame)))
    for field in NUMERIC:
        w[field] = _number(frame[field]).to_numpy()
    for field in CATEGORICAL:
        w[field] = _category(frame[field]).to_numpy(dtype=object, na_value=None)
    w["document_id"] = frame.document_id.to_numpy()
    w["Position"] = _category(frame.Position).to_numpy(dtype=object, na_value=None)
    w["_valid_key"] = w.document_id.notna() & pd.notna(w.Position)
    w["_position"] = w.Position

    keyed = w.loc[w._valid_key].copy()
    keys = ["document_id", "_position"]
    quality = pd.DataFrame(index=pd.Index(sorted(pd.unique(frame.document_id.dropna())), name="document_id"))
    quality["rel_source_rows"] = w.groupby("document_id", sort=True).size().reindex(quality.index)
    quality["rel_missing_position_rows"] = (w.loc[~w._valid_key].groupby("document_id").size()
                                               .reindex(quality.index, fill_value=0))
    if keyed.empty:
        quality["rel_position_count"] = 0.0
        quality["rel_duplicate_rows"] = 0.0
        quality["rel_conflicted_positions"] = 0.0
        quality["rel_position_coverage"] = np.nan
        return keyed, quality

    # Any disagreement in a joined payload makes that posting ambiguous.
    nuniq = keyed.groupby(keys, sort=False)[NUMERIC + CATEGORICAL].nunique(dropna=False)
    conflict = nuniq.gt(1).any(axis=1)
    sizes = keyed.groupby(keys, sort=False).size()
    quality["rel_position_count"] = sizes.groupby(level=0).size().reindex(quality.index, fill_value=0)
    quality["rel_duplicate_rows"] = (sizes - 1).groupby(level=0).sum().reindex(quality.index, fill_value=0)
    quality["rel_conflicted_positions"] = conflict.groupby(level=0).sum().reindex(quality.index, fill_value=0)
    quality["rel_position_coverage"] = (
        (quality.rel_position_count - quality.rel_conflicted_positions)
        / quality.rel_position_count.where(quality.rel_position_count.gt(0))
    )

    clean_keys = conflict.index[~conflict]
    clean = keyed.set_index(keys).loc[clean_keys].reset_index()
    # All values are consistent within a group, so first is a deterministic
    # representative and does not weight totals by join multiplicity.
    clean = clean.drop_duplicates(keys, keep="first")
    return clean, quality


def document_inputs(frame: pd.DataFrame) -> pd.DataFrame:
    """Compute one numeric row per document from a frozen source schema.

    Duplicate rows for a document/Position are counted once only when every
    required financial and role field agrees. Conflicted or unkeyed positions
    are omitted from monetary aggregates and reflected in coverage features.
    Missing/unknown debit-credit codes are never assigned a direction. Role
    aggregates require every posting in that role to have a known direction
    and local amount. Negative values are reported but directional aggregates
    are withheld because reversal semantics cannot be verified from the source.
    """
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("frame must be a pandas DataFrame")
    if frame.columns.has_duplicates:
        raise ValueError("source columns must be unique")
    missing = set(REQUIRED) - set(frame.columns)
    if missing:
        raise ValueError(f"source frame is missing required columns: {sorted(missing)}")
    if frame.document_id.isna().any():
        raise ValueError("document_id values are required")

    lines, quality = _document_positions(frame)
    result = pd.DataFrame(np.nan, index=quality.index, columns=FEATURES, dtype=float)
    for name in ("rel_source_rows", "rel_position_count", "rel_duplicate_rows",
                 "rel_missing_position_rows", "rel_conflicted_positions", "rel_position_coverage"):
        result[name] = quality[name].astype(float)

    if not lines.empty:
        local = lines["amount in local currency"]
        amount = lines["amount"]
        dc = lines["debit/credit indicator"]
        sign = dc.map({"S": 1.0, "H": -1.0})
        known = dc.isin(["S", "H"])
        clean_count = lines.groupby("document_id", sort=True).size().reindex(result.index, fill_value=0)
        total_positions = (quality.rel_position_count + quality.rel_missing_position_rows).astype(float)
        local_count = (local.notna() & known).groupby(lines.document_id, sort=True).sum().reindex(result.index, fill_value=0)
        amount_count = (amount.notna() & known).groupby(lines.document_id, sort=True).sum().reindex(result.index, fill_value=0)
        result.loc[:, "rel_local_posting_coverage"] = _ratio_series(local_count.astype(float), total_positions).reindex(result.index)
        result.loc[:, "rel_amount_posting_coverage"] = _ratio_series(amount_count.astype(float), total_positions).reindex(result.index)
        complete_local = (quality.rel_missing_position_rows.eq(0) & quality.rel_conflicted_positions.eq(0)
                          & clean_count.eq(quality.rel_position_count) & local_count.eq(quality.rel_position_count))
        complete_amount = complete_local & amount_count.eq(quality.rel_position_count)
        gross = local.abs().groupby(lines.document_id, sort=True).sum(min_count=1)
        known_gross = local.abs().where(known).groupby(lines.document_id, sort=True).sum(min_count=1)
        net = (local * sign).groupby(lines.document_id, sort=True).sum(min_count=1)
        amount_gross = amount.abs().where(known).groupby(lines.document_id, sort=True).sum(min_count=1)
        amount_net = (amount * sign).groupby(lines.document_id, sort=True).sum(min_count=1)
        debit = local.where(dc.eq("S")).groupby(lines.document_id, sort=True).sum(min_count=1)
        credit = local.where(dc.eq("H")).groupby(lines.document_id, sort=True).sum(min_count=1)
        unknown_count = (~known).groupby(lines.document_id, sort=True).sum()
        negative_local_count = local.lt(0).groupby(lines.document_id, sort=True).sum().reindex(result.index, fill_value=0)
        negative_amount_count = amount.lt(0).groupby(lines.document_id, sort=True).sum().reindex(result.index, fill_value=0)
        result.loc[:, "rel_local_negative_posting_share"] = _ratio_series(
            negative_local_count.astype(float), total_positions).reindex(result.index)
        result.loc[:, "rel_amount_negative_posting_share"] = _ratio_series(
            negative_amount_count.astype(float), total_positions).reindex(result.index)
        result.loc[:, "rel_local_gross_share_known"] = _ratio_series(known_gross, gross).reindex(result.index)
        result.loc[:, "rel_local_net_share"] = _ratio_series(net, known_gross).reindex(result.index)
        result.loc[:, "rel_local_balance_residual"] = _ratio_series(net.abs(), known_gross).where(complete_local).reindex(result.index)
        result.loc[:, "rel_amount_net_share"] = _ratio_series(amount_net, amount_gross).reindex(result.index)
        result.loc[:, "rel_amount_balance_residual"] = _ratio_series(amount_net.abs(), amount_gross).where(complete_amount).reindex(result.index)
        result.loc[:, "rel_debit_local_share"] = _ratio_series(debit, known_gross).reindex(result.index)
        result.loc[:, "rel_credit_local_share"] = _ratio_series(credit, known_gross).reindex(result.index)
        result.loc[:, "rel_local_debit_credit_ratio"] = _ratio_series(debit, credit).reindex(result.index)
        result.loc[:, "rel_local_net_to_debit_ratio"] = _ratio_series(net, debit).reindex(result.index)
        result.loc[:, "rel_local_net_to_credit_ratio"] = _ratio_series(net, credit).reindex(result.index)
        result.loc[:, "rel_unknown_direction_position_share"] = _ratio_series(
            unknown_count.astype(float), quality.rel_position_count.astype(float)).reindex(result.index)

        # A role total is complete only when all its postings have a known
        # direction and amount. Otherwise both debit/credit subtotals are NaN.
        role_totals: dict[tuple[str, str], dict[str, pd.Series]] = {}
        for field, categories, prefix in (("account type", ACCOUNT_TYPES, "rel_account"),
                                         ("transaction", TRANSACTIONS, "rel_transaction")):
            for category in categories:
                role = lines[field].eq(category)
                bad_role = role & (~known | local.isna())
                incomplete_documents = lines.loc[bad_role, "document_id"].drop_duplicates()
                values = {}
                for direction, code in (("debit", "S"), ("credit", "H")):
                    mask = role & dc.eq(code)
                    observed = local.loc[mask].groupby(lines.loc[mask, "document_id"], sort=True).sum(min_count=1)
                    present = lines.loc[mask, "document_id"].drop_duplicates()
                    values[direction] = observed.reindex(result.index).where(
                        observed.reindex(result.index).notna(),
                        pd.Series(0.0, index=result.index).where(~result.index.isin(present), np.nan))
                    values[direction] = values[direction].where(
                        ~result.index.isin(incomplete_documents), np.nan)
                # Unknown or missing rows invalidate both directional totals,
                # including a role that also has other known postings.
                values["debit"] = values["debit"].where(~result.index.isin(incomplete_documents), np.nan)
                values["credit"] = values["credit"].where(~result.index.isin(incomplete_documents), np.nan)
                base = f"{prefix}_{category}"
                for direction in ("debit", "credit"):
                    result.loc[:, f"{base}_{direction}_share"] = _ratio_series(values[direction], known_gross).reindex(result.index)
                result.loc[:, f"{base}_net_share"] = _ratio_series(values["debit"] - values["credit"], known_gross).reindex(result.index)
                role_totals[(field, category)] = values

        inv = role_totals[("transaction", "BSX")]
        wrx = role_totals[("transaction", "WRX")]
        vendor = role_totals[("account type", "K")]
        inv_net = inv["debit"] - inv["credit"]
        vendor_net = vendor["debit"] - vendor["credit"]
        result.loc[:, "rel_bsX_to_wrx_debit_ratio"] = _ratio_series(inv["debit"], wrx["debit"]).reindex(result.index)
        result.loc[:, "rel_vendor_credit_to_inventory_debit_ratio"] = _ratio_series(vendor["credit"], inv["debit"]).reindex(result.index)
        result.loc[:, "rel_vendor_net_to_inventory_net_ratio"] = _ratio_series(vendor_net, inv_net).reindex(result.index)
        result.loc[:, "rel_inventory_bsX_net_share"] = _ratio_series(inv_net, known_gross).reindex(result.index)
        result.loc[:, "rel_vendor_net_share"] = _ratio_series(vendor_net, known_gross).reindex(result.index)

        # Compare only same-document, same-material, same-entry-unit prices.
        qty = lines["quantity in entry unit"]
        valid = (lines.material.notna() & lines["unit of entry"].notna() & local.notna() & local.abs().gt(1e-12)
                 & qty.notna() & qty.abs().gt(1e-12))
        prices = lines.loc[valid, ["document_id", "material", "unit of entry"]].copy()
        prices["log_price"] = np.log(local.loc[valid].abs() / qty.loc[valid].abs())
        price_keys = ["document_id", "material", "unit of entry"]
        price_groups = prices.groupby(price_keys, sort=False).log_price
        center = price_groups.transform("median")
        prices["abs_deviation"] = (prices.log_price - center).abs()
        stats = prices.groupby(price_keys, sort=False).agg(
            _count=("log_price", "count"), _range=("log_price", lambda x: x.max() - x.min()))
        stats["_mad"] = prices.groupby(price_keys, sort=False).abs_deviation.median()
        multi = stats.loc[stats._count.ge(2)]
        multi_by_doc = multi.groupby(level=0, sort=True)
        result.loc[:, "rel_multi_line_material_groups"] = multi_by_doc.size().reindex(result.index, fill_value=0)
        result.loc[:, "rel_material_price_log_mad_mean"] = multi_by_doc._mad.mean().reindex(result.index)
        result.loc[:, "rel_material_price_log_range_max"] = multi_by_doc._range.max().reindex(result.index)
        price_count = valid.groupby(lines.document_id, sort=True).sum()
        result.loc[:, "rel_material_price_line_coverage"] = _ratio_series(
            price_count.astype(float), quality.rel_position_count.astype(float)).reindex(result.index)

        # Negative signed amounts may represent reversals, but this source's
        # sign convention is not independently established. Keep their counts
        # and coverage while withholding directional aggregates and residuals.
        local_directional = ["rel_local_net_share", "rel_local_balance_residual",
                              "rel_debit_local_share", "rel_credit_local_share",
                              "rel_local_debit_credit_ratio", "rel_local_net_to_debit_ratio",
                              "rel_local_net_to_credit_ratio", "rel_bsX_to_wrx_debit_ratio",
                              "rel_vendor_credit_to_inventory_debit_ratio",
                              "rel_vendor_net_to_inventory_net_ratio", "rel_inventory_bsX_net_share",
                              "rel_vendor_net_share"]
        local_directional += [name for name in FEATURES if name.startswith("rel_account_") or name.startswith("rel_transaction_")]
        result.loc[negative_local_count.gt(0), local_directional] = np.nan
        result.loc[negative_amount_count.gt(0), ["rel_amount_net_share", "rel_amount_balance_residual"]] = np.nan

    return result[FEATURES].replace([np.inf, -np.inf], np.nan).sort_index()

