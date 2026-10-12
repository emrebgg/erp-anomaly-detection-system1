"""Typed violations of released sales-record constraints, without fraud inference.

No learned rank, category frequency, amount, timestamp or anonymized ID magnitude
is used as a violation criterion. Callers must provide the COMPLETE order and
declare complete master-key context before an unresolved FK can be concluded.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
import math

VERSION = "salt_record_constraints_v1"
PARTIES = ("SOLDTOPARTY", "SHIPTOPARTY", "BILLTOPARTY", "PAYERPARTY")
RULE_CATALOG = [
    dict(code="missing_document_key", title="Sipariş anahtarı eksik", severity="high"),
    dict(code="missing_item_key", title="Kalem anahtarı eksik", severity="high"),
    dict(code="duplicate_item_key", title="Tekrarlanan kalem anahtarı", severity="high"),
    dict(code="duplicate_item_position", title="Siparişte tekrarlanan kalem numarası", severity="high"),
    dict(code="missing_header_reference", title="Kalemin sipariş bağlantısı eksik", severity="high"),
    dict(code="wrong_header_reference", title="Kalem farklı siparişe bağlı", severity="high"),
    dict(code="unresolved_customer_reference", title="Müşteri ana kaydı bulunamıyor", severity="medium"),
    dict(code="unresolved_address_reference", title="Müşteri adres kaydı bulunamıyor", severity="medium"),
    dict(code="no_items_in_complete_packet", title="Tam sipariş paketinde kalem yok", severity="medium"),
]
_CATALOG = {row["code"]: row for row in RULE_CATALOG}


def _key(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    return text if text else None


def _present_fk(value):
    key = _key(value)
    if key is None:
        return False
    try:
        return float(key) >= 0
    except ValueError:
        return True


def _finding(code, observed, expected, explanation, refs=(), status="observed_deviation", limitations=()):
    refs = sorted({str(value) for value in refs})
    return {
        **_CATALOG[code], "evidence_status": status, "explanation": explanation,
        "source_event_ids": refs[:20], "observed": {**observed, "evidence_ref_count": len(refs),
                                                       "evidence_refs_truncated": len(refs) > 20},
        "expected": expected,
        "limitations": ["Kayıt tutarlılığı bulgusu; mükerrer fatura, hile veya mevzuat ihlali hükmü değildir.", *limitations],
    }


def evaluate_order(header: dict, items: list[dict], customers=None, addresses=None,
                   *, master_data_complete: bool = False) -> list[dict]:
    """Evaluate a COMPLETE packet; context coverage is caller's responsibility.

    Master dictionaries may be compact customer->address mappings and address
    key sets. Missing/negative optional FK sentinels are not inferred violations.
    A clean return only means the listed source constraints were not violated.
    """
    if master_data_complete and (customers is None or addresses is None):
        raise ValueError("Complete master context requires customer and address keys")
    document = _key(header.get("SALESDOCUMENT"))
    findings = []
    if document is None:
        findings.append(_finding("missing_document_key", {"SALESDOCUMENT": None},
                                 {"SALESDOCUMENT": "present primary key"},
                                 "Kaynak sipariş satırının birincil anahtarı yok."))
    refs = [f"item:{_key(row.get('ID')) or 'missing'}:row:{index}" for index, row in enumerate(items)]
    absent = [index for index, row in enumerate(items) if _key(row.get("ID")) is None]
    if absent:
        findings.append(_finding("missing_item_key", {"item_count": len(absent)}, {"ID": "present primary key"},
                                 "Kalem satırlarında kaynak birincil anahtar eksik.", [refs[i] for i in absent]))
    ids = Counter(_key(row.get("ID")) for row in items if _key(row.get("ID")) is not None)
    repeated = {key: count for key, count in ids.items() if count > 1}
    if repeated:
        findings.append(_finding("duplicate_item_key", {"duplicate_key_counts": repeated}, {"ID": "unique within release"},
                                 "Aynı kaynak kalem anahtarı birden fazla satırda görünüyor.",
                                 [refs[i] for i, row in enumerate(items) if _key(row.get("ID")) in repeated]))
    positions = Counter(_key(row.get("SALESDOCUMENTITEM")) for row in items
                        if _key(row.get("SALESDOCUMENTITEM")) is not None and _key(row.get("SALESDOCUMENT")) == document)
    repeated_positions = {key: count for key, count in positions.items() if count > 1}
    if repeated_positions:
        findings.append(_finding("duplicate_item_position", {"duplicate_position_counts": repeated_positions},
                                 {"SALESDOCUMENTITEM": "unique position in the same order"},
                                 "Aynı siparişin aynı kalem numarası birden fazla kaynak satırında görünüyor.",
                                 [refs[i] for i, row in enumerate(items) if _key(row.get("SALESDOCUMENTITEM")) in repeated_positions],
                                 limitations=["Tekrarlanan ürün veya farklı teslimat alıcısı bu koşulu oluşturmaz."]))
    absent_headers = [i for i, row in enumerate(items) if _key(row.get("SALESDOCUMENT")) is None]
    if absent_headers:
        findings.append(_finding("missing_header_reference", {"item_count": len(absent_headers)},
                                 {"SALESDOCUMENT": "present header reference"},
                                 "Kalem satırı hiçbir sipariş başlığına referans vermiyor.", [refs[i] for i in absent_headers]))
    mismatches = [i for i, row in enumerate(items) if document is not None and _key(row.get("SALESDOCUMENT")) is not None
                  and _key(row.get("SALESDOCUMENT")) != document]
    if mismatches:
        findings.append(_finding("wrong_header_reference", {"item_count": len(mismatches),
                                                            "referenced_documents": sorted({_key(items[i]["SALESDOCUMENT"]) for i in mismatches})},
                                 {"SALESDOCUMENT": document},
                                 "Bu sipariş paketindeki kalemler farklı bir başlığa bağlı.", [refs[i] for i in mismatches],
                                 limitations=["Eksiksiz tek sipariş paketi sözleşmesine dayanır; başka siparişlerden oluşan toplu dosya bu API'ye verilmez."]))
    if master_data_complete:
        if isinstance(customers, Mapping):
            customer_map = {_key(key): value.get("ADDRESSID") if isinstance(value, Mapping) else value
                            for key, value in customers.items()}
        else:
            customer_map = {_key(row.get("CUSTOMER")): row.get("ADDRESSID") for row in customers}
        address_keys = {_key(row.get("ADDRESSID") if isinstance(row, Mapping) else row) for row in addresses}
        unresolved = []
        bad_addresses = []
        for index, row in enumerate(items):
            for role in PARTIES:
                value = row.get(role)
                if not _present_fk(value):
                    continue
                party = _key(value)
                if party not in customer_map:
                    unresolved.append({"row": index, "role": role, "customer": party})
                elif _present_fk(customer_map[party]) and _key(customer_map[party]) not in address_keys:
                    bad_addresses.append({"row": index, "role": role, "customer": party,
                                          "address": _key(customer_map[party])})
        if unresolved:
            findings.append(_finding("unresolved_customer_reference", {"reference_count": len(unresolved), "references": unresolved[:20]},
                                     {"party_reference": "resolves in complete released customer key set"},
                                     "Kalemlerdeki müşteri referansı doğrulanmış ana kayıtlarda bulunamadı.",
                                     [refs[row["row"]] for row in unresolved]))
        if bad_addresses:
            findings.append(_finding("unresolved_address_reference", {"reference_count": len(bad_addresses), "references": bad_addresses[:20]},
                                     {"ADDRESSID": "resolves in complete released address key set"},
                                     "Müşteri var, fakat referans verdiği adres ana kayıtlarda bulunamadı.",
                                     [refs[row["row"]] for row in bad_addresses]))
    if not items:
        findings.append(_finding("no_items_in_complete_packet", {"items": 0}, {"items": "source order lines if available"},
                                 "Eksiksiz olarak sunulan pakette kalem yok; kaynak kapsamı ve sipariş durumu incelenmeli.",
                                 status="review_signal", limitations=["Taslak veya dışa aktarım kapsamı bilinmeden ticari ihlal denemez."]))
    return findings
