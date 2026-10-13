"""Provision the pinned, public TabICL checkpoint; no ERP data is uploaded."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import requests
from anomaly_recognition.integrity import sha256

REPO = "jingang/TabICL"
REVISION = "4dcd344ece2c00be9e831fdd35bed57b5ad83e19"
FILE = "tabicl-classifier-v2-20260212.ckpt"
SHA = "bdc7dbd5e4ff21f8f0456fcf90c6b7cdf72dbea960f2d05b19bec19f9b3d4ed0"
SIZE = 110368038


def prepare(root):
    metadata_path = root / "docs/benchmarks/erpsim_context_v1/checkpoint_source.json"
    metadata = json.loads(metadata_path.read_text())
    if (metadata["repo"] != REPO or metadata["revision"] != REVISION
            or metadata["file"]["rfilename"] != FILE or metadata["file"]["lfs"]["sha256"] != SHA):
        raise ValueError("Checkpoint source metadata differs from the pinned release")
    target = root / "data/erpsim/checkpoints" / FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if sha256(target) != SHA or target.stat().st_size != SIZE:
            raise ValueError("Existing checkpoint differs; preserve it for inspection")
    else:
        partial = target.with_suffix(".part")
        if partial.exists():
            raise ValueError("An incomplete checkpoint exists; inspect it before retrying")
        with requests.get(f"https://huggingface.co/{REPO}/resolve/{REVISION}/{FILE}", stream=True, timeout=(15, 60)) as response:
            response.raise_for_status()
            count = 0
            with partial.open("wb") as stream:
                for chunk in response.iter_content(1024 * 1024):
                    count += len(chunk)
                    if count > SIZE:
                        raise ValueError("Checkpoint download exceeds published size")
                    stream.write(chunk)
            if count != SIZE or sha256(partial) != SHA:
                raise ValueError("Downloaded checkpoint differs from published SHA256/size")
        partial.replace(target)
    source = target.parent / "source_metadata.json"
    if source.exists() and source.read_bytes() != metadata_path.read_bytes():
        raise ValueError("Existing checkpoint metadata differs")
    if not source.exists():
        source.write_bytes(metadata_path.read_bytes())
    print(f"Verified local checkpoint: {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    prepare(args.root.resolve())
