"""Collaborative filtering: user -> computer affinity (implicit ALS).

Train on days 1–21, test on days 22–28.
  1. Recommendation: rank computers a user has NOT used yet; did the ones they
     actually start using in week 4 come out on top? (recall@10)
  2. Anomaly signal: is a real new access scored higher than a random
     access an attacker might make? (ROC-AUC)
"""
import os
import time

import numpy as np
from sklearn.metrics import roc_auc_score

from experiment_results import save_results
from lanl_common import MODEL_DIR, TRAIN_END_DAY, count_matrix, load_events, train_als

rng = np.random.default_rng(0)
t0 = time.time()

df = load_events()
n_users = len(df["user"].cat.categories)
n_computers = len(df["computer"].cat.categories)
train = df[df["day"] <= TRAIN_END_DAY]
test = df[df["day"] > TRAIN_END_DAY]

R_train = count_matrix(train, n_users, n_computers)
R_test = count_matrix(test, n_users, n_computers)
seen = R_train > 0
new_pairs = (R_test > 0).astype(np.int8) - (R_test > 0).multiply(seen).astype(np.int8)
new_pairs.eliminate_zeros()  # pairs used in week 4 but never in weeks 1–3
print(f"Loaded in {time.time() - t0:.0f}s: {n_users} users, {n_computers} computers, "
      f"{seen.nnz:,} train pairs, {new_pairs.nnz:,} new test pairs")

print("Training ALS ...")
X, Y = train_als(R_train)

# ---- 1. Recommendation: recall@10 on new pairs ------------------------------
popularity = np.asarray((R_train > 0).sum(axis=0)).ravel().astype(np.float32)  # users per computer
eval_users = np.flatnonzero(np.diff(new_pairs.indptr) > 0)
eval_users = eval_users[np.diff(seen.indptr)[eval_users] > 0]  # need some history


def recall_at_k(score_fn, k=10, batch=1000):
    recalls = []
    for s in range(0, len(eval_users), batch):
        users = eval_users[s:s + batch]
        scores = score_fn(users)
        scores[seen[users].toarray()] = -np.inf  # only rank computers not used yet
        top = np.argpartition(-scores, k, axis=1)[:, :k]
        truth = new_pairs[users]
        for i in range(len(users)):
            actual = truth.indices[truth.indptr[i]:truth.indptr[i + 1]]
            recalls.append(np.isin(actual, top[i]).sum() / len(actual))
    return np.mean(recalls)


rec_als = recall_at_k(lambda us: X[us] @ Y.T)
rec_pop = recall_at_k(lambda us: np.tile(popularity, (len(us), 1)))

# ---- 2. Anomaly signal: real new access vs. attacker-style random access ----
nu, nc = new_pairs.nonzero()
keep = np.diff(seen.indptr)[nu] > 0
nu, nc = nu[keep], nc[keep]


def random_unseen(users, weights):
    p = weights / weights.sum()
    out = rng.choice(n_computers, size=len(users) * 2, p=p).reshape(len(users), 2)
    pick = np.where(np.asarray(seen[users, out[:, 0]]).ravel(), out[:, 1], out[:, 0])
    return pick


neg_uniform = random_unseen(nu, np.ones(n_computers))
neg_popular = random_unseen(nu, popularity + 1)  # attacker targets busy servers

def auc(neg):
    s_pos = (X[nu] * Y[nc]).sum(1)
    s_neg = (X[nu] * Y[neg]).sum(1)
    y = np.r_[np.ones(len(s_pos)), np.zeros(len(s_neg))]
    return roc_auc_score(y, np.r_[s_pos, s_neg]), roc_auc_score(y, np.r_[popularity[nc], popularity[neg]])

auc_uni = auc(neg_uniform)
auc_pop = auc(neg_popular)

print("\n=== Collaborative filtering results (test = days 22–28) ===")
print(f"Recommendation recall@10 on {len(eval_users):,} users with new computers:")
print(f"  ALS model:            {rec_als:.3f}")
print(f"  Popularity baseline:  {rec_pop:.3f}")
print("Anomaly ROC-AUC (real new access vs. simulated attacker access):")
print(f"                         ALS     popularity")
print(f"  random computers:     {auc_uni[0]:.3f}   {auc_uni[1]:.3f}")
print(f"  popular servers:      {auc_pop[0]:.3f}   {auc_pop[1]:.3f}")

save_results("als", {
    "train_days": [1, TRAIN_END_DAY], "test_days": [TRAIN_END_DAY + 1, 28],
    "factors": 64, "regularisation": 0.1, "alpha": 10.0, "iterations": 12, "seed": 0,
}, {
    "train_pairs": int(seen.nnz), "new_test_pairs": int(new_pairs.nnz), "tested_users": len(eval_users),
    "recall_at_10": {"als": rec_als, "popularity": rec_pop},
    "auc_random_computers": {"als": auc_uni[0], "popularity": auc_uni[1]},
    "auc_popularity_weighted_computers": {"als": auc_pop[0], "popularity": auc_pop[1]},
})

np.savez(
    os.path.join(MODEL_DIR, "affinity_als.npz"),
    user_factors=X,
    computer_factors=Y,
    users=np.asarray(df["user"].cat.categories.astype(str)),
    computers=np.asarray(df["computer"].cat.categories.astype(str)),
)
print(f"\nSaved {MODEL_DIR}/affinity_als.npz  (total {time.time() - t0:.0f}s)")
