"""Source-schema CatBoost ablation with the prior numeric-missing convention."""
from .models_v2 import Learner


class SourceLearner(Learner):
    def __init__(self, name, categorical):
        if name != "catboost_sqrt":
            raise ValueError("The source-schema comparison prespecifies CatBoost only")
        super().__init__(name, categorical)

    def _prepare(self, x):
        prepared = super()._prepare(x)
        # Apply after document aggregation so missing values never enter sums,
        # means or price comparisons as a large negative financial amount.
        prepared[self.numeric] = prepared[self.numeric].fillna(-999999.)
        return prepared
