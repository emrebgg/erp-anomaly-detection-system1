"""CLI compatibility for verified historical models saved by ``python -m``.

The original broad algorithm/freeze remains unchanged. Its first incomplete
attempt is preserved; the completed attempt uses a separate output directory.
Only legacy class lookup is adapted, without changing model bytes or thresholds.
"""
from __future__ import annotations

import argparse
import json
import sys
from contextlib import contextmanager
from pathlib import Path

from .broad_pipeline import run
from .sequence import TransitionSurprisal, CohortResidual


@contextmanager
def legacy_entrypoint_classes():
    module = sys.modules["__main__"]
    sentinel = object()
    saved = {}
    for cls in (TransitionSurprisal, CohortResidual):
        saved[cls.__name__] = getattr(module, cls.__name__, sentinel)
        setattr(module, cls.__name__, cls)
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is sentinel:
                delattr(module, name)
            else:
                setattr(module, name, value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with legacy_entrypoint_classes():
        report = run(args.root, args.output or args.root / "outputs/bpi_broad_v2")
    print(json.dumps({key: report[key] for key in ("analysis_id", "local_candidates", "combined_candidates", "per_family")}, indent=2))


if __name__ == "__main__":
    main()
