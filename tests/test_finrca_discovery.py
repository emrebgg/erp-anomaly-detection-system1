import csv
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from finrca_discovery.enumerate import enumerate_roots


def _write_table(path: Path, column: str, values) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([column, "unused_extra_column"])
        for value in values:
            writer.writerow([value, "ignored"])


def _build_complete(
    directory: Path,
    *,
    invoices=("INV-2", "INV-1"),
    payments=("PAY-2", "PAY-1"),
    banks=("BANK-1",),
    journals=("GL-2", "GL-1", "GL-1", "GL-1"),
) -> None:
    _write_table(directory / "invoices.csv", "invoice_id", invoices)
    _write_table(directory / "payments.csv", "payment_id", payments)
    _write_table(directory / "bank_transactions.csv", "bank_transaction_id", banks)
    _write_table(directory / "gl_entries.csv", "journal_id", journals)


def _root(entity_type: str, entity_id: str) -> dict:
    return {
        "case_id": json.dumps(
            [entity_type, entity_id], ensure_ascii=False, separators=(",", ":")
        ),
        "primary_entity_type": entity_type,
        "primary_entity_id": entity_id,
    }


def test_enumerate_roots_returns_sorted_unique_roots(tmp_path):
    _build_complete(tmp_path)

    roots = enumerate_roots(tmp_path)

    assert roots == [
        _root("bank_transaction", "BANK-1"),
        _root("gl_journal", "GL-1"),
        _root("gl_journal", "GL-2"),
        _root("invoice", "INV-1"),
        _root("invoice", "INV-2"),
        _root("payment", "PAY-1"),
        _root("payment", "PAY-2"),
    ]
    assert roots[0]["case_id"] == '["bank_transaction","BANK-1"]'
    assert all(
        set(root) == {"case_id", "primary_entity_type", "primary_entity_id"}
        for root in roots
    )
    assert len({root["case_id"] for root in roots}) == len(roots)


def test_result_is_independent_of_source_row_order(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()

    _build_complete(
        first,
        invoices=("INV-1", "INV-2"),
        payments=("PAY-1", "PAY-2"),
        banks=("BANK-1", "BANK-2"),
        journals=("GL-1", "GL-2"),
    )
    _build_complete(
        second,
        invoices=("INV-2", "INV-1"),
        payments=("PAY-2", "PAY-1"),
        banks=("BANK-2", "BANK-1"),
        journals=("GL-2", "GL-1", "GL-1"),
    )

    assert enumerate_roots(first) == enumerate_roots(second)


def test_repeated_gl_journal_ids_collapse_to_one_root(tmp_path):
    _build_complete(tmp_path, journals=("GL-1", "GL-1", "GL-2", "GL-1"))

    roots = enumerate_roots(tmp_path)
    journal_roots = [
        root for root in roots if root["primary_entity_type"] == "gl_journal"
    ]

    assert [root["primary_entity_id"] for root in journal_roots] == ["GL-1", "GL-2"]


@pytest.mark.parametrize(
    ("filename", "column", "duplicate_id"),
    [
        ("invoices.csv", "invoice_id", "INV-1"),
        ("payments.csv", "payment_id", "PAY-1"),
        ("bank_transactions.csv", "bank_transaction_id", "BANK-1"),
    ],
)
def test_duplicate_primary_keys_are_rejected(
    tmp_path, filename, column, duplicate_id
):
    _build_complete(tmp_path)
    _write_table(tmp_path / filename, column, [duplicate_id, duplicate_id])

    with pytest.raises(ValueError) as excinfo:
        enumerate_roots(tmp_path)

    assert "duplicate primary key" in str(excinfo.value)


@pytest.mark.parametrize(
    ("filename", "column"),
    [
        ("invoices.csv", "invoice_id"),
        ("payments.csv", "payment_id"),
        ("bank_transactions.csv", "bank_transaction_id"),
        ("gl_entries.csv", "journal_id"),
    ],
)
def test_blank_primary_keys_are_rejected(tmp_path, filename, column):
    _build_complete(tmp_path)
    _write_table(tmp_path / filename, column, ["VALID", "   "])

    with pytest.raises(ValueError) as excinfo:
        enumerate_roots(tmp_path)

    assert "blank" in str(excinfo.value)


@pytest.mark.parametrize(
    "filename",
    [
        "invoices.csv",
        "payments.csv",
        "bank_transactions.csv",
        "gl_entries.csv",
    ],
)
def test_missing_required_file_is_rejected(tmp_path, filename):
    _build_complete(tmp_path)
    (tmp_path / filename).unlink()

    with pytest.raises(FileNotFoundError) as excinfo:
        enumerate_roots(tmp_path)

    assert filename in str(excinfo.value)


@pytest.mark.parametrize(
    ("filename", "wrong_column", "required_column"),
    [
        ("invoices.csv", "invoice", "invoice_id"),
        ("payments.csv", "payment", "payment_id"),
        ("bank_transactions.csv", "bank_transaction", "bank_transaction_id"),
        ("gl_entries.csv", "journal", "journal_id"),
    ],
)
def test_missing_required_column_is_rejected(
    tmp_path, filename, wrong_column, required_column
):
    _build_complete(tmp_path)
    _write_table(tmp_path / filename, wrong_column, ["X"])

    with pytest.raises(ValueError) as excinfo:
        enumerate_roots(tmp_path)

    assert required_column in str(excinfo.value)


def test_an_empty_table_with_a_valid_header_is_allowed(tmp_path):
    _build_complete(tmp_path, invoices=())

    roots = enumerate_roots(tmp_path)

    assert {root["primary_entity_type"] for root in roots} == {
        "payment",
        "bank_transaction",
        "gl_journal",
    }


def test_all_four_empty_tables_are_rejected(tmp_path):
    _build_complete(tmp_path, invoices=(), payments=(), banks=(), journals=())

    with pytest.raises(ValueError) as excinfo:
        enumerate_roots(tmp_path)

    assert "no entity roots" in str(excinfo.value)


FORBIDDEN_FILENAMES = (
    "routes.csv",
    "cases.csv",
    "cases.json",
    "labels.csv",
    "labels.json",
    "auditlog.csv",
    "auditlog.json",
    "clean.csv",
    "clean.json",
    "answers.csv",
    "answers.json",
)


def test_forbidden_files_are_not_opened(tmp_path):
    _build_complete(tmp_path)
    poison = b"\xff\xfe\x00\x00this is not valid utf-8"
    for filename in FORBIDDEN_FILENAMES:
        (tmp_path / filename).write_bytes(poison)

    roots = enumerate_roots(tmp_path)

    assert [root["primary_entity_id"] for root in roots] == [
        "BANK-1",
        "GL-1",
        "GL-2",
        "INV-1",
        "INV-2",
        "PAY-1",
        "PAY-2",
    ]


def test_forbidden_tables_cannot_contribute_roots(tmp_path):
    _build_complete(tmp_path)
    (tmp_path / "routes.csv").write_text(
        "invoice_id\nGHOST-INVOICE\n", encoding="utf-8"
    )
    (tmp_path / "cases.csv").write_text(
        "payment_id\nGHOST-PAYMENT\n", encoding="utf-8"
    )
    (tmp_path / "answers.csv").write_text(
        "bank_transaction_id\nGHOST-BANK\n", encoding="utf-8"
    )

    ids = {root["primary_entity_id"] for root in enumerate_roots(tmp_path)}

    assert not ids.intersection(
        {"GHOST-INVOICE", "GHOST-PAYMENT", "GHOST-BANK"}
    )


def test_case_ids_are_deterministic_and_collision_free(tmp_path):
    _build_complete(
        tmp_path,
        invoices=("x", "x:y"),
        payments=("y",),
        banks=(),
        journals=(),
    )

    roots = enumerate_roots(tmp_path)
    case_ids = {
        (root["primary_entity_type"], root["primary_entity_id"]): root["case_id"]
        for root in roots
    }

    assert case_ids[("invoice", "x")] == '["invoice","x"]'
    assert case_ids[("invoice", "x:y")] == '["invoice","x:y"]'
    assert case_ids[("payment", "y")] == '["payment","y"]'
    assert len(set(case_ids.values())) == len(case_ids)
