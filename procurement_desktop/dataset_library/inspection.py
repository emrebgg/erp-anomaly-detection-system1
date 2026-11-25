"""Post-selection model-input sensitivity, never a causal explanation."""
from collections import defaultdict

import numpy as np


METHOD = 'training_reference_field_replacement_v1'


def training_reference(names, matrix):
    """Group one-hot columns and missing indicators with their original field."""
    groups = defaultdict(list)
    for column, name in enumerate(names):
        field = name.removeprefix('missingindicator_').split('=', 1)[0]
        groups[field].append(column)
    result = []
    for field, columns in sorted(groups.items()):
        feature_names = [str(names[c]) for c in columns]
        values = matrix[:, columns]
        categorical = any('=' in name for name in feature_names)
        if categorical:
            # Use one actually observed category vector, including the all-zero
            # pattern if it was most frequent. Independent medians are invalid
            # for one-hot groups (multiple or no categories can be selected).
            patterns, counts = np.unique(values, axis=0, return_counts=True)
            reference = patterns[int(np.argmax(counts))]
        else:
            reference = np.median(values, axis=0)
            for i, name in enumerate(feature_names):
                if name.startswith('missingindicator_'):
                    reference[i] = float(np.mean(values[:, i]) > .5)
        result.append({'field': field, 'columns': columns, 'names': feature_names,
                       'reference': np.asarray(reference, dtype=matrix.dtype),
                       'encoding': 'one_hot' if categorical else 'numeric'})
    return result


def inspect(matrix, scores, predict, reference, checkpoint=lambda: None):
    """Return top three responses per row without mutating model or inputs.

    Numeric medians and categorical modal vectors come only from the training
    matrix used to fit the selected recipe. Other derived fields stay frozen:
    these are model-space probes, not physically valid transaction edits.
    """
    responses = [[] for _ in matrix]
    if not len(matrix):
        return responses
    for group in reference:
        checkpoint()
        changed = matrix.copy()
        changed[:, group['columns']] = group['reference']
        altered = predict(changed)
        for i, (original, after) in enumerate(zip(scores, altered, strict=True)):
            delta = float(original - after)
            if abs(delta) <= 1e-12:
                continue
            def visible(values):
                return {name: float(value) for name, value in zip(group['names'], values, strict=True)
                        if group['encoding'] != 'one_hot' or value != 0}
            responses[i].append({'field': group['field'], 'encoding': group['encoding'],
                                 'observed': visible(matrix[i, group['columns']]),
                                 'reference': visible(group['reference']),
                                 'score_with_reference': float(after), 'score_delta': delta,
                                 'direction': 'raises_score' if delta > 0 else 'lowers_score'})
            responses[i].sort(key=lambda r: (-abs(r['score_delta']), r['field']))
            del responses[i][3:]
    return responses
