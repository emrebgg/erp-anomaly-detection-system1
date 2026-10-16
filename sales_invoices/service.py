"""Read-only API queries for the frozen UCI sales invoice review run."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd


class InvoiceNotFound(LookupError):
    """Invoice identifier is absent from the frozen scored population."""


class SalesInvoiceService:
    MAX_PAGE_SIZE = 100
    MAX_QUERY_LENGTH = 200
    PARTITIONS = {"all", "train", "calibration", "test"}
    CHANNELS = {"all", "statistical", "structural", "product_context", "data_quality", "company_context", "price_context"}

    def __init__(self, root: Path | str, output: Path | str | None = None, version: str = "v1"):
        if version not in {"v1", "v2", "v3"}:
            raise ValueError("version must be v1, v2, or v3")
        self.version = version
        self.root = Path(root).resolve()
        self.output = Path(output) if output is not None else self.root / "outputs" / f"sales_invoices_{version}"
        if not self.output.is_absolute():
            self.output = self.root / self.output
        self.output = self.output.resolve()
        self.manifest = self._verify_run()
        self.report = json.loads((self.output / "report.json").read_text(encoding="utf-8"))
        self.controlled_report = json.loads((self.output / "controlled_report.json").read_text(encoding="utf-8"))
        # The report's own digest is part of the manifest, so analysis_id must
        # be attached at read time rather than baked into report.json.
        self.report["analysis_id"] = self.manifest["analysis_id"]
        docs = pd.read_parquet(self.output / "documents.parquet")
        lines = pd.read_parquet(self.output / "lines.parquet")
        required_docs = {"invoice_id", "partition", "channels_json", "findings_json"}
        required_lines = {"row_id", "invoice_id", "stock_code", "description", "quantity", "unit_price",
                          "invoice_date", "customer_id", "country", "unit_price_reference", "price_history_count",
                          "price_ratio", "quantity_reference", "quantity_ratio", "quantity_upper_bound",
                          "source_sheet", "source_row"}
        if version == "v3":
            required_lines |= {"price_supported", "price_nonconformity", "context_price", "price_lower",
                               "price_upper", "price_support_invoices", "price_context_level",
                               "price_context_flag", "price_context_threshold"}
        if required_docs - set(docs.columns) or required_lines - set(lines.columns):
            raise ValueError("Sales invoice artifacts do not match the expected schema.")
        docs["invoice_id"] = docs.invoice_id.astype(str)
        lines["invoice_id"] = lines.invoice_id.astype(str)
        if docs.invoice_id.duplicated().any() or lines.row_id.astype(str).duplicated().any():
            raise ValueError("Sales invoice artifacts contain duplicate identifiers.")
        self._docs = docs.set_index("invoice_id", drop=False)
        self._lines = lines
        self._offset_index = self._build_potential_offset_index(lines) if version in {"v2", "v3"} else {}
        self._fingerprints = self._capture_fingerprints()
        self.assert_unchanged()

    def _capture_fingerprints(self):
        paths = [self.output / name for name in ("report.json", "documents.parquet", "lines.parquet", "controlled_report.json")]
        paths += [self.root / "sales_invoices" / "service.py",
                  self.root / "sales_invoices" / ("integrity_v3.py" if self.version == "v3" else "integrity_v2.py" if self.version == "v2" else "integrity.py")]
        return {str(p.resolve()): (p.stat().st_size, p.stat().st_mtime_ns) for p in paths}

    def assert_unchanged(self):
        for filename, expected in self._fingerprints.items():
            path = Path(filename)
            try:
                stat = path.stat()
            except FileNotFoundError as exc:
                raise RuntimeError(f"sales invoice artifact disappeared: {path.name}") from exc
            if (stat.st_size, stat.st_mtime_ns) != expected:
                raise RuntimeError(f"sales invoice artifact changed after verification: {path.name}")
        self._verify_run()

    def _verify_run(self):
        if self.version == "v3":
            from .integrity_v3 import verify_run
        elif self.version == "v2":
            from .integrity_v2 import verify_run
        else:
            from .integrity import verify_run
        return verify_run(self.root, self.output)

    @staticmethod
    def _json_list(value):
        if isinstance(value, list):
            return value
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return []
        try:
            parsed = json.loads(value) if isinstance(value, str) else value
            return parsed if isinstance(parsed, list) else []
        except (TypeError, ValueError):
            return []

    @staticmethod
    def _offset_key(frame):
        return pd.DataFrame({
            "customer_id": frame.customer_id.fillna("").astype(str).str.strip(),
            "stock_code": frame.stock_code.astype(str),
            "price_key": pd.to_numeric(frame.unit_price, errors="coerce"),
            "quantity_key": pd.to_numeric(frame.quantity, errors="coerce").abs(),
        }, index=frame.index)

    @classmethod
    def _build_potential_offset_index(cls, lines):
        """Build a row index without materializing all opposing relationships."""
        required = {"customer_id", "stock_code", "unit_price", "quantity", "invoice_id", "row_id", "invoice_date"}
        if required - set(lines.columns):
            return pd.DataFrame()
        eligible = lines.loc[
            lines.customer_id.fillna("").astype(str).str.strip().ne("")
            & lines.stock_code.fillna("").astype(str).str.strip().ne("")
            & pd.to_numeric(lines.unit_price, errors="coerce").gt(0)
            & pd.to_numeric(lines.quantity, errors="coerce").ne(0)
        ].copy()
        if eligible.empty:
            return pd.DataFrame()
        keys = cls._offset_key(eligible)
        for column in keys:
            eligible[column] = keys[column]
        eligible["quantity_sign"] = np.sign(pd.to_numeric(eligible.quantity, errors="coerce")).astype(int)
        key_columns = ["customer_id", "stock_code", "price_key", "quantity_key"]
        source_order = [name for name in ("source_sheet", "source_row") if name in eligible.columns]
        if source_order:
            eligible = eligible.sort_values(source_order, kind="stable", na_position="last")
        # Exact source values remain the key; relationships are looked up only
        # for the at-most-ten focused source rows requested by the UI.
        return eligible.set_index(key_columns, drop=False).sort_index(kind="stable")

    def _company_context(self, invoice_id, lines, focus_row_ids=()):
        matches, possible_pair_count, ambiguous_rows, matched_rows = [], 0, 0, 0
        eligible_source = lines.loc[
            lines.customer_id.fillna("").astype(str).str.strip().ne("")
            & lines.stock_code.fillna("").astype(str).str.strip().ne("")
            & pd.to_numeric(lines.unit_price, errors="coerce").gt(0)
            & pd.to_numeric(lines.quantity, errors="coerce").ne(0)
        ].copy()
        eligible_source["_focused"] = eligible_source.row_id.astype(str).isin(set(focus_row_ids))
        source_order = [name for name in ("source_sheet", "source_row") if name in eligible_source.columns]
        if source_order:
            eligible_source = eligible_source.sort_values(["_focused", *source_order],
                                                          ascending=[False, *([True] * len(source_order))],
                                                          kind="stable", na_position="last")
        else:
            eligible_source = eligible_source.sort_values("_focused", ascending=False, kind="stable")
        eligible_count = int(len(eligible_source))
        source_keys = self._offset_key(eligible_source)
        for column in source_keys:
            eligible_source[column] = source_keys[column]
        eligible_source["quantity_sign"] = np.sign(pd.to_numeric(eligible_source.quantity, errors="coerce")).astype(int)
        examined_source = eligible_source.head(10).copy()
        key_columns = ["customer_id", "stock_code", "price_key", "quantity_key"]
        for _, source_row in examined_source.iterrows():
            key = tuple(source_row[column] for column in key_columns)
            try:
                other_rows = self._offset_index.loc[[key]]
            except KeyError:
                continue
            other_rows = other_rows.loc[
                other_rows.quantity_sign.eq(-int(source_row.quantity_sign))
                & other_rows.invoice_id.astype(str).ne(invoice_id)
            ]
            if other_rows.empty:
                continue
            if source_order:
                other_rows = other_rows.sort_values(source_order, kind="stable", na_position="last")
            other_rows = other_rows.drop_duplicates("invoice_id", keep="first")
            other_count = int(len(other_rows))
            if not other_count:
                continue
            matched_rows += 1
            possible_pair_count += other_count
            ambiguous_rows += int(other_count > 1)
            for candidate in other_rows.head(10).to_dict("records"):
                source_date = pd.Timestamp(source_row.invoice_date)
                counterpart_date = pd.Timestamp(candidate["invoice_date"])
                matches.append({
                    "source_row_id": str(source_row.row_id), "source_invoice_id": invoice_id,
                    "source_invoice_date": source_date.isoformat(), "source_quantity": _json_value(source_row.quantity),
                    "counterpart_invoice_id": str(candidate["invoice_id"]), "counterpart_row_id": str(candidate["row_id"]),
                    "counterpart_invoice_date": counterpart_date.isoformat(), "counterpart_quantity": _json_value(candidate["quantity"]),
                    "unit_price_gbp": float(source_row.unit_price),
                    "minutes_apart": abs((counterpart_date - source_date).total_seconds()) / 60.0,
                })
        maximum_date = pd.to_datetime(self._lines.invoice_date, errors="coerce").max()
        return {
            "definition": "same nonempty customer, product code, exactly equal recorded unit price, exact opposite quantity, and different invoice ID",
            "time_scope": "full source period; matches can occur after the displayed invoice date",
            "matched_source_rows": matched_rows, "potential_offset_pairs": possible_pair_count,
            "ambiguous_source_rows": ambiguous_rows, "matches_returned": len(matches),
            "truncated": len(matches) < possible_pair_count, "matches": matches,
            "source_rows_examined": int(len(examined_source)), "eligible_source_rows": eligible_count,
            "source_rows_truncated": eligible_count > len(examined_source),
            "as_of": _json_value(maximum_date),
            "partial_returns_not_matched": "Different quantities, prices, customers, or product codes do not match this exact-pair rule.",
            "interpretation": "Candidate relationships only; absence of a match does not establish absence of a return. Not confirmation of a return, cancellation, fraud, or resolution.",
        }

    def metadata(self):
        self.assert_unchanged()
        return {**self.report, "source_integrity_verified": True, "version": self.version}

    def candidates(self, partition="test", channel="all", q="", page=1, page_size=25):
        self.assert_unchanged()
        if partition not in self.PARTITIONS:
            raise ValueError("partition must be all, train, calibration, or test")
        if channel not in self.CHANNELS:
            raise ValueError("channel must be all, statistical, structural, product_context, or data_quality")
        if not isinstance(page, int) or isinstance(page, bool) or page < 1:
            raise ValueError("page must be a positive integer")
        if not isinstance(page_size, int) or isinstance(page_size, bool) or not 1 <= page_size <= self.MAX_PAGE_SIZE:
            raise ValueError(f"page_size must be between 1 and {self.MAX_PAGE_SIZE}")
        if not isinstance(q, str) or len(q) > self.MAX_QUERY_LENGTH:
            raise ValueError(f"query must be at most {self.MAX_QUERY_LENGTH} characters")
        # Keep invoice_id as a column only; pandas rejects sorting when it is
        # simultaneously the preserved index level and a column label.
        rows = self._docs.loc[self._docs.flagged.astype(bool)].reset_index(drop=True)
        if partition != "all":
            rows = rows.loc[rows.partition.eq(partition)]
        rows["_channels"] = rows.channels_json.map(self._json_list)
        if channel != "all":
            rows = rows.loc[rows._channels.map(lambda xs: channel in xs)]
        if q:
            needle = q.casefold()
            mask = (rows.invoice_id.str.casefold().str.contains(needle, regex=False)
                    | rows.customer_id.astype(str).str.casefold().str.contains(needle, regex=False)
                    | rows.country.astype(str).str.casefold().str.contains(needle, regex=False))
            rows = rows.loc[mask]
        rows = rows.sort_values(["score", "invoice_id"], ascending=[False, True], kind="stable")
        total = len(rows)
        selected = rows.iloc[(page - 1) * page_size:page * page_size]
        items = []
        for row in selected.to_dict("records"):
            item = {k: _json_value(v) for k, v in row.items() if not k.startswith("_") and k not in {"channels_json", "findings_json"}}
            item["channels"] = row["_channels"]
            item["findings"] = self._json_list(row["findings_json"])
            items.append(item)
        return {"analysis_id": self.manifest["analysis_id"], "version": self.version,
                "items": items, "total": int(total), "page": page, "page_size": page_size}

    def evidence(self, invoice_id: str):
        self.assert_unchanged()
        invoice_id = str(invoice_id)
        if invoice_id not in self._docs.index:
            raise InvoiceNotFound(invoice_id)
        row = self._docs.loc[invoice_id]
        lines = self._lines.loc[self._lines.invoice_id.eq(invoice_id)]
        total = len(lines)
        lines = lines.sort_values(["source_sheet", "source_row"], kind="stable", na_position="last")
        findings = self._json_list(row.findings_json)
        finding_codes = {item.get("code") for item in findings if isinstance(item, dict)}
        focused_ids: set[str] = set()

        def focus(mask):
            if bool(mask.any()):
                focused_ids.update(lines.loc[mask, "row_id"].astype(str))

        # Only surface source rows that support an already-present finding.
        if "product_price_deviation" in finding_codes:
            ratios = pd.to_numeric(lines.price_ratio, errors="coerce")
            focus(ratios.ge(5.0) | ratios.le(0.2))
        if "product_quantity_deviation" in finding_codes:
            ratios = pd.to_numeric(lines.quantity_ratio, errors="coerce")
            quantities = pd.to_numeric(lines.quantity, errors="coerce")
            upper = pd.to_numeric(lines.quantity_upper_bound, errors="coerce")
            focus(ratios.ge(10.0) & quantities.gt(upper))
        if self.version == "v3" and "conditional_price_deviation" in finding_codes and "price_context_flag" in lines:
            focus(lines.price_context_flag.fillna(False).astype(bool))
        if "negative_unit_price" in finding_codes:
            focus(pd.to_numeric(lines.unit_price, errors="coerce").lt(0))
        global_policy = self.report.get("policy", {}).get("global_guards", {}) if self.version in {"v2", "v3"} else {}
        merchandise = lines.stock_code.fillna("").astype(str).str.strip().str.fullmatch(r"[0-9]{5}[A-Za-z]*")
        if "global_quantity_extreme" in finding_codes:
            threshold = global_policy.get("global_quantity_threshold")
            if threshold is not None:
                focus(merchandise & pd.to_numeric(lines.quantity, errors="coerce").abs().gt(float(threshold)))
        if "global_line_value_extreme" in finding_codes:
            threshold = global_policy.get("global_line_value_threshold")
            if threshold is not None:
                bad_debt = (lines.invoice_id.str.upper().str.startswith("A")
                            & pd.to_numeric(lines.unit_price, errors="coerce").lt(0)
                            & lines.description.fillna("").astype(str).str.strip().str.casefold().str.startswith("adjust bad debt"))
                value = (pd.to_numeric(lines.quantity, errors="coerce")
                         * pd.to_numeric(lines.unit_price, errors="coerce")).abs()
                focus(merchandise & ~bad_debt & value.gt(float(threshold)))
        if "cancellation_positive_quantity" in finding_codes:
            focus(pd.to_numeric(lines.quantity, errors="coerce").gt(0))
        for code, column in (("multiple_customers", "customer_id"),
                             ("multiple_countries", "country"),
                             ("inconsistent_invoice_timestamp", "invoice_date")):
            if code in finding_codes:
                values = lines[column].astype(str)
                distinct = values.drop_duplicates().tolist()
                # Include one source row for every conflicting header value.
                if len(distinct) > 1:
                    representatives = lines.assign(_value=values).groupby("_value", sort=False, dropna=False).head(1).index
                    focus(lines.index.isin(representatives))

        lines = lines.assign(_focused=lines.row_id.astype(str).isin(focused_ids))
        lines = lines.sort_values(["_focused", "source_sheet", "source_row"],
                                  ascending=[False, True, True], kind="stable", na_position="last")
        selected = lines.head(100).drop(columns=["_focused"])
        records = []
        for record in selected.to_dict("records"):
            value = _record_values(record)
            value["is_focused"] = str(record["row_id"]) in focused_ids
            records.append(value)
        result = {"analysis_id": self.manifest["analysis_id"], "version": self.version,
                "invoice_id": invoice_id, "document": {k: _json_value(v) for k, v in row.items()
                if k not in {"channels_json", "findings_json"}},
                "channels": self._json_list(row.channels_json), "findings": findings,
                "lines": records, "line_total": int(total), "line_limit": 100,
                "focus_row_ids": sorted(focused_ids), "focused_line_count": len(focused_ids),
                "real_precision": None, "real_recall": None,
                "fraud_confirmed": False, "legal_violation_confirmed": False}
        if self.version in {"v2", "v3"}:
            result["company_context"] = self._company_context(invoice_id, lines, focused_ids)
        return result

    def lines_csv(self, invoice_id: str):
        self.assert_unchanged()
        if str(invoice_id) not in self._docs.index:
            raise InvoiceNotFound(str(invoice_id))
        return _csv_frame(self._lines.loc[self._lines.invoice_id.eq(str(invoice_id))])

    def export_csv(self):
        self.assert_unchanged()
        frame = self._docs.drop(columns=["channels_json", "findings_json"], errors="ignore").copy()
        frame["analysis_id"] = self.manifest["analysis_id"]
        frame["version"] = self.version
        return _csv_frame(frame)

    def review_sample(self):
        """Return only sampled IDs; never reveal candidate membership or stratum."""
        self.assert_unchanged()
        sample_path = self.output / "review_sample.csv"
        sample = pd.read_csv(sample_path, dtype=str, keep_default_na=False)
        if not {"invoice_id", "stratum"}.issubset(sample.columns) or sample.invoice_id.duplicated().any():
            raise ValueError("Blind review sample has an unexpected schema.")
        ids = sample.invoice_id.tolist()
        if any(identity not in self._docs.index for identity in ids):
            raise ValueError("Blind review sample references an unknown invoice.")
        return {"analysis_id": self.manifest["analysis_id"], "total": len(ids),
                "items": [{"invoice_id": identity} for identity in ids]}

    def review_template_csv(self):
        self.assert_unchanged()
        sample = pd.read_csv(self.output / "review_sample.csv", dtype=str, keep_default_na=False)
        if not {"invoice_id", "stratum"}.issubset(sample.columns) or sample.invoice_id.duplicated().any():
            raise ValueError("Blind review sample has an unexpected schema.")
        template = pd.DataFrame({
            "analysis_id": self.manifest["analysis_id"],
            "invoice_id": sample.invoice_id,
            "label": "", "reviewer_id": "", "note": "",
        })
        return _csv_frame(template)

    def review_evidence(self, invoice_id: str):
        self.assert_unchanged()
        sample = pd.read_csv(self.output / "review_sample.csv", dtype=str, keep_default_na=False)
        allowed = set(sample.invoice_id)
        invoice_id = str(invoice_id)
        if invoice_id not in allowed:
            raise InvoiceNotFound(invoice_id)
        raw_columns = ["row_id", "invoice_id", "stock_code", "description", "quantity",
                       "unit_price", "invoice_date", "customer_id", "country", "source_sheet", "source_row"]
        lines = self._lines.loc[self._lines.invoice_id.eq(invoice_id)]
        if set(raw_columns) - set(lines.columns) or lines.empty:
            raise ValueError("Blind source evidence has an unexpected schema.")
        raw = lines.loc[:, raw_columns]
        dates = pd.to_datetime(raw.invoice_date, errors="raise")
        row = self._docs.loc[invoice_id]
        header = {
            "invoice_id": invoice_id,
            "invoice_date": dates.min().isoformat(),
            "customer_id": str(row.customer_id),
            "country": str(row.country),
            "line_count": len(raw),
            "total_gbp": float((pd.to_numeric(raw.quantity) * pd.to_numeric(raw.unit_price)).sum()),
        }
        return {"analysis_id": self.manifest["analysis_id"], "invoice_id": invoice_id,
                "header": header, "lines": [_record_values(record) for record in raw.to_dict("records")],
                "line_total": len(raw)}


def _json_value(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and not pd.notna(value):
        return None
    return value


def _record_values(record):
    return {str(k): _json_value(v) for k, v in record.items()}


def _csv_frame(frame: pd.DataFrame) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(frame.columns)
    for row in frame.itertuples(index=False, name=None):
        writer.writerow([_csv_safe(_json_value(value)) for value in row])
    return buffer.getvalue()


def _csv_safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value
