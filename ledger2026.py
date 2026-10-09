"""Run the pinned DIB General Ledger synthetic anomaly benchmark."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ledger_benchmark import download_dataset, run_benchmark

ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ROOT / "outputs" / "ledger2026"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--data", type=Path, default=None,
                        help="Use an existing verified dataset CSV instead of the cached/default path")
    parser.add_argument("--no-download", action="store_true",
                        help="Fail if the pinned data file is absent")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.data is None:
        manifest = download_dataset(args.output, allow_download=not args.no_download)
        data_path = args.output / manifest["file"]
    else:
        data_path = args.data.resolve()
        manifest = download_dataset(args.output, allow_download=False, source_path=data_path)
    (args.output / "dataset_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    report = run_benchmark(data_path, args.output)
    print(json.dumps({"selected_model": report["selected_model"],
                      "test_metrics": report["metrics"][report["selected_model"]],
                      "artifacts": str(args.output.resolve())}, indent=2))


if __name__ == "__main__":
    main()
