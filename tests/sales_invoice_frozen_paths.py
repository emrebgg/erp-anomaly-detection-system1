"""Let the frozen sales-invoice verifiers follow a local ``outputs`` link.

``sales_invoices/integrity*.py`` are hash-bound by the frozen v1/v2/v3
manifests and freeze records, so they cannot be edited without invalidating the
evidence. Their ``inside`` check resolves paths and rejects anything that ends
up outside the checkout, which also rejects a Windows junction such as
``outputs -> D:\\tez_data\\output``. Tests that verify the frozen bundles use
this helper: when ``outputs`` is such a link, ``inside`` additionally accepts
paths under the link target. Absolute paths, drive letters and ``..`` segments
are still rejected, and nothing changes when ``outputs`` is an ordinary folder.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

from sales_invoices import integrity, integrity_v2, integrity_v3

MODULES = (integrity, integrity_v2, integrity_v3)


def linked_outputs(root: Path) -> Path | None:
    """Return the real target of ``root/outputs`` when it lives outside ``root``."""
    outputs = Path(root) / "outputs"
    if not outputs.exists():
        return None
    target = outputs.resolve()
    return None if target.is_relative_to(Path(root).resolve()) else target


def make_inside(extra_bases: tuple[Path, ...]):
    def inside(root: Path, relative: str) -> Path:
        text = str(relative).replace("\\", "/")
        pure = PurePosixPath(text)
        if (not text or pure.is_absolute() or PureWindowsPath(text).drive
                or PureWindowsPath(text).is_absolute() or ".." in pure.parts):
            raise ValueError("Invoice artifact path escapes its root")
        candidate = (Path(root) / pure).resolve()
        bases = (Path(root).resolve(), *extra_bases)
        if not any(candidate.is_relative_to(base) for base in bases):
            raise ValueError("Invoice artifact path escapes its root")
        return candidate
    return inside


@contextmanager
def follow_outputs_link(root: Path):
    target = linked_outputs(root)
    if target is None:
        yield
        return
    with pytest.MonkeyPatch.context() as patch:
        for module in MODULES:
            patch.setattr(module, "inside", make_inside((target,)))
        yield
