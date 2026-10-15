"""Prespecified context-feature capacity comparison; reused test is development."""
from copy import deepcopy
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.preprocessing import OrdinalEncoder
from .models import IeeeLearner, CANDIDATES, ENSEMBLES, ensemble_scores
from .models import PARAMETERS as BASE_PARAMETERS

PARAMETERS = deepcopy(BASE_PARAMETERS)
for name in ('catboost_sqrt_gpu', 'catboost_balanced_gpu'):
    PARAMETERS[name]['params'].update(iterations=1600, depth=8, learning_rate=.04, l2_leaf_reg=12)
PARAMETERS['lightgbm_weight10']['params'].update(n_estimators=1200, num_leaves=63, min_child_samples=30)
PARAMETERS['lightgbm_balanced']['params'].update(n_estimators=1600, num_leaves=127, min_child_samples=30)


class ContextLearner(IeeeLearner):
    """Same engine/name schema as v1; v2 parameters are frozen separately."""

    def fit(self, x, y):
        self._check(x, True)
        labels = np.asarray(y)
        if (pd.api.types.is_bool_dtype(labels.dtype) or labels.shape != (len(x),)
                or not np.isin(labels, [0, 1]).all() or set(labels) != {0, 1}
                or isinstance(y, pd.Series) and not x.index.equals(y.index)):
            raise ValueError('Aligned binary context training labels required')
        self.training_rows, self.training_positives = len(x), int(labels.sum())
        spec = PARAMETERS[self.name]
        if spec['engine'] == 'catboost':
            self.encoder = None
            self.model = CatBoostClassifier(**spec['params']).fit(x, labels, cat_features=self.categorical)
        else:
            self.encoder = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1, dtype=np.int32)
            self.encoder.fit(x[self.categorical])
            self.model = LGBMClassifier(**spec['params']).fit(self.matrix(x), labels, categorical_feature=self.categorical)
        return self
