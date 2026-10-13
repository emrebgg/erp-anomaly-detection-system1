"""Localized, label-free process sequence and timing anomaly scores.

The model operates on canonical timestamp groups: activities at one timestamp
are a sorted multiset, so it never invents order inside tied timestamps. All
vocabularies and reference distributions are learned from the supplied TRAIN
rows only. Scores are review priorities, not probabilities or fraud findings.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

import numpy as np
import pandas as pd

START = ("__START__",)
END = ("__END__",)
UNK = ("__UNK__",)
def _category(value: Any) -> str | None:
    try:
        if value is None or pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return str(value)


def _groups(sequence: Iterable[Iterable[Any]]) -> tuple[tuple[str, ...], ...]:
    result = []
    for group in sequence:
        if isinstance(group, (str, bytes)):
            raise ValueError("each sequence group must be an iterable of activities")
        values_list = []
        for value in group:
            try:
                missing = value is None or pd.isna(value)
            except (TypeError, ValueError):
                missing = False
            if missing or not str(value).strip():
                raise ValueError("sequence activities must be nonblank and present")
            if str(value) in {START[0], END[0], UNK[0]}:
                raise ValueError("sequence activity collides with a reserved model token")
            values_list.append(str(value))
        values = tuple(sorted(values_list))
        if not values:
            raise ValueError("sequence groups cannot be empty")
        result.append(values)
    return tuple(result)


def _parse_time(value: Any) -> pd.Timestamp | None:
    """Normalize source event times to UTC; naive source values are UTC by contract."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
        stamp = pd.Timestamp(value)
        if stamp.tzinfo is None:
            stamp = stamp.tz_localize("UTC")
        else:
            stamp = stamp.tz_convert("UTC")
        return stamp if not pd.isna(stamp) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _robust_stats(values: Iterable[float]) -> tuple[float, float, int]:
    array = np.asarray(list(values), dtype=float)
    array = array[np.isfinite(array)]
    if not len(array):
        return 0.0, 0.1, 0
    median = float(np.median(array))
    mad = float(np.median(np.abs(array - median))) * 1.4826
    return median, max(mad, 0.1), int(len(array))


@dataclass(frozen=True)
class _GapStats:
    median: float
    scale: float
    count: int
    backoff: str


class LocalPatterns:
    """Train-only category transitions, local pooling and robust timing scores."""

    def __init__(self, alpha: float = 0.5, min_category_cases: int = 50,
                 min_second_order_transitions: int = 20,
                 min_gap_transitions: int = 30):
        if alpha <= 0 or min_category_cases < 1 or min_second_order_transitions < 1 or min_gap_transitions < 1:
            raise ValueError("smoothing and support limits must be positive")
        self.alpha = float(alpha)
        self.min_category_cases = int(min_category_cases)
        self.min_second_order_transitions = int(min_second_order_transitions)
        self.min_gap_transitions = int(min_gap_transitions)

    def fit(self, rows: pd.DataFrame,
            sequences: Mapping[str, Iterable[Iterable[Any]]],
            group_times: Mapping[str, Iterable[Any]] | None = None):
        required = {"case_id", "item_category"}
        if not required.issubset(rows.columns):
            raise ValueError(f"training rows need columns: {sorted(required)}")
        if rows.case_id.isna().any() or rows.case_id.astype(str).duplicated().any():
            raise ValueError("training case_id values must be present and unique")
        ids = rows.case_id.astype(str).tolist()
        absent = [case_id for case_id in ids if case_id not in sequences]
        if absent:
            raise ValueError(f"missing training sequences for: {absent[0]}")
        if rows.empty:
            raise ValueError("training rows cannot be empty")

        canonical = {case_id: _groups(sequences[case_id]) for case_id in ids}
        empty_cases = [case_id for case_id, sequence in canonical.items() if not sequence]
        if empty_cases:
            raise ValueError(f"empty training sequence for {empty_cases[0]}")
        self.vocabulary: set[tuple[str, ...]] = set()
        self.vocabulary_activities: set[str] = set()
        for sequence in canonical.values():
            self.vocabulary.update(sequence)
            for group in sequence:
                self.vocabulary_activities.update(group)
        if START in self.vocabulary or END in self.vocabulary or UNK in self.vocabulary:
            raise ValueError("sequence activity collides with a reserved model token")
        # Targets include every observed group state, reserved UNK, and END.
        # START is a context marker only.
        self.target_vocabulary_size = len(self.vocabulary) + 2

        self.category_case_counts = Counter(_category(value) for value in rows.item_category)
        self.known_categories = {category for category, count in self.category_case_counts.items()
                                 if category is not None and count >= self.min_category_cases}
        # A token-level activity vocabulary is separate from the group-state
        # vocabulary so unseen activities inside a seen multiset are also OOD.
        self.global_first: dict[tuple[tuple[str, ...], tuple[str, ...]], int] = Counter()
        self.category_first: dict[str, Counter] = defaultdict(Counter)
        self.global_second: dict[tuple[tuple[tuple[str, ...], tuple[str, ...]], tuple[str, ...]], int] = Counter()
        self.category_second: dict[str, Counter] = defaultdict(Counter)
        self.global_first_total: Counter = Counter()
        self.category_first_total: dict[str, Counter] = defaultdict(Counter)
        self.global_second_total: Counter = Counter()
        self.category_second_total: dict[str, Counter] = defaultdict(Counter)

        gap_values_global: dict[tuple[tuple[str, ...], tuple[str, ...]], list[float]] = defaultdict(list)
        gap_values_category: dict[tuple[str, tuple[tuple[str, ...], tuple[str, ...]]], list[float]] = defaultdict(list)
        gap_values_category_all: dict[str, list[float]] = defaultdict(list)
        gap_values_all: list[float] = []
        self.train_transition_count = 0
        self.train_gap_count = 0
        for case_id, category_value in zip(ids, rows.item_category):
            category = _category(category_value)
            raw = canonical[case_id]
            mapped = self._map_sequence(raw)
            chain = [START, *mapped, END]
            for index in range(1, len(chain)):
                prev2, prev, target = chain[index - 2] if index >= 2 else START, chain[index - 1], chain[index]
                first_key = (prev, target)
                second_key = ((prev2, prev), target)
                self.global_first[first_key] += 1
                self.category_first[category][first_key] += 1
                self.global_first_total[prev] += 1
                self.category_first_total[category][prev] += 1
                self.global_second[second_key] += 1
                self.category_second[category][second_key] += 1
                self.global_second_total[(prev2, prev)] += 1
                self.category_second_total[category][(prev2, prev)] += 1
                self.train_transition_count += 1

            if group_times is None:
                continue
            if case_id not in group_times:
                raise ValueError(f"missing training group_times for {case_id}")
            times = list(group_times[case_id])
            if len(times) != len(raw):
                raise ValueError(f"group_times length does not match sequence for {case_id}")
            parsed = [_parse_time(value) for value in times]
            if any(value is None for value in parsed):
                raise ValueError(f"invalid training timestamp for {case_id}")
            for index in range(1, len(raw)):
                left, right = parsed[index - 1], parsed[index]
                if right < left:
                    raise ValueError(f"reversed training timestamps for {case_id}")
                gap = float(np.log1p((right - left).total_seconds() / 3600.0))
                transition = (raw[index - 1], raw[index])
                gap_values_global[transition].append(gap)
                gap_values_category[(category, transition)].append(gap)
                gap_values_category_all[category].append(gap)
                gap_values_all.append(gap)
                self.train_gap_count += 1

        self.global_first_stats = {key: int(value) for key, value in self.global_first.items()}
        self.category_first_stats = {category: dict(counts) for category, counts in self.category_first.items()}
        self.global_second_stats = {key: int(value) for key, value in self.global_second.items()}
        self.category_second_stats = {category: dict(counts) for category, counts in self.category_second.items()}
        self.gap_global_transition = {key: _robust_stats(values) for key, values in gap_values_global.items()}
        self.gap_category_transition = {key: _robust_stats(values) for key, values in gap_values_category.items()}
        self.gap_category_all = {key: _robust_stats(values) for key, values in gap_values_category_all.items()}
        self.gap_all = _robust_stats(gap_values_all)
        return self

    def _map_sequence(self, sequence):
        return [group if group in self.vocabulary else UNK for group in sequence]

    def _nll(self, category: str, history2, previous, target):
        category_used = category in self.known_categories
        first_counts = self.category_first_stats.get(category, {}) if category_used else self.global_first_stats
        first_totals = self.category_first_total.get(category, {}) if category_used else self.global_first_total
        second_counts = self.category_second_stats.get(category, {}) if category_used else self.global_second_stats
        second_totals = self.category_second_total.get(category, {}) if category_used else self.global_second_total
        second_support = int(second_totals.get(history2, 0))
        if second_support >= self.min_second_order_transitions:
            observed = second_counts.get((history2, target), 0)
            denominator = second_support
            order, context_total = 2, second_support
        else:
            context_total = int(first_totals.get(previous, 0))
            observed = first_counts.get((previous, target), 0)
            denominator = context_total
            order = 1
        probability = (observed + self.alpha) / (denominator + self.alpha * self.target_vocabulary_size)
        return (float(-np.log(max(probability, np.finfo(float).tiny))), order,
                context_total, category_used, int(observed))

    def transition_probability(self, category: Any, history2, previous, target) -> float:
        """Return the smoothed probability for a token under its chosen backoff."""
        return float(np.exp(-self._nll(_category(category), history2, previous, target)[0]))

    def _gap_stats(self, category: str, transition):
        if category in self.known_categories:
            value = self.gap_category_transition.get((category, transition))
            if value is not None and value[2] >= self.min_gap_transitions:
                return _GapStats(*value, "category_transition")
        value = self.gap_global_transition.get(transition)
        if value is not None and value[2] >= self.min_gap_transitions:
            return _GapStats(*value, "global_transition")
        if category in self.known_categories:
            value = self.gap_category_all.get(category)
            if value is not None and value[2] >= self.min_gap_transitions:
                return _GapStats(*value, "category_global")
        if self.gap_all[2] < self.min_gap_transitions:
            return None
        return _GapStats(*self.gap_all, "global")

    def score(self, rows: pd.DataFrame,
              sequences: Mapping[str, Iterable[Iterable[Any]]],
              group_times: Mapping[str, Iterable[Any]] | None = None,
              include_evidence: bool = False) -> pd.DataFrame:
        if not hasattr(self, "vocabulary"):
            raise RuntimeError("local pattern model is not fitted")
        if not {"case_id", "item_category"}.issubset(rows.columns):
            raise ValueError("scoring rows need case_id and item_category")
        if rows.case_id.isna().any() or rows.case_id.astype(str).duplicated().any():
            raise ValueError("scoring case_id values must be present and unique")
        output = []
        for case_id_value, category_value in rows[["case_id", "item_category"]].itertuples(index=False, name=None):
            case_id, category = str(case_id_value), _category(category_value)
            if case_id not in sequences:
                raise ValueError(f"missing scoring sequence for {case_id}")
            raw = _groups(sequences[case_id])
            mapped = self._map_sequence(raw)
            times = list(group_times[case_id]) if group_times is not None and case_id in group_times else None
            if times is not None and len(times) != len(raw):
                raise ValueError(f"group_times length does not match sequence for {case_id}")
            parsed = [_parse_time(value) for value in times] if times is not None else None
            unknown_activity_count = sum(any(activity not in self.vocabulary_activities for activity in group)
                                         for group in raw)
            unknown_group_count = sum(group not in self.vocabulary for group in raw)
            nll_parts = []
            transition_details = [] if include_evidence else None
            chain = [START, *mapped, END]
            # A blank trace has no observed transition to score; do not turn
            # the synthetic START→END boundary into an apparently normal or
            # anomalous result.
            for index in (range(1, len(chain)) if raw else ()):
                prev2, previous, target = chain[index - 2] if index >= 2 else START, chain[index - 1], chain[index]
                nll, order, context_total, category_used, train_count = self._nll(
                    category, (prev2, previous), previous, target)
                nll_parts.append(nll)
                if include_evidence:
                    transition_details.append({
                        "from_group": None if previous == START else list(raw[index - 2]),
                        "to_group": None if target == END else list(raw[index - 1]),
                        "from_time": None if parsed is None or index - 2 < 0 or previous == START else self._time_string(parsed[index - 2]),
                        "to_time": None if parsed is None or target == END else self._time_string(parsed[index - 1]),
                        "surprisal": nll, "order": order, "context_support": int(context_total),
                        "train_transition_count": train_count,
                        "category_train_cases": int(self.category_case_counts.get(category, 0)),
                        "category_backoff": not category_used,
                        "unknown_target": bool(target != END and raw[index - 1] not in self.vocabulary),
                    })
            if nll_parts:
                sorted_nll = sorted(nll_parts, reverse=True)
                top_count = max(1, int(np.ceil(0.1 * len(sorted_nll))))
                mean_nll = float(np.mean(nll_parts))
                max_nll = float(sorted_nll[0])
                tail_nll = float(np.mean(sorted_nll[:top_count]))
            else:
                mean_nll = max_nll = tail_nll = np.nan

            gap_details = []
            invalid_gap_count = 0
            unsupported_gap_count = 0
            expected_gap_count = max(0, len(raw) - 1)
            if parsed is not None:
                for index in range(1, len(raw)):
                    left, right = parsed[index - 1], parsed[index]
                    if left is None or right is None or right < left:
                        invalid_gap_count += 1
                        continue
                    gap_hours = float((right - left).total_seconds() / 3600.0)
                    value = float(np.log1p(gap_hours))
                    transition = (raw[index - 1], raw[index])
                    stats = self._gap_stats(category, transition)
                    if stats is None:
                        unsupported_gap_count += 1
                        continue
                    deviation = abs(value - stats.median) / stats.scale
                    if include_evidence:
                        gap_details.append({
                            "from_group": list(raw[index - 1]), "to_group": list(raw[index]),
                            "from_time": self._time_string(left), "to_time": self._time_string(right),
                            "gap_hours": gap_hours, "log1p_gap_hours": value,
                            "robust_deviation": float(deviation), "train_support": int(stats.count),
                            "backoff": stats.backoff,
                        })
                    else:
                        gap_details.append(float(deviation))
            gap_score = float(max((detail["robust_deviation"] if include_evidence else detail
                                   for detail in gap_details), default=np.nan))
            if not raw:
                coverage = "insufficient_sequence_coverage"
            elif unknown_group_count == len(raw):
                coverage = "all_groups_unseen"
            elif unknown_group_count:
                coverage = "partial_group_ood"
            else:
                coverage = "ok"
            if times is None or expected_gap_count == 0:
                timing_coverage = "absent"
                gap_reference_status = "absent"
            elif invalid_gap_count and not gap_details:
                timing_coverage = "invalid"
                gap_reference_status = "invalid"
            elif invalid_gap_count or unsupported_gap_count:
                timing_coverage = "partial"
                gap_reference_status = "partial" if gap_details else "unsupported"
            else:
                timing_coverage = "assessed"
                gap_reference_status = "assessed"
            record = {
                "case_id": case_id, "mean_nll": mean_nll, "max_nll": max_nll,
                "tail_nll": tail_nll, "gap_score": gap_score,
                "coverage_status": coverage,
                "known_category": category in self.known_categories,
                "category_backoff": category not in self.known_categories,
                "unknown_group_count": int(unknown_group_count),
                "unknown_activity_group_count": int(unknown_activity_count),
                "invalid_gap_count": int(invalid_gap_count), "unsupported_gap_count": int(unsupported_gap_count),
                "transition_count": int(len(nll_parts)),
                "valid_gap_count": int(max(0, expected_gap_count - invalid_gap_count)),
                "timing_coverage_status": timing_coverage,
                "gap_reference_status": gap_reference_status,
            }
            if include_evidence:
                record["_transitions"] = transition_details
                record["_gaps"] = gap_details
            output.append(record)
        return pd.DataFrame(output)

    @staticmethod
    def _time_string(value):
        return None if value is None else value.isoformat()

    def inspect(self, case_id: str, category: Any,
                sequence: Iterable[Iterable[Any]],
                group_times: Iterable[Any] | None = None) -> dict[str, Any]:
        row = pd.DataFrame([{"case_id": str(case_id), "item_category": category}])
        times = None if group_times is None else {str(case_id): list(group_times)}
        scores = self.score(row, {str(case_id): sequence}, times, include_evidence=True).iloc[0].to_dict()
        transitions = scores.pop("_transitions")
        gaps = scores.pop("_gaps")
        worst = sorted(transitions, key=lambda item: (-item["surprisal"],
                                                       str(item["from_group"]), str(item["to_group"])))[:3]
        worst_gaps = sorted(gaps, key=lambda item: (-item["robust_deviation"],
                                                    str(item["from_time"])))[:3]
        # Convert NumPy scalars and NaN to JSON-safe values.
        for key, value in list(scores.items()):
            if isinstance(value, (np.bool_, bool)):
                scores[key] = bool(value)
            elif isinstance(value, (np.integer, int)):
                scores[key] = int(value)
            elif value is None or (isinstance(value, (float, np.floating)) and not np.isfinite(value)):
                scores[key] = None
            else:
                scores[key] = float(value) if isinstance(value, (float, np.floating)) else value
        return {**scores, "worst_transitions": worst, "worst_gaps": worst_gaps,
                "timing_status": scores["timing_coverage_status"]}

