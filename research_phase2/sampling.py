"""Design-based sampling and annotation-based ratio estimates.

These functions are statistical utilities only.  They do not determine,
predict, or imply fraud, wrongdoing, or any legal conclusion about any
person or entity.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

__all__ = ["stratified_sample", "summarize_annotations"]

_INPUT_COLUMNS = ("case_id", "entity_type", "score")
_SAMPLE_COLUMNS = [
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
_ALARM_ONE_SUFFIX = "|alarm=1"
_ALARM_ZERO_SUFFIX = "|alarm=0"


def _is_blank(value: Any) -> bool:
    """Return True for missing or whitespace-only scalar labels."""
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    try:
        missing = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return bool(missing) if isinstance(missing, (bool, np.bool_)) else False


def _blank_mask(series: pd.Series) -> pd.Series:
    return series.map(_is_blank).astype(bool)


def _validated_scores(frame: pd.DataFrame) -> pd.Series:
    try:
        scores = pd.to_numeric(frame["score"], errors="raise")
    except (TypeError, ValueError) as exc:
        raise ValueError("score values must be numeric") from exc

    values = scores.to_numpy(dtype=float, copy=False)
    if not np.isfinite(values).all():
        raise ValueError("score values must be finite")
    if np.any((values < 0.0) | (values > 1.0)):
        raise ValueError("score values must be between 0 and 1")
    return scores.astype(float)


def _validate_frame(frame: pd.DataFrame) -> pd.Series:
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("frame must be a pandas DataFrame")

    missing = [column for column in _INPUT_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"frame is missing required columns: {missing}")

    try:
        duplicated = frame["case_id"].duplicated(keep=False).any()
    except TypeError as exc:
        raise ValueError("case_id values must be hashable scalars") from exc
    if duplicated:
        raise ValueError("case_id values must be unique")
    if _blank_mask(frame["case_id"]).any():
        raise ValueError("case_id values must be nonblank")
    if _blank_mask(frame["entity_type"]).any():
        raise ValueError("entity_type values must be nonblank")

    return _validated_scores(frame)


def _validate_threshold(threshold: Any) -> float:
    if isinstance(threshold, (bool, np.bool_)):
        raise ValueError("threshold must be a finite number between 0 and 1")
    try:
        value = float(threshold)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "threshold must be a finite number between 0 and 1"
        ) from exc
    if not np.isfinite(value) or value < 0.0 or value > 1.0:
        raise ValueError("threshold must be a finite number between 0 and 1")
    return value


def _positive_int(value: Any, name: str) -> int:
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must be a positive integer")
    if isinstance(value, (int, np.integer)):
        result = int(value)
    elif isinstance(value, (float, np.floating)) and float(value).is_integer():
        result = int(value)
    else:
        raise ValueError(f"{name} must be a positive integer")
    if result < 1:
        raise ValueError(f"{name} must be a positive integer")
    return result


def _make_rng(seed: Any) -> np.random.Generator:
    if seed is not None and (
        isinstance(seed, (bool, np.bool_))
        or not isinstance(seed, (int, np.integer))
    ):
        raise ValueError("seed must be an integer or None")
    return np.random.default_rng(None if seed is None else int(seed))


def _stratum_label(entity_type: Any, alarm: bool) -> str:
    return f"{entity_type}|alarm={1 if alarm else 0}"


def _stratum_alarm(stratum: Any) -> bool:
    label = str(stratum)
    if label.endswith(_ALARM_ONE_SUFFIX):
        return True
    if label.endswith(_ALARM_ZERO_SUFFIX):
        return False
    raise ValueError(
        f"stratum {stratum!r} must end with '|alarm=0' or '|alarm=1'"
    )


def _empty_sample() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "case_id": pd.Series(dtype="object"),
            "entity_type": pd.Series(dtype="object"),
            "score": pd.Series(dtype="float64"),
            "stratum": pd.Series(dtype="object"),
            "N_h": pd.Series(dtype="int64"),
            "n_h": pd.Series(dtype="int64"),
            "inclusion_probability": pd.Series(dtype="float64"),
            "sampling_weight": pd.Series(dtype="float64"),
            "annotation": pd.Series(dtype="float64"),
        }
    )


def stratified_sample(
    frame: pd.DataFrame,
    n_per_stratum: int,
    threshold: float,
    seed: int | None = 0,
) -> pd.DataFrame:
    """Draw a deterministic stratified simple random sample without replacement.

    Strata are the cross-product of ``entity_type`` and the predicted-alarm
    indicator ``score >= threshold``.  Within each nonempty stratum, the
    smaller of ``n_per_stratum`` and the stratum population size is selected
    uniformly using a NumPy seeded generator.  Every stratum is therefore
    represented in the returned sample.

    Parameters
    ----------
    frame:
        DataFrame with columns ``case_id``, ``entity_type``, and ``score``.
        Case identifiers must be unique and nonblank, entity types must be
        nonblank, and scores must be finite and in ``[0, 1]``.
    n_per_stratum:
        Positive target sample size for each stratum.  Strata smaller than
        this value are taken as a census.
    threshold:
        Alarm threshold in ``[0, 1]``.  A row is a predicted alarm when its
        score is greater than or equal to this value.
    seed:
        Seed for ``numpy.random.default_rng``.  Use a fixed integer for
        reproducible samples; ``None`` gives nondeterministic sampling.

    Returns
    -------
    pandas.DataFrame
        The sampled rows with the original identifiers, entity types, and
        scores, plus ``stratum``, ``N_h``, ``n_h``,
        ``inclusion_probability``, ``sampling_weight``, and a blank
        ``annotation`` column.
    """
    scores = _validate_frame(frame)
    n_per_stratum = _positive_int(n_per_stratum, "n_per_stratum")
    threshold = _validate_threshold(threshold)
    rng = _make_rng(seed)

    if frame.empty:
        return _empty_sample()

    work = frame.loc[:, list(_INPUT_COLUMNS)].copy().reset_index(drop=True)
    work["score"] = scores.to_numpy(dtype=float, copy=False)
    alarm = work["score"] >= threshold
    work["stratum"] = [
        _stratum_label(entity_type, is_alarm)
        for entity_type, is_alarm in zip(work["entity_type"], alarm)
    ]

    selected_positions: list[int] = []
    for _, group in work.groupby("stratum", sort=True, dropna=False):
        population_size = int(len(group))
        sample_size = min(n_per_stratum, population_size)
        positions = group.index.to_numpy(dtype=int, copy=True)
        if sample_size < population_size:
            positions = rng.choice(positions, size=sample_size, replace=False)
        selected_positions.extend(sorted(int(position) for position in positions))

    sample = work.loc[selected_positions].copy()
    populations = work["stratum"].value_counts()
    sample["N_h"] = sample["stratum"].map(populations).astype(int)
    sample["n_h"] = (
        sample.groupby("stratum")["case_id"].transform("size").astype(int)
    )
    sample["inclusion_probability"] = sample["n_h"] / sample["N_h"]
    sample["sampling_weight"] = sample["N_h"] / sample["n_h"]
    sample["annotation"] = np.nan
    return sample.loc[:, _SAMPLE_COLUMNS].reset_index(drop=True)


def _validated_annotations(sample: pd.DataFrame) -> np.ndarray:
    annotation = sample["annotation"]
    if annotation.isna().any():
        raise ValueError(
            "every sampled row must be annotated with exactly 0 or 1; "
            "blank annotations are not allowed"
        )

    try:
        numeric = pd.to_numeric(annotation, errors="raise").astype(float)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "annotation values must be exactly 0 or 1"
        ) from exc

    values = numeric.to_numpy(dtype=float, copy=False)
    if not np.isfinite(values).all():
        raise ValueError("annotation values must be exactly 0 or 1")
    if not np.isin(values, (0.0, 1.0)).all():
        raise ValueError(
            "annotation values must be exactly 0 or 1; partial or other "
            "labels are not allowed"
        )
    return values


def _positive_metadata_int(value: Any, name: str) -> int:
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must be a positive integer")
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a positive integer") from exc
    if not np.isfinite(numeric) or numeric < 1.0 or not numeric.is_integer():
        raise ValueError(f"{name} must be a positive integer")
    return int(numeric)


def summarize_annotations(sample: pd.DataFrame) -> dict[str, Any]:
    """Estimate population counts and alarm precision/recall from annotations.

    Every sampled row must have an ``annotation`` equal to exactly 0 or 1;
    blank, partial, and nonbinary labels are rejected.  Positives and
    alarm-positives are estimated with Horvitz--Thompson weights
    (``N_h / n_h``).  Precision is the estimated alarm-positive count divided
    by the known population size of all alarm strata.  Recall is the estimated
    alarm-positive count divided by the estimated total positive count.  Both
    are explicitly design-based ratio estimates.

    The denominator for precision uses the sum of ``N_h`` over all alarm
    strata represented in the sample.  Because :func:`stratified_sample`
    samples every stratum, this includes every alarm stratum in the
    population.  Precision is ``None`` when there are no alarm strata, and
    recall is ``None`` when the estimated positive count is zero.

    The returned estimates are statistical quantities only.  They are not a
    determination of fraud, wrongdoing, or legal status.
    """
    if not isinstance(sample, pd.DataFrame):
        raise TypeError("sample must be a pandas DataFrame")

    missing = [column for column in _SAMPLE_COLUMNS if column not in sample.columns]
    if missing:
        raise ValueError(f"sample is missing required columns: {missing}")

    if sample.empty:
        return {
            "sampled_count": 0,
            "population_count": 0,
            "estimated_positives": 0.0,
            "estimated_alarm_positives": 0.0,
            "alarm_population_count": 0,
            "precision": None,
            "recall": None,
        }

    _validate_frame(sample)
    annotations = _validated_annotations(sample)

    N_h_by_stratum: dict[Any, int] = {}
    for stratum, group in sample.groupby("stratum", sort=False, dropna=False):
        _stratum_alarm(stratum)

        N_values = pd.unique(group["N_h"])
        n_values = pd.unique(group["n_h"])
        if len(N_values) != 1 or len(n_values) != 1:
            raise ValueError(
                f"stratum {stratum!r} has inconsistent N_h or n_h values"
            )

        population_size = _positive_metadata_int(N_values[0], "N_h")
        sample_size = _positive_metadata_int(n_values[0], "n_h")
        if sample_size > population_size:
            raise ValueError(
                f"stratum {stratum!r} has n_h greater than N_h"
            )
        if len(group) != sample_size:
            raise ValueError(
                f"stratum {stratum!r} has {len(group)} sampled rows but "
                f"n_h={sample_size}"
            )

        expected_inclusion = sample_size / population_size
        expected_weight = population_size / sample_size
        inclusion = group["inclusion_probability"].to_numpy(dtype=float)
        weights = group["sampling_weight"].to_numpy(dtype=float)
        if not np.allclose(
            inclusion, expected_inclusion, rtol=1e-12, atol=1e-12
        ):
            raise ValueError(
                f"stratum {stratum!r} has inconsistent inclusion_probability"
            )
        if not np.allclose(weights, expected_weight, rtol=1e-12, atol=1e-12):
            raise ValueError(
                f"stratum {stratum!r} has inconsistent sampling_weight"
            )

        N_h_by_stratum[stratum] = population_size

    weights = sample["sampling_weight"].to_numpy(dtype=float)
    if not np.isfinite(weights).all() or np.any(weights <= 0.0):
        raise ValueError("sampling_weight values must be finite and positive")

    alarm_mask = np.array(
        [_stratum_alarm(stratum) for stratum in sample["stratum"]],
        dtype=bool,
    )
    estimated_positives = float(np.sum(weights * annotations))
    estimated_alarm_positives = float(
        np.sum(weights[alarm_mask] * annotations[alarm_mask])
    )

    population_count = int(sum(N_h_by_stratum.values()))
    alarm_population_count = int(
        sum(
            population_size
            for stratum, population_size in N_h_by_stratum.items()
            if _stratum_alarm(stratum)
        )
    )

    precision = (
        estimated_alarm_positives / alarm_population_count
        if alarm_population_count > 0
        else None
    )
    recall = (
        estimated_alarm_positives / estimated_positives
        if estimated_positives > 0.0
        else None
    )

    return {
        "sampled_count": int(len(sample)),
        "population_count": population_count,
        "estimated_positives": estimated_positives,
        "estimated_alarm_positives": estimated_alarm_positives,
        "alarm_population_count": alarm_population_count,
        "precision": precision,
        "recall": recall,
    }
