"""Leakage-safe preprocessing and the final model family (ExtraTrees, library defaults, as selected in the notebook)."""
from __future__ import annotations

import os
import numpy as np
from sklearn.base import BaseEstimator
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from .features import BINARY, CATEG, SKEWED

SEED = 42


def log1p_pos(x):
    return np.log1p(np.clip(x, 0, None))


class Winsorizer(BaseEstimator):
    """Caps each column at train-fold quantiles (learned in fit, so no leakage)."""

    def __init__(self, lower=0.01, upper=0.99):
        self.lower, self.upper = lower, upper

    def fit(self, X, y=None):
        self.feature_names_in_ = np.asarray(X.columns, dtype=object) if hasattr(X, "columns") else None
        A = np.asarray(X, dtype=float)
        self.lo_, self.hi_ = np.nanquantile(A, self.lower, axis=0), np.nanquantile(A, self.upper, axis=0)
        return self

    def transform(self, X):
        return np.clip(np.asarray(X, dtype=float), self.lo_, self.hi_)

    def fit_transform(self, X, y=None):
        return self.fit(X).transform(X)

    def get_feature_names_out(self, input_features=None):
        return np.asarray(input_features if input_features is not None else self.feature_names_in_, dtype=object)


def build_preprocessor(feats):
    skew = [f for f in feats if f in SKEWED]
    binr = [f for f in feats if f in BINARY]
    cat = [f for f in feats if f in CATEG]
    num = [f for f in feats if f not in skew + binr + cat]
    tr = []
    if num:
        tr.append(("num", Pipeline([("win", Winsorizer()), ("imp", SimpleImputer(strategy="median", add_indicator=True)),
                                    ("sc", StandardScaler())]), num))
    if skew:
        tr.append(("skew", Pipeline([("win", Winsorizer()), ("log", FunctionTransformer(log1p_pos, feature_names_out="one-to-one")),
                                     ("imp", SimpleImputer(strategy="median", add_indicator=True)), ("sc", StandardScaler())]), skew))
    if binr:
        tr.append(("bin", SimpleImputer(strategy="most_frequent"), binr))
    if cat:
        tr.append(("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                                    ("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]), cat))
    return ColumnTransformer(tr, remainder="drop", sparse_threshold=0, verbose_feature_names_out=False)


N_TREES = int(os.getenv("PCOS_N_TREES", "500"))  # lower on small hosts, e.g. Render free tier uses 150


def make_pipe(feats, n_jobs=-1):
    """Tuned ExtraTrees did not beat its defaults in the notebook (0.9511 vs 0.9519), so defaults are used."""
    model = ExtraTreesClassifier(n_estimators=N_TREES, max_features="sqrt", min_samples_leaf=1, class_weight="balanced",
                                 n_jobs=n_jobs, random_state=SEED)
    return Pipeline([("pre", build_preprocessor(feats)), ("model", model)])
