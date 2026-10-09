"""Leakage-aware experiments for the DIB General Ledger dataset."""

from .core import (  # noqa: F401
    DATASET_ID,
    build_features,
    download_dataset,
    load_bundle,
    load_dataset,
    run_benchmark,
    score_batch,
)
