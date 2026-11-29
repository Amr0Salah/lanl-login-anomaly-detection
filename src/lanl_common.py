"""Shared helpers for the LANL authentication models."""
import os

import numpy as np
import pandas as pd
import scipy.sparse as sp

from paths import LANL_PARQUET as DATA_FILE  # produced by preprocess_lanl.py
from paths import MODEL_DIR

DAY_SECONDS = 86400
TRAIN_END_DAY = 21  # days 1–21 = training, days 22–28 = test

os.makedirs(MODEL_DIR, exist_ok=True)


def load_events():
    """Load all events with integer ids for users (u) and computers (c)."""
    df = pd.read_parquet(DATA_FILE, columns=["time", "user", "computer", "hour", "day_of_week"])
    df["u"] = df["user"].cat.codes.astype("int32")
    df["c"] = df["computer"].cat.codes.astype("int32")
    df["day"] = ((df["time"] - 1) // DAY_SECONDS + 1).astype("int8")  # 1–28
    return df


def count_matrix(events, n_users, n_computers):
    """Sparse user x computer matrix of login counts."""
    g = events.groupby(["u", "c"]).size()
    rows = g.index.get_level_values(0)
    cols = g.index.get_level_values(1)
    return sp.csr_matrix((g.values.astype(np.float64), (rows, cols)), shape=(n_users, n_computers))


def train_als(counts, factors=64, reg=0.1, alpha=10.0, iters=12, seed=0, verbose=True):
    """Implicit-feedback ALS (Hu, Koren & Volinsky 2008).

    Learns user vectors X and computer vectors Y so that X[u] @ Y[c] is high
    for computers the user (and users like them) log in to.
    Confidence = 1 + alpha * log(1 + count).
    """
    rng = np.random.default_rng(seed)
    conf = counts.copy()
    conf.data = alpha * np.log1p(conf.data)  # confidence - 1
    conf_t = conf.T.tocsr()
    X = rng.normal(0, 0.01, (counts.shape[0], factors))
    Y = rng.normal(0, 0.01, (counts.shape[1], factors))
    reg_eye = reg * np.eye(factors)

    def solve(C, fixed):
        gram = fixed.T @ fixed
        out = np.zeros((C.shape[0], factors))
        for i in range(C.shape[0]):
            s, e = C.indptr[i], C.indptr[i + 1]
            if s == e:
                continue
            idx, cm1 = C.indices[s:e], C.data[s:e]
            F = fixed[idx]
            A = gram + (F.T * cm1) @ F + reg_eye
            b = (F.T * (1.0 + cm1)).sum(axis=1)
            out[i] = np.linalg.solve(A, b)
        return out

    for it in range(iters):
        X = solve(conf, Y)
        Y = solve(conf_t, X)
        if verbose:
            print(f"  ALS iteration {it + 1}/{iters}")
    return X.astype(np.float32), Y.astype(np.float32)
