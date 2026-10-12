"""Full-source constraint audit plus quarantined, full-record intervention tests.

Labels describe introduced source-contract failures, never SAP fraud outcomes.
The generator, scoring pass and label evaluation are separate; source tables
and ranking models remain unchanged. No threshold or model is tuned here.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random

import pandas as pd
import pyarrow.dataset as ds
import pyarrow.parquet as pq

from anomaly_recognition.integrity import (
    begin_bundle, bind_files, classification_metrics, finish_bundle, json_bytes,
    verify_bundle, write_json,
)
from .recognition import PARTIES, RULE_CATALOG, VERSION, evaluate_order

DEFAULT_OUTPUT = "outputs/salt_recognition_v1"
SEED = 2026101401
PER_SCENARIO = 160
POSITIVES = {
    "reused_source_item_key": "duplicate_item_key",
    "reused_order_position": "duplicate_item_position",
    "unresolvable_party_key": "unresolved_customer_reference",
    "unresolvable_customer_address": "unresolved_address_reference",
    "removed_item_primary_key": "missing_item_key",
    "removed_item_header_link": "missing_header_reference",
    "mispackaged_other_order_line": "wrong_header_reference",
}
NEGATIVES = (
    "same_product_multiple_positions", "multiple_delivery_recipients", "different_payer_and_bill_to",
    "multiple_plants_and_shipping_points", "valid_zero_category_and_customer",
    "different_header_item_incoterms", "blank_nonkey_category", "large_valid_order",
)


def verify_benchmark(root: Path | str, output: Path | str | None = None) -> dict:
    root = Path(root).resolve()
    return verify_bundle(root, Path(output) if output is not None else root / DEFAULT_OUTPUT)


def _safe(row):
    return {key: value.isoformat() if hasattr(value, "isoformat") else value for key, value in row.items()}


def _write_lines(path, rows):
    with Path(path).open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n")


def _read_lines(path):
    with Path(path).open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def _audit(headers, items, customer_map, address_keys):
    """Independent vectorized scan of the entire release, including orphans."""
    header_keys = set(headers.SALESDOCUMENT)
    flags = pd.DataFrame(False, index=items.index, columns=[row["code"] for row in RULE_CATALOG])
    flags["missing_item_key"] = items.ID.isna()
    flags["duplicate_item_key"] = items.ID.duplicated(keep=False)
    flags["duplicate_item_position"] = items.duplicated(["SALESDOCUMENT", "SALESDOCUMENTITEM"], keep=False)
    flags["missing_header_reference"] = items.SALESDOCUMENT.isna()
    # A release orphan differs from a packet membership failure; expose it separately.
    orphan = items.SALESDOCUMENT.notna() & ~items.SALESDOCUMENT.isin(header_keys)
    for role in PARTIES:
        present = items[role].notna() & items[role].ge(0)
        flags["unresolved_customer_reference"] |= present & ~items[role].isin(customer_map)
        invalid_addresses = {customer for customer, address in customer_map.items()
                             if address is not None and address >= 0 and address not in address_keys}
        flags["unresolved_address_reference"] |= present & items[role].isin(invalid_addresses)
    counts = {name: int(items.loc[flags[name], "SALESDOCUMENT"].nunique()) for name in flags.columns}
    counts["missing_document_key"] = int(headers.SALESDOCUMENT.isna().sum())
    empty = header_keys - set(items.SALESDOCUMENT)
    counts["no_items_in_complete_packet"] = len(empty)
    bad_document_ids = set(items.loc[flags.any(axis=1), "SALESDOCUMENT"].dropna()) & header_keys
    return {
        "population": {"orders": len(headers), "items": len(items)},
        "finding_counts": counts, "records_with_observed_deviation": len(bad_document_ids),
        "finding_unit": "existing source orders; unattached item rows are counted separately",
        "records_with_review_signal": len(empty), "orphan_items_without_source_header": int(orphan.sum()),
        "header_primary_key_duplicates": int(headers.SALESDOCUMENT.duplicated(keep=False).sum()),
        "scope": "Released key/FK constraints only; no confirmed real anomaly/fraud labels",
        "real_precision": None, "real_recall": None,
    }


def _local_context(rows, customer_map, address_keys):
    referenced = {row[role] for row in rows for role in PARTIES if row.get(role) is not None and row[role] >= 0}
    local = {party: customer_map[party] for party in referenced if party in customer_map}
    addresses = {address for address in local.values() if address in address_keys}
    return local, addresses


def _intervene(packet, scenario, rng, known_customers, customer_map, address_keys, value_domains, next_id, next_position, other_header):
    """Changes source fields/records, never detector features or label columns."""
    changed = deepcopy(packet)
    header, items = changed["header"], changed["items"]
    changes = []
    target = rng.randrange(len(items))
    def set_field(row, field, value, location):
        before = row.get(field)
        row[field] = value
        changes.append({"location": location, "field": field, "before": before, "after": value})
    def extra_item(position):
        row = deepcopy(items[target])
        row["ID"] = next_id
        row["SALESDOCUMENTITEM"] = position
        items.append(row)
        changes.append({"location": f"items[{len(items)-1}]", "field": "added_complete_line", "before": None, "after": row})
        return row
    if scenario == "reused_source_item_key":
        row = extra_item(next_position)
        row["ID"] = items[target]["ID"]
    elif scenario == "reused_order_position":
        extra_item(items[target]["SALESDOCUMENTITEM"])
    elif scenario == "unresolvable_party_key":
        role = rng.choice(PARTIES)
        set_field(items[target], role, max(known_customers) + 1001 + rng.randrange(10000), f"items[{target}]")
    elif scenario == "unresolvable_customer_address":
        party = items[target][rng.choice(PARTIES)]
        changed["customer_overrides"] = {str(party): max(address_keys) + 1001 + rng.randrange(10000)}
        changes.append({"location": f"customer[{party}]", "field": "ADDRESSID", "before": customer_map[party],
                        "after": changed["customer_overrides"][str(party)]})
    elif scenario == "removed_item_primary_key":
        set_field(items[target], "ID", None, f"items[{target}]")
    elif scenario == "removed_item_header_link":
        set_field(items[target], "SALESDOCUMENT", None, f"items[{target}]")
    elif scenario == "mispackaged_other_order_line":
        set_field(items[target], "SALESDOCUMENT", other_header, f"items[{target}]")
    elif scenario == "same_product_multiple_positions":
        extra_item(next_position)
    elif scenario == "multiple_delivery_recipients":
        row = extra_item(next_position)
        alternatives = [key for key in known_customers if key != items[target]["SHIPTOPARTY"]]
        set_field(row, "SHIPTOPARTY", rng.choice(alternatives), f"items[{len(items)-1}]")
    elif scenario == "different_payer_and_bill_to":
        alternatives = [key for key in known_customers if key not in {items[target]["BILLTOPARTY"], items[target]["PAYERPARTY"]}]
        set_field(items[target], "PAYERPARTY", rng.choice(alternatives), f"items[{target}]")
    elif scenario == "multiple_plants_and_shipping_points":
        row = extra_item(next_position)
        for field in ("PLANT", "SHIPPINGPOINT"):
            set_field(row, field, rng.choice([value for value in value_domains[field] if value != row[field]]), f"items[{len(items)-1}]")
    elif scenario == "valid_zero_category_and_customer":
        set_field(header, "SHIPPINGCONDITION", 0, "header")
        set_field(header, "CUSTOMERPAYMENTTERMS", 0, "header")
        set_field(items[target], "SOLDTOPARTY", 0, f"items[{target}]")
    elif scenario == "different_header_item_incoterms":
        alternatives = [value for value in value_domains["ITEMINCOTERMSCLASSIFICATION"]
                        if value not in {header["HEADERINCOTERMSCLASSIFICATION"], items[target]["ITEMINCOTERMSCLASSIFICATION"]}]
        set_field(items[target], "ITEMINCOTERMSCLASSIFICATION", rng.choice(alternatives), f"items[{target}]")
    elif scenario == "blank_nonkey_category":
        set_field(items[target], "SALESDOCUMENTITEMCATEGORY", "", f"items[{target}]")
    elif scenario == "large_valid_order":
        for index in range(40):
            row = extra_item(f"{int(next_position) + index*10:06d}")
            row["ID"] = next_id + index
    else:
        raise ValueError(scenario)
    return changed, changes


def _evaluate_packet(packet, customer_map, address_keys):
    local, addresses = _local_context(packet["items"], customer_map, address_keys)
    local.update({int(key): value for key, value in packet.get("customer_overrides", {}).items()})
    return evaluate_order(packet["header"], packet["items"], local, addresses, master_data_complete=True)


def run_benchmark(root: Path | str, output: Path | str | None = None) -> dict:
    root = Path(root).resolve()
    output = Path(output).resolve() if output is not None else root / DEFAULT_OUTPUT
    from .integrity import verify_run
    # Genuine-source publisher/run proof is mandatory before constructing copies.
    verify_run(root, root / "outputs/salt_audit/v2")
    tables = root / "outputs/salt_audit/tables"
    names = [f"outputs/salt_audit/tables/{name}.parquet" for name in ("salesdocument", "salesdocumentitem", "customer", "address")]
    plan = {
        "version": VERSION, "seed": SEED, "per_scenario": PER_SCENARIO,
        "pool": "2020 created headers; 1-80 source lines; unique base orders; no fit/calibration",
        "positive_scenarios": POSITIVES, "hard_negative_scenarios": list(NEGATIVES),
        "paired_controls": True, "ranking_models_used_or_retuned": False,
        "no_fraud_labels": True, "expected_scope": "source-record constraints only",
        "code_sha256": bind_files(root, ["salt_audit/recognition.py", "salt_audit/recognition_benchmark.py",
                                         "anomaly_recognition/integrity.py"]),
        "source_sha256": bind_files(root, ["outputs/salt_audit/source_manifest.json", *names]),
    }
    existing = begin_bundle(root, output, plan)
    if existing is not None:
        return existing
    headers = pq.read_table(tables / "salesdocument.parquet").to_pandas()
    items = pq.read_table(tables / "salesdocumentitem.parquet",
                          columns=["ID", "SALESDOCUMENT", "SALESDOCUMENTITEM", *PARTIES,
                                   "PLANT", "SHIPPINGPOINT", "ITEMINCOTERMSCLASSIFICATION"]).to_pandas()
    customer_table = pq.read_table(tables / "customer.parquet").to_pandas()
    customer_map = dict(zip(customer_table.CUSTOMER.astype(int), customer_table.ADDRESSID.astype(int)))
    address_keys = set(pq.read_table(tables / "address.parquet", columns=["ADDRESSID"]).column(0).to_pylist())
    source_audit = _audit(headers, items, customer_map, address_keys)
    counts = items.groupby("SALESDOCUMENT").size()
    eligible = headers.loc[pd.to_datetime(headers.CREATIONTIMESTAMP).dt.year.eq(2020) &
                           headers.SALESDOCUMENT.map(counts).between(1,80), "SALESDOCUMENT"].astype(int).tolist()
    rng = random.Random(SEED)
    scenario_names = [*POSITIVES, *NEGATIVES]
    selected = rng.sample(sorted(eligible), PER_SCENARIO * len(scenario_names))
    selected_set = set(selected)
    raw_items = ds.dataset(tables / "salesdocumentitem.parquet").to_table(
        filter=ds.field("SALESDOCUMENT").isin(selected)).to_pylist()
    grouped = {}
    for row in raw_items:
        grouped.setdefault(int(row["SALESDOCUMENT"]), []).append(_safe(row))
    header_map = {int(row["SALESDOCUMENT"]): _safe(row) for row in headers.loc[headers.SALESDOCUMENT.isin(selected_set)].to_dict("records")}
    max_item_id = int(items.ID.max())
    known_customers = sorted(customer_map)
    value_domains = {field: sorted(items[field].dropna().astype(int).unique().tolist())
                     for field in ("PLANT", "SHIPPINGPOINT", "ITEMINCOTERMSCLASSIFICATION")}
    packets, labels, example_metadata = [], [], {}
    for scenario_index, scenario in enumerate(scenario_names):
        for within_index in range(PER_SCENARIO):
            index = scenario_index * PER_SCENARIO + within_index
            document = selected[index]
            base = {"header": header_map[document], "items": grouped[document]}
            next_position = f"{max(int(row['SALESDOCUMENTITEM']) for row in base['items']) + 100:06d}"
            mutant, changes = _intervene(base, scenario, rng, known_customers, customer_map, address_keys, value_domains,
                                          max_item_id + 100 + index*100, next_position, selected[(index+1)%len(selected)])
            example_id = f"sales-{index:05d}"
            packets.append({"example_id": example_id, "packet": mutant})
            positive = scenario in POSITIVES
            labels.append({"example_id": example_id, "base_document": document, "scenario": scenario,
                           "expected_positive": positive, "expected_codes": [POSITIVES[scenario]] if positive else []})
            if within_index < 2:
                example_metadata[example_id] = dict(scenario=scenario, label_kind="controlled_injected_deviation" if positive else "hard_negative", changes=changes)
            if positive:
                clean_id = example_id + "-paired"
                packets.append({"example_id": clean_id, "packet": deepcopy(base)})
                labels.append({"example_id": clean_id, "base_document": document, "scenario": "unchanged_paired_source",
                               "expected_positive": False, "expected_codes": []})
                if within_index == 0:
                    example_metadata[clean_id] = dict(scenario="unchanged_paired_source", label_kind="unchanged_source", changes=[])
    _write_lines(output / "interventions.jsonl", packets)
    _write_lines(output / "labels.jsonl", labels)
    # Prediction pass reads only packets. Label/scenario metadata is never fed to checks.
    predictions, examples = [], []
    for record in _read_lines(output / "interventions.jsonl"):
        packet = record["packet"]
        findings = _evaluate_packet(packet, customer_map, address_keys)
        codes = sorted({finding["code"] for finding in findings if finding["evidence_status"] == "observed_deviation"})
        predictions.append({"example_id": record["example_id"], "predicted_positive": bool(codes), "predicted_codes": codes})
        if record["example_id"] in example_metadata:
            local, address_context = _local_context(packet["items"], customer_map, address_keys)
            local.update({int(key): value for key, value in packet.get("customer_overrides", {}).items()})
            examples.append({"example_id": record["example_id"], "domain": "sales", **example_metadata[record["example_id"]],
                             "header": packet["header"], "items": packet["items"],
                             "customers": [{"CUSTOMER": key, "ADDRESSID": value} for key,value in sorted(local.items())],
                             "addresses": [{"ADDRESSID": key} for key in sorted(address_context)], "findings": findings,
                             "master_context_projection": "complete referenced keys, address geography excluded"})
    _write_lines(output / "predictions.jsonl", predictions)
    # Labels are read only after predictions have been persisted.
    by_id = {row["example_id"]: row for row in predictions}
    evaluated = [{**label, **by_id[label["example_id"]]} for label in _read_lines(output / "labels.jsonl")]
    metrics = classification_metrics(evaluated)
    metrics["exact_type_matches"] = sum(row["expected_codes"] == row["predicted_codes"] for row in evaluated)
    metrics["type_recognition_accuracy"] = metrics["exact_type_matches"] / len(evaluated)
    metrics["eligible_source_orders"] = len(eligible)
    metrics["unique_base_orders"] = len(selected)
    metrics["pool_sha256"] = hashlib.sha256(json_bytes(selected)).hexdigest()
    metrics["scope"] = "Only introduced key/FK/packet membership failures, not semantic fraud detection"
    write_json(output / "examples.json", examples)
    report = {
        "version": VERSION, "evaluation_kind": "controlled_record_interventions",
        "rule_catalog": RULE_CATALOG, "source_audit": source_audit, "controlled_metrics": metrics,
        "real_precision": None, "real_recall": None,
        "limitations": [
            "SALT is a completed-order snapshot released for field autocompletion; no actual fraud labels exist.",
            "The real release has no violations of these checked key/FK constraints; statistical candidates remain unconfirmed.",
            "Controlled performance is a regression/specification check for known constraints, not learned novel fraud generalization.",
            "Hard negatives are valid for these source constraints; their business legitimacy is not independently certified.",
            "Multiple recipients/payers, repeated products, zero codes, blank categories and Incoterms differences are not violations by themselves.",
            "No amounts, quantities, invoices, approvals, tax or payment events are available; those anomalies cannot be tested here.",
            "Wrong-header intervention tests mispackaged complete-order input; a plausible existing-header reassignment in the database needs independent business evidence.",
            "Complete master-key coverage is mandatory for FK conclusions; incomplete context must not create alerts.",
        ],
    }
    markdown = ("# Satışta türlendirilmiş kayıt tutarlılığı kontrolleri\n\n"
                f"Gerçek kaynak: {len(headers):,} sipariş, {len(items):,} kalem. Bu kontrollerde gözlenen tutarlılık hatası: "
                f"{source_audit['records_with_observed_deviation']}. Gerçek precision/recall bilinmiyor.\n\n"
                f"Kontrollü tam-kayıt müdahaleleri: {metrics['records']:,} paket, {len(selected):,} farklı kaynak sipariş; "
                f"TP={metrics['tp']}, FP={metrics['fp']}, FN={metrics['fn']}, TN={metrics['tn']}. "
                f"Precision={metrics['precision']:.4f}, recall={metrics['recall']:.4f}; yalnız tanımlı kayıt kısıtları.\n\n"
                "Ham kaynak/model değiştirilmedi. Müdahaleler, etiketler ve tahminler ayrı dosyalardadır; kod/plan önce sabitlenir.\n\n" +
                "\n".join(f"- {item}" for item in report["limitations"]) + "\n")
    (output / "report.md").write_text(markdown, encoding="utf-8")
    return finish_bundle(root, output, report, ["interventions.jsonl", "labels.jsonl", "predictions.jsonl", "examples.json", "report.md"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    result = run_benchmark(arguments.root, arguments.output)
    print(json.dumps({"analysis_id": result["analysis_id"], "source_audit": result["source_audit"],
                      "controlled_metrics": result["controlled_metrics"]}, ensure_ascii=False, indent=2))
