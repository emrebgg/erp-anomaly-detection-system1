"""Empirical-tail timing channel layered over the frozen local-pattern model.

Gap references are fit only from the rows passed to ``fit``.  Scores describe
rarity relative to those train-only conditional distributions; they are not
fraud probabilities or proof of a process violation.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable, Mapping

import numpy as np
import pandas as pd

from .local_patterns import LocalPatterns, _category, _groups, _parse_time


class LocalPatternsV2(LocalPatterns):
    """Local process model with a two-sided empirical conditional gap score."""

    def fit(self, rows: pd.DataFrame,
            sequences: Mapping[str, Iterable[Iterable[Any]]],
            group_times: Mapping[str, Iterable[Any]] | None = None):
        super().fit(rows, sequences, group_times)
        if group_times is None:
            raise ValueError("LocalPatternsV2 requires TRAIN group_times")

        by_category_transition: dict[tuple[str, tuple], list[float]] = defaultdict(list)
        by_transition: dict[tuple, list[float]] = defaultdict(list)
        by_category: dict[str, list[float]] = defaultdict(list)
        overall: list[float] = []
        for case_id, category_value in zip(rows.case_id.astype(str), rows.item_category):
            category = _category(category_value)
            raw = _groups(sequences[case_id])
            parsed = [_parse_time(value) for value in group_times[case_id]]
            # Parent fit validates aligned, nonmissing, nondecreasing times.
            for index in range(1, len(raw)):
                left, right = parsed[index - 1], parsed[index]
                hours = float((right - left).total_seconds() / 3600.0)
                value = float(np.log1p(hours))
                transition = (raw[index - 1], raw[index])
                by_transition[transition].append(value)
                by_category[category].append(value)
                overall.append(value)
                if category is not None:
                    by_category_transition[(category, transition)].append(value)

        self.gap_empirical_category_transition = {
            key: np.sort(np.asarray(values, dtype=float))
            for key, values in by_category_transition.items()
        }
        self.gap_empirical_transition = {
            key: np.sort(np.asarray(values, dtype=float))
            for key, values in by_transition.items()
        }
        self.gap_empirical_category = {
            key: np.sort(np.asarray(values, dtype=float))
            for key, values in by_category.items()
        }
        self.gap_empirical_all = np.sort(np.asarray(overall, dtype=float))
        # Keep cache keys semantic and pickle-stable; array identity is not a
        # model contract and changes across serialization.
        self.gap_reference_medians = {}
        for (category, transition), values in self.gap_empirical_category_transition.items():
            self.gap_reference_medians[("category_transition", category, transition)] = float(np.median(values))
        for transition, values in self.gap_empirical_transition.items():
            self.gap_reference_medians[("global_transition", None, transition)] = float(np.median(values))
        for category, values in self.gap_empirical_category.items():
            self.gap_reference_medians[("category_global", category, None)] = float(np.median(values))
        if len(self.gap_empirical_all):
            self.gap_reference_medians[("global", None, None)] = float(np.median(self.gap_empirical_all))
        return self

    def _empirical_reference(self, category: str | None, transition: tuple):
        if category in self.known_categories:
            values = self.gap_empirical_category_transition.get((category, transition))
            if values is not None and len(values) >= self.min_gap_transitions:
                return values, "category_transition", ("category_transition", category, transition)
        values = self.gap_empirical_transition.get(transition)
        if values is not None and len(values) >= self.min_gap_transitions:
            return values, "global_transition", ("global_transition", None, transition)
        if category in self.known_categories:
            values = self.gap_empirical_category.get(category)
            if values is not None and len(values) >= self.min_gap_transitions:
                return values, "category_global", ("category_global", category, None)
        if len(self.gap_empirical_all) >= self.min_gap_transitions:
            return self.gap_empirical_all, "global", ("global", None, None)
        return None, "unsupported", None

    @staticmethod
    def _tail(value: float, reference: np.ndarray, median: float | None = None):
        n = len(reference)
        lower = int(np.searchsorted(reference, value, side="right"))
        upper = int(n - np.searchsorted(reference, value, side="left"))
        p = min(1.0, 2.0 * (min(lower, upper) + 1) / (n + 1))
        if median is None:
            median = float(np.median(reference))
        direction = "long" if value > median else "short" if value < median else "typical"
        return -float(np.log(p)), direction, lower, upper, median

    def score(self, rows: pd.DataFrame,
              sequences: Mapping[str, Iterable[Iterable[Any]]],
              group_times: Mapping[str, Iterable[Any]] | None = None,
              include_evidence: bool = False) -> pd.DataFrame:
        result = super().score(rows, sequences, group_times, include_evidence=include_evidence)
        robust = result["gap_score"].copy()
        result["robust_gap_score"] = robust
        tail_scores = []
        evidence_by_row = [] if include_evidence else None

        for row_index, (case_id_value, category_value) in enumerate(
                rows[["case_id", "item_category"]].itertuples(index=False, name=None)):
            case_id = str(case_id_value)
            category = _category(category_value)
            raw = _groups(sequences[case_id])
            times = list(group_times[case_id]) if group_times is not None and case_id in group_times else None
            parsed = [_parse_time(value) for value in times] if times is not None else None
            case_evidence = [] if include_evidence else None
            scores = []
            if parsed is not None:
                for index in range(1, len(raw)):
                    left, right = parsed[index - 1], parsed[index]
                    if left is None or right is None or right < left:
                        continue
                    hours = float((right - left).total_seconds() / 3600.0)
                    value = float(np.log1p(hours))
                    transition = (raw[index - 1], raw[index])
                    reference, scope, reference_key = self._empirical_reference(category, transition)
                    if reference is None:
                        continue
                    median = self.gap_reference_medians[reference_key]
                    surprisal, direction, lower, upper, median = self._tail(value, reference, median)
                    scores.append(surprisal)
                    if include_evidence:
                        case_evidence.append({
                            "from_group": list(raw[index - 1]), "to_group": list(raw[index]),
                            "from_time": self._time_string(left), "to_time": self._time_string(right),
                            "gap_hours": hours, "log1p_gap_hours": value,
                            "empirical_tail_surprisal": float(surprisal), "direction": direction,
                            "train_support": int(len(reference)), "reference_scope": scope,
                            "train_min_gap_hours": float(np.expm1(reference[0])),
                            "train_median_gap_hours": float(np.expm1(median)),
                            "train_max_gap_hours": float(np.expm1(reference[-1])),
                            "train_min_log1p_gap_hours": float(reference[0]),
                            "train_median_log1p_gap_hours": median,
                            "train_max_log1p_gap_hours": float(reference[-1]),
                            "lower_count_inclusive": int(lower), "upper_count_inclusive": int(upper),
                        })
            tail_scores.append(float(max(scores)) if scores else np.nan)
            if include_evidence:
                evidence_by_row.append(case_evidence)

        result["gap_score"] = tail_scores
        if include_evidence:
            result["_gaps"] = evidence_by_row
        return result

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
        worst_gaps = sorted(gaps, key=lambda item: (-item["empirical_tail_surprisal"],
                                                    str(item["from_time"])))[:3]
        for key, value in list(scores.items()):
            if isinstance(value, (np.bool_, bool)):
                scores[key] = bool(value)
            elif isinstance(value, (np.integer, int)):
                scores[key] = int(value)
            elif value is None or (isinstance(value, (float, np.floating)) and not np.isfinite(value)):
                scores[key] = None
            elif isinstance(value, (float, np.floating)):
                scores[key] = float(value)
        return {**scores, "worst_transitions": worst, "worst_gaps": worst_gaps,
                "timing_status": scores["timing_coverage_status"]}
