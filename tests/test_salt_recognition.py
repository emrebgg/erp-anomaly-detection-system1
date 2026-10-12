from copy import deepcopy
import json

import pytest

from salt_audit.recognition import evaluate_order


def packet():
    header = {"SALESDOCUMENT": 12, "SHIPPINGCONDITION": 0}
    items = [{"ID": 0, "SALESDOCUMENT": 12, "SALESDOCUMENTITEM": "000010", "PRODUCT": "same",
              "SOLDTOPARTY": 0, "SHIPTOPARTY": 7, "BILLTOPARTY": 0, "PAYERPARTY": 8},
             {"ID": 1, "SALESDOCUMENT": 12, "SALESDOCUMENTITEM": "000020", "PRODUCT": "same",
              "SOLDTOPARTY": 0, "SHIPTOPARTY": 8, "BILLTOPARTY": 7, "PAYERPARTY": 0}]
    return header, items, {0: 10, 7: 11, 8: 12}, {10, 11, 12}


def codes(findings):
    return {row["code"] for row in findings if row["evidence_status"] == "observed_deviation"}


def test_valid_zero_ids_products_and_distinct_party_roles_are_not_errors():
    header, items, customers, addresses = packet()
    before = deepcopy((header, items, customers, addresses))
    assert evaluate_order(header, items, customers, addresses, master_data_complete=True) == []
    assert (header, items, customers, addresses) == before


def test_duplicate_position_is_different_from_duplicate_source_key():
    header, items, customers, addresses = packet()
    items[1]["SALESDOCUMENTITEM"] = items[0]["SALESDOCUMENTITEM"]
    assert codes(evaluate_order(header, items, customers, addresses, master_data_complete=True)) == {"duplicate_item_position"}
    items[1]["SALESDOCUMENTITEM"] = "000020"
    items[1]["ID"] = items[0]["ID"]
    assert codes(evaluate_order(header, items, customers, addresses, master_data_complete=True)) == {"duplicate_item_key"}


def test_master_absence_is_not_concluded_from_partial_context():
    header, items, _, addresses = packet()
    assert not codes(evaluate_order(header, items, {}, addresses))
    assert codes(evaluate_order(header, items, {}, addresses, master_data_complete=True)) == {"unresolved_customer_reference"}
    with pytest.raises(ValueError, match="Complete master"):
        evaluate_order(header, items, {}, None, master_data_complete=True)


def test_address_and_customer_breakages_remain_distinct_and_json_safe():
    header, items, customers, addresses = packet()
    customers[7] = 999
    findings = evaluate_order(header, items, customers, addresses, master_data_complete=True)
    assert codes(findings) == {"unresolved_address_reference"}
    assert findings[0]["observed"]["reference_count"] == 2
    json.dumps(findings, allow_nan=False)


def test_empty_order_and_optional_negative_party_are_not_hard_violations():
    header, items, customers, addresses = packet()
    items[0]["SOLDTOPARTY"] = -1
    items[1]["SHIPTOPARTY"] = None
    assert not codes(evaluate_order(header, items, customers, addresses, master_data_complete=True))
    findings = evaluate_order(header, [], customers, addresses, master_data_complete=True)
    assert findings[0]["evidence_status"] == "review_signal"


def test_201st_line_is_checked_and_evidence_is_bounded():
    header, base, customers, addresses = packet()
    rows = [{**base[0], "ID": i, "SALESDOCUMENTITEM": f"{i*10:06d}"} for i in range(201)]
    rows[-1]["SHIPTOPARTY"] = 987654
    assert codes(evaluate_order(header, rows, customers, addresses, master_data_complete=True)) == {"unresolved_customer_reference"}
    for row in rows:
        row["SHIPTOPARTY"] = 987654
    finding = evaluate_order(header, rows, customers, addresses, master_data_complete=True)[0]
    assert finding["observed"]["reference_count"] == 201
    assert len(finding["source_event_ids"]) == 20 and finding["observed"]["evidence_refs_truncated"]


def test_unrelated_record_and_missing_link_are_distinct_from_unknown_customer():
    header, items, customers, addresses = packet()
    items[0]["SALESDOCUMENT"] = 13
    items[1]["SALESDOCUMENT"] = None
    assert codes(evaluate_order(header, items, customers, addresses, master_data_complete=True)) == {"wrong_header_reference", "missing_header_reference"}


def test_key_renaming_and_line_permutation_do_not_change_constraint_results():
    header, items, customers, addresses = packet()
    items[0]["ID"] = items[1]["ID"]
    original = codes(evaluate_order(header, items, customers, addresses, master_data_complete=True))
    header["SALESDOCUMENT"] = 800001
    for row in items:
        row["SALESDOCUMENT"] = 800001
        row["ID"] += 4000000
    assert codes(evaluate_order(header, list(reversed(items)), customers, addresses, master_data_complete=True)) == original
