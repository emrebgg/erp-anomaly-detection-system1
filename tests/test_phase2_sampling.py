import numpy as np
import pandas as pd
import pytest

from research_phase2.sampling import stratified_sample, summarize_annotations

SAMPLE_COLUMNS = [
    "case_id",
    "entity_type",
    "score",
    "stratum",
    "N_h",
    "n_h",
    "inclusion_probability",
    "sampling_weight",
    "annotation",
]


def _toy_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "case_id": [
                "a1",
                "a2",
                "a3",
                "a4",
                "a5",
                "a6",
                "b1",
                "b2",
                "b3",
                "b4",
                "b5",
                "c1",
                "c2",
            ],
            "entity_type": [
                "alpha",
                "alpha",
                "alpha",
                "alpha",
                "alpha",
                "alpha",
                "beta",
                "beta",
                "beta",
                "beta",
                "beta",
                "gamma",
                "gamma",
            ],
            "score": [
                0.05,
                0.15,
                0.35,
                0.85,
                0.95,
                0.99,
                0.10,
                0.20,
                0.30,
                0.40,
                0.80,
                0.01,
                0.50,
            ],
        }
    )


def test_unequal_strata_sampling_weights_and_precision_denominator():
    frame = _toy_frame()
    sample = stratified_sample(frame, n_per_stratum=2, threshold=0.8, seed=11)

    assert list(sample.columns) == SAMPLE_COLUMNS
    assert sample["annotation"].isna().all()
    assert sample["case_id"].is_unique

    counts = sample.groupby("stratum").agg(
        sampled=("case_id", "size"),
        N_h=("N_h", "first"),
        n_h=("n_h", "first"),
    )
    expected = {
        "alpha|alarm=0": (3, 2),
        "alpha|alarm=1": (3, 2),
        "beta|alarm=0": (4, 2),
        "beta|alarm=1": (1, 1),
        "gamma|alarm=0": (2, 2),
    }
    assert set(counts.index) == set(expected)
    for stratum, (N_h, n_h) in expected.items():
        assert counts.loc[stratum, "N_h"] == N_h
        assert counts.loc[stratum, "n_h"] == n_h
        assert counts.loc[stratum, "sampled"] == n_h

    assert np.allclose(
        sample["inclusion_probability"], sample["n_h"] / sample["N_h"]
    )
    assert np.allclose(
        sample["sampling_weight"], sample["N_h"] / sample["n_h"]
    )
    census_rows = sample["N_h"] == sample["n_h"]
    assert sample.loc[census_rows, "sampling_weight"].eq(1.0).all()

    labels = {
        "a1": 0,
        "a2": 0,
        "a3": 1,
        "a4": 1,
        "a5": 0,
        "a6": 1,
        "b1": 0,
        "b2": 1,
        "b3": 0,
        "b4": 1,
        "b5": 1,
        "c1": 0,
        "c2": 1,
    }
    sample["annotation"] = sample["case_id"].map(labels).astype(int)
    summary = summarize_annotations(sample)

    weights = sample["sampling_weight"].to_numpy(dtype=float)
    annotations = sample["annotation"].to_numpy(dtype=float)
    alarm_rows = sample["stratum"].str.endswith("|alarm=1").to_numpy()
    expected_positives = float(np.sum(weights * annotations))
    expected_alarm_positives = float(
        np.sum(weights[alarm_rows] * annotations[alarm_rows])
    )

    assert summary["sampled_count"] == len(sample)
    assert summary["population_count"] == len(frame) == 13
    # Alarm strata are alpha|alarm=1 (N=3) and beta|alarm=1 (N=1).
    # The sampled alarm-row count is only 3, so this checks the population-N
    # denominator rather than a count of sampled alarms.
    assert summary["alarm_population_count"] == 4
    assert summary["estimated_positives"] == pytest.approx(expected_positives)
    assert summary["estimated_alarm_positives"] == pytest.approx(
        expected_alarm_positives
    )
    assert summary["precision"] == pytest.approx(
        expected_alarm_positives / 4
    )
    assert summary["recall"] == pytest.approx(
        expected_alarm_positives / expected_positives
    )

    no_alarms = stratified_sample(frame, n_per_stratum=2, threshold=1.0, seed=11)
    assert not no_alarms["stratum"].str.endswith("|alarm=1").any()
    no_alarms["annotation"] = 0
    no_alarm_summary = summarize_annotations(no_alarms)
    assert no_alarm_summary["precision"] is None
    assert no_alarm_summary["recall"] is None

    empty = stratified_sample(frame.iloc[0:0], n_per_stratum=2, threshold=0.8, seed=11)
    assert empty.empty
    assert list(empty.columns) == SAMPLE_COLUMNS
    empty_summary = summarize_annotations(empty)
    assert empty_summary["population_count"] == 0
    assert empty_summary["precision"] is None


def test_sampling_is_deterministic_given_seed():
    frame = _toy_frame()
    first = stratified_sample(frame, n_per_stratum=2, threshold=0.8, seed=2024)
    second = stratified_sample(frame, n_per_stratum=2, threshold=0.8, seed=2024)

    pd.testing.assert_frame_equal(first, second)


def test_incomplete_annotations_are_rejected():
    sample = stratified_sample(_toy_frame(), n_per_stratum=2, threshold=0.8, seed=3)
    sample["annotation"] = 0

    blank = sample.copy()
    blank.loc[blank.index[0], "annotation"] = np.nan
    with pytest.raises(ValueError, match="annotation"):
        summarize_annotations(blank)

    partial = sample.copy()
    partial['annotation'] = partial['annotation'].astype(float)
    partial.loc[partial.index[0], "annotation"] = 0.5
    with pytest.raises(ValueError, match="0 or 1"):
        summarize_annotations(partial)

    all_blank = sample.copy()
    all_blank["annotation"] = np.nan
    with pytest.raises(ValueError, match="annotation"):
        summarize_annotations(all_blank)


def test_census_reproduces_exact_counts():
    frame = pd.DataFrame(
        {
            "case_id": ["c1", "c2", "c3", "c4", "c5"],
            "entity_type": ["A", "A", "B", "B", "B"],
            "score": [0.90, 0.70, 0.80, 0.20, 0.10],
        }
    )

    sample = stratified_sample(
        frame, n_per_stratum=10, threshold=0.75, seed=0
    )
    assert len(sample) == len(frame)
    assert np.allclose(sample["inclusion_probability"], 1.0)
    assert np.allclose(sample["sampling_weight"], 1.0)

    labels = {"c1": 1, "c2": 0, "c3": 1, "c4": 1, "c5": 0}
    sample["annotation"] = sample["case_id"].map(labels)

    summary = summarize_annotations(sample)
    assert summary["sampled_count"] == 5
    assert summary["population_count"] == 5
    assert summary["alarm_population_count"] == 2
    assert summary["estimated_positives"] == pytest.approx(3.0)
    assert summary["estimated_alarm_positives"] == pytest.approx(2.0)
    assert summary["precision"] == pytest.approx(1.0)
    assert summary["recall"] == pytest.approx(2.0 / 3.0)


def test_duplicate_case_ids_are_rejected():
    frame = pd.DataFrame(
        {
            "case_id": ["x", "x"],
            "entity_type": ["A", "B"],
            "score": [0.20, 0.80],
        }
    )

    with pytest.raises(ValueError, match="case_id"):
        stratified_sample(frame, n_per_stratum=1, threshold=0.5, seed=0)
