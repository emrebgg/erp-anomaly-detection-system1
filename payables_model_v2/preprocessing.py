"""Only all-empty training columns are constants; ordinary missingness is retained."""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator,TransformerMixin


class EmptyColumnFiller(TransformerMixin,BaseEstimator):
    def fit(self,x,y=None):
        self.feature_names_in_=np.asarray(x.columns,object)
        self.empty_columns_=list(x.columns[x.isna().all()])
        return self

    def transform(self,x):
        if not isinstance(x,pd.DataFrame) or list(x)!=list(self.feature_names_in_):
            raise ValueError('Empty-column transform schema differs')
        result=x.copy()
        # A wholly unobserved training modality cannot convey signal, including
        # when later supplied; inference never invents an untrained interpretation.
        result[self.empty_columns_]=0.
        return result
