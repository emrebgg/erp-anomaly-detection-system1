"""Discover the unique entity roots represented by a FinRCA raw directory.

``enumerate_roots`` deliberately reads only the four primary-entity tables:

* ``invoices.csv`` -> ``invoice_id``
* ``payments.csv`` -> ``payment_id``
* ``bank_transactions.csv`` -> ``bank_transaction_id``
* ``gl_entries.csv`` -> ``journal_id``

Routes, cases, labels, audit logs, cleaning artefacts, and answers are never
consulted.  Invoice, payment, and bank transaction primary keys must be present
and unique.  General-ledger journal identifiers may repeat (one journal can
have several entries); repeats are collapsed, while blank values are still
rejected.  A directory whose four tables contain no roots at all is rejected.

The returned roots are sorted by ``(primary_entity_type, primary_entity_id)``,
which makes the result independent of the row order in the source files.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Union

PathLike = Union[str, Path]

# (entity type, file name, primary-key column)
_TABLES = (
    ("invoice", "invoices.csv", "invoice_id"),
    ("payment", "payments.csv", "payment_id"),
    ("bank_transaction", "bank_transactions.csv", "bank_transaction_id"),
    ("gl_journal", "gl_entries.csv", "journal_id"),
)

# A journal can appear on several GL entries, so repeats are legitimate here.
_DUPLICATE_ALLOWED = frozenset({"gl_journal"})


def _encode_case_id(entity_type: str, entity_id: str) -> str:
    """Return a deterministic, collision-free encoding of ``[type, id]``."""
    return json.dumps(
        [entity_type, entity_id],
        ensure_ascii=False,
        separators=(",", ":"),
    )


def _read_ids(path: Path, column: str) -> list[str]:
    """Read one primary-key column from ``path`` using :class:`csv.DictReader`."""
    try:
        handle = path.open("r", encoding="utf-8-sig", newline="")
    except FileNotFoundError:
        raise FileNotFoundError(f"required table not found: {path}") from None

    with handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or column not in reader.fieldnames:
            raise ValueError(f"{path} is missing required column {column!r}")

        ids: list[str] = []
        for row in reader:
            value = row.get(column)
            if value is None or not value.strip():
                raise ValueError(f"{path} contains a blank {column!r} value")
            ids.append(value.strip())
        return ids


def enumerate_roots(directory: PathLike) -> list[dict[str, str]]:
    """Enumerate the unique roots in ``directory`` as discovery-ready records.

    Each record has exactly ``case_id``, ``primary_entity_type``, and
    ``primary_entity_id`` keys.  ``case_id`` is the compact JSON encoding of
    ``[primary_entity_type, primary_entity_id]``.
    """
    base = Path(directory)
    roots: dict[tuple[str, str], dict[str, str]] = {}

    for entity_type, filename, column in _TABLES:
        path = base / filename
        ids = _read_ids(path, column)

        if entity_type in _DUPLICATE_ALLOWED:
            unique_ids = set(ids)
        else:
            seen: set[str] = set()
            for entity_id in ids:
                if entity_id in seen:
                    raise ValueError(
                        f"duplicate primary key {entity_id!r} in {path}"
                    )
                seen.add(entity_id)
            unique_ids = seen

        for entity_id in unique_ids:
            roots[(entity_type, entity_id)] = {
                "case_id": _encode_case_id(entity_type, entity_id),
                "primary_entity_type": entity_type,
                "primary_entity_id": entity_id,
            }

    if not roots:
        raise ValueError(f"no entity roots found in {base}")

    return [roots[key] for key in sorted(roots)]
