"""Sequence model (behavioral cloning): predict the next computer a user logs into.

A GRU learns to imitate each user's navigation from their past logins.
Repeated logins to the same computer are collapsed, so the task is
"where does this user go NEXT". Train on days 1–21, test on days 22–28,
compared with two non-neural baselines.
The model's surprise (-log probability) for a login is an anomaly score.
"""
import os
import time
from collections import Counter, defaultdict

import numpy as np
import torch
import torch.nn as nn

from experiment_results import save_results
from lanl_common import MODEL_DIR, TRAIN_END_DAY, load_events

CTX = 64                 # tokens per training window
MAX_WINDOWS_PER_USER = 64
MAX_TEST_PER_USER = 200  # cap so a few service accounts don't dominate the score
EPOCHS = 3
BATCH = 128
DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"

torch.manual_seed(0)
rng = np.random.default_rng(0)
t_start = time.time()

# ---- Build one collapsed sequence per user ----------------------------------
df = load_events()
n_users = len(df["user"].cat.categories)
n_computers = len(df["computer"].cat.categories)
d = df[["u", "c", "day"]].sort_values("u", kind="stable")  # file is already in time order
u, c, day = d["u"].values, d["c"].values, d["day"].values
del df, d
keep = np.ones(len(u), bool)
keep[1:] = (u[1:] != u[:-1]) | (c[1:] != c[:-1])
u, tok, day = u[keep], c[keep] + 1, day[keep]  # token 0 = padding
starts = np.flatnonzero(np.r_[True, u[1:] != u[:-1]])
ends = np.r_[starts[1:], len(u)]
print(f"{keep.sum():,} logins after collapsing repeats ({time.time() - t_start:.0f}s)")

# ---- Training windows (days 1–21) and test windows (days 22–28) -------------
train_x, train_y, train_u = [], [], []
test_x, test_y, test_m, test_u = [], [], [], []
for s, e in zip(starts, ends):
    seq, user = tok[s:e], u[s]
    t0 = int(np.searchsorted(day[s:e], TRAIN_END_DAY + 1))  # first test position
    blocks = list(range(1, t0, CTX))
    if len(blocks) > MAX_WINDOWS_PER_USER:
        blocks = rng.choice(blocks, MAX_WINDOWS_PER_USER, replace=False)
    for b in blocks:
        hi = min(b + CTX, t0)
        x = np.zeros(CTX, np.int64); y = np.zeros(CTX, np.int64)
        x[:hi - b] = seq[b - 1:hi - 1]; y[:hi - b] = seq[b:hi]
        train_x.append(x); train_y.append(y); train_u.append(user)
    end = min(len(seq), max(t0, 1) + MAX_TEST_PER_USER)
    for b in range(max(t0, 1), end, CTX):
        lo, hi = max(1, b - CTX), min(b + CTX, end)  # up to CTX tokens of history
        L = 2 * CTX
        x = np.zeros(L, np.int64); y = np.zeros(L, np.int64); m = np.zeros(L, bool)
        x[:hi - lo] = seq[lo - 1:hi - 1]; y[:hi - lo] = seq[lo:hi]
        m[b - lo:hi - lo] = True  # score only the test positions
        test_x.append(x); test_y.append(y); test_m.append(m); test_u.append(user)

train_x, train_y = torch.tensor(np.array(train_x)), torch.tensor(np.array(train_y))
train_u = torch.tensor(np.array(train_u, dtype=np.int64))
test_x, test_y = torch.tensor(np.array(test_x)), torch.tensor(np.array(test_y))
test_m, test_u = torch.tensor(np.array(test_m)), torch.tensor(np.array(test_u, dtype=np.int64))
print(f"{len(train_x):,} training windows, {int(test_m.sum()):,} test predictions")


# ---- Model -------------------------------------------------------------------
class NextComputerGRU(nn.Module):
    def __init__(self, n_tokens, n_users, emb=64, hidden=256):
        super().__init__()
        self.item = nn.Embedding(n_tokens, emb, padding_idx=0)
        self.user = nn.Embedding(n_users, emb)
        self.gru = nn.GRU(2 * emb, hidden, batch_first=True)
        self.out = nn.Linear(hidden, n_tokens)

    def hidden_states(self, x, users):
        e = self.item(x)
        ue = self.user(users)[:, None, :].expand(-1, x.shape[1], -1)
        return self.gru(torch.cat([e, ue], dim=-1))[0]


model = NextComputerGRU(n_computers + 1, n_users).to(DEVICE)
opt = torch.optim.Adam(model.parameters(), lr=2e-3)
loss_fn = nn.CrossEntropyLoss()

train_losses = []
for epoch in range(EPOCHS):
    model.train()
    perm = torch.randperm(len(train_x))
    total, count = 0.0, 0
    for i in range(0, len(perm), BATCH):
        idx = perm[i:i + BATCH]
        x, y, us = train_x[idx].to(DEVICE), train_y[idx].to(DEVICE), train_u[idx].to(DEVICE)
        h = model.hidden_states(x, us)
        mask = y > 0
        loss = loss_fn(model.out(h[mask]), y[mask])
        opt.zero_grad(); loss.backward(); opt.step()
        total += loss.item() * int(mask.sum()); count += int(mask.sum())
    train_losses.append(total / count)
    print(f"epoch {epoch + 1}/{EPOCHS}  train loss {total / count:.3f}  ({time.time() - t_start:.0f}s)")

# ---- Evaluate on days 22–28 ---------------------------------------------------
model.eval()
hits1 = hits10 = 0
nll_sum, n_pred = 0.0, 0
with torch.no_grad():
    for i in range(0, len(test_x), 64):
        x, y, m = test_x[i:i + 64].to(DEVICE), test_y[i:i + 64].to(DEVICE), test_m[i:i + 64].to(DEVICE)
        h = model.hidden_states(x, test_u[i:i + 64].to(DEVICE))
        logits = model.out(h[m]); logits[:, 0] = -float("inf")
        target = y[m]
        top10 = logits.topk(10, dim=1).indices
        hits1 += int((top10[:, 0] == target).sum())
        hits10 += int((top10 == target[:, None]).any(1).sum())
        nll_sum += float(nn.functional.cross_entropy(logits, target, reduction="sum"))
        n_pred += len(target)

# ---- Baselines: personal frequency, personal next-step (Markov) --------------
freq = defaultdict(Counter)
trans = defaultdict(Counter)
for s, e in zip(starts, ends):
    seq = tok[s:e]
    t0 = int(np.searchsorted(day[s:e], TRAIN_END_DAY + 1))
    user = int(u[s])
    freq[user].update(seq[:t0].tolist())
    for a, b in zip(seq[:t0 - 1].tolist(), seq[1:t0].tolist()):
        trans[(user, a)][b] += 1

b_hits = {"frequency": [0, 0], "markov": [0, 0]}
for x, y, m, user in zip(test_x.numpy(), test_y.numpy(), test_m.numpy(), test_u.numpy()):
    for prev, target in zip(x[m], y[m]):
        f = [t for t, _ in freq[int(user)].most_common(11) if t != prev][:10]
        mk = [t for t, _ in trans[(int(user), int(prev))].most_common(10)]
        mk = (mk + [t for t in f if t not in mk])[:10]  # fall back to frequency
        for name, ranked in (("frequency", f), ("markov", mk)):
            b_hits[name][0] += bool(ranked) and ranked[0] == target
            b_hits[name][1] += target in ranked

print(f"\n=== Next-computer prediction on {n_pred:,} test logins (days 22–28) ===")
print(f"{'':28s}{'acc@1':>8s}{'acc@10':>8s}")
print(f"{'GRU model':28s}{hits1 / n_pred:8.3f}{hits10 / n_pred:8.3f}")
for name, (h1, h10) in b_hits.items():
    label = "Personal frequency" if name == "frequency" else "Personal Markov (prev->next)"
    print(f"{label:28s}{h1 / n_pred:8.3f}{h10 / n_pred:8.3f}")
print(f"GRU perplexity: {np.exp(nll_sum / n_pred):.1f}  (out of {n_computers:,} computers)")

save_results("gru", {
    "train_days": [1, TRAIN_END_DAY], "test_days": [TRAIN_END_DAY + 1, 28],
    "embedding": 64, "hidden": 256, "learning_rate": 2e-3, "epochs": EPOCHS, "batch": BATCH, "context": CTX,
    "max_windows_per_user": MAX_WINDOWS_PER_USER, "max_test_per_user": MAX_TEST_PER_USER, "seed": 0, "device": DEVICE,
}, {
    "logins_after_collapsing_repeats": int(len(tok)), "training_windows": len(train_x), "test_predictions": n_pred,
    "train_loss_by_epoch": train_losses,
    "accuracy_top_1": {"gru": hits1 / n_pred, **{k: v[0] / n_pred for k, v in b_hits.items()}},
    "accuracy_top_10": {"gru": hits10 / n_pred, **{k: v[1] / n_pred for k, v in b_hits.items()}},
    "perplexity": np.exp(nll_sum / n_pred), "seconds": time.time() - t_start,
})

torch.save(
    {"state_dict": model.state_dict(), "n_users": n_users, "n_computers": n_computers, "ctx": CTX},
    os.path.join(MODEL_DIR, "next_computer_gru.pt"),
)
print(f"\nSaved {MODEL_DIR}/next_computer_gru.pt  (total {time.time() - t_start:.0f}s)")
