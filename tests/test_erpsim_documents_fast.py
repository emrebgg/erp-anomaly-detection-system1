from pathlib import Path
import time

import joblib
import numpy as np
import pandas as pd
import pytest

from erp_benchmark.pipeline import load_run
from erpsim_context.documents import document_inputs as reference_document_inputs
from erpsim_context.documents_fast import document_inputs as fast_document_inputs
from erpsim_context.features import CATEGORICAL, NUMERIC


def _random_inputs(seed=90210, rows=24_000, documents=4_000):
    rng = np.random.default_rng(seed)
    source = pd.DataFrame({
        "document_id": rng.integers(0, documents, size=rows).astype(str),
        "is_fraud": rng.integers(0, 2, size=rows).astype(bool),
        "Label": rng.choice(["Fraud", "NonFraud"], size=rows),
    })
    values = {}
    for name in CATEGORICAL:
        # The frozen transformer emits categorical missingness as a string
        # sentinel; reproduce that input contract rather than raw pandas NA.
        values[name] = rng.choice(["A", "B", "C", "__missing__"], size=rows,
                                  p=[.3, .3, .2, .2])
    for name in NUMERIC:
        col = rng.normal(size=rows)
        col[rng.random(rows) < .08] = np.nan
        values[name] = col
    # Duplicate source indices exercise the positional row/document alignment
    # contract used by both implementations.
    index = np.arange(rows) % 113
    return source.set_axis(index), pd.DataFrame(values, index=index)


def test_fast_aggregation_matches_reference_on_random_duplicate_indices():
    source, rows = _random_inputs()
    expected = reference_document_inputs(source, rows)
    actual = fast_document_inputs(source, rows)
    pd.testing.assert_frame_equal(actual, expected, check_exact=True)
    assert actual.columns.equals(expected.columns)
    assert actual.index.equals(expected.index)


def test_fast_aggregation_matches_reference_on_development_runs_and_reports_runtime(capsys):
    root = Path(__file__).resolve().parents[1]
    artifact = root / "outputs/erpsim_context_v1_utf8/fold_0_features.joblib"
    raw = root / "data/erpsim/raw/erp_fraud_data.zip"
    if not artifact.is_file() or not raw.is_file():
        pytest.skip("Local pinned ERPsim development source and fitted fold transformer are unavailable")

    # Only the three prespecified development runs are loaded. The transformer
    # is already fitted; this benchmark performs no fitting or model selection.
    frames = [load_run(root / "data/erpsim/raw", name)[0]
              for name in ("normal_2", "fraud_1", "fraud_2")]
    source = pd.concat(frames, ignore_index=True)
    transformer = joblib.load(artifact)
    row_features = transformer.transform(source)

    start = time.perf_counter()
    expected = reference_document_inputs(source, row_features)
    reference_seconds = time.perf_counter() - start
    start = time.perf_counter()
    actual = fast_document_inputs(source, row_features)
    fast_seconds = time.perf_counter() - start
    pd.testing.assert_frame_equal(actual, expected, check_exact=True)
    print(f"ERPsim development aggregation parity: rows={len(source)}, documents={len(actual)}, "
          f"reference={reference_seconds:.3f}s, fast={fast_seconds:.3f}s, "
          f"speedup={reference_seconds / fast_seconds:.2f}x")
    output = capsys.readouterr().out
    print(output, end="")
    assert "ERPsim development aggregation parity" in output
    assert fast_seconds < reference_seconds, output
