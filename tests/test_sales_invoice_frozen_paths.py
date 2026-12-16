"""Regression: frozen sales-invoice bundles behind an ``outputs`` junction (D:\\tez_data\\output)."""
from __future__ import annotations

from pathlib import Path

import pytest

from sales_invoices import integrity, integrity_v2, integrity_v3
from tests.sales_invoice_frozen_paths import follow_outputs_link, linked_outputs
from tests.test_sales_invoice_integrity_v2 import fixture_run


def _linked_checkout(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    root = tmp_path / "repo"
    external = tmp_path / "other_drive"
    root.mkdir()
    fixture_run(external, monkeypatch)
    for relative in integrity_v2.CODE:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# fixed source\n")
    try:
        (root / "outputs").symlink_to(external / "outputs", target_is_directory=True)
    except OSError:
        pytest.skip("directory links are not available on this machine")
    return root, external / "outputs"


def test_frozen_verifier_rejects_outputs_link_without_helper(tmp_path, monkeypatch):
    root, _ = _linked_checkout(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="escapes its root"):
        integrity_v2.verify_run(root, root / "outputs" / "sales_invoices_v2")


def test_helper_lets_frozen_verifier_follow_outputs_link(tmp_path, monkeypatch):
    root, target = _linked_checkout(tmp_path, monkeypatch)
    assert linked_outputs(root) == target.resolve()
    with follow_outputs_link(root):
        manifest = integrity_v2.verify_run(root, root / "outputs" / "sales_invoices_v2")
    assert manifest["parent"]["path"] == "outputs/sales_invoices_v1"
    original = integrity_v2.inside
    assert all(module.inside is original for module in (integrity, integrity_v2, integrity_v3))


@pytest.mark.parametrize("relative", [
    "/etc/passwd", "C:/x", "D:\\tez_data\\output\\x", "\\\\server\\share\\x",
    "outputs/../../outside", "outputs\\..\\..\\outside", "",
])
def test_helper_still_rejects_escaping_paths(tmp_path, monkeypatch, relative):
    root, _ = _linked_checkout(tmp_path, monkeypatch)
    with follow_outputs_link(root):
        with pytest.raises(ValueError, match="escapes its root"):
            integrity.inside(root, relative)


def test_helper_is_a_no_op_for_an_ordinary_outputs_folder(tmp_path):
    (tmp_path / "outputs").mkdir()
    before = integrity.inside
    with follow_outputs_link(tmp_path):
        assert integrity.inside is before
    assert linked_outputs(tmp_path) is None
