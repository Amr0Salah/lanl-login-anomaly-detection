"""
Test whether the GRU's surprise score helps detect simulated attacks.

Surprise is -log(probability) of the next computer. The GRU is trained on days 0-27 and
tested on validation days 28-41. Predictions use only that user's earlier logins. This
experiment is not part of the final test and loads no data after day 41.

For each user-day, the score is the highest surprise for the first visit to each computer
that day. Using only first visits stops busy accounts from getting high scores just because
they log in often. Each attack's score also includes its added computers. The scores for
that day's real logins do not change.

Run:    .venv/bin/python src/evaluate_gru.py   (about 17 minutes on an Apple GPU)
Output: results/evaluation/validation_gru.json
        models/evaluation_gru.pt
"""
import json
import time

import numpy as np
import pandas as pd
import pyarrow.dataset as ds
import torch
import torch.nn as nn

import evaluate_detectors as ev
from attack_simulation import SCENARIOS, AttackSimulator
from detection_features import daily_features, real_rows
from paths import EVALUATION_DIR, EVALUATION_LOGINS, MODEL_DIR

OUTPUT = EVALUATION_DIR / "validation_gru.json"
MODEL = MODEL_DIR / "evaluation_gru.pt"
DAY = 86400
CTX, MAX_WINDOWS, EPOCHS, BATCH = 64, 64, 3, 128  # same settings as train_sequence.py
EXTRA = (0.25, 0.5)
DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"


class NextComputerGRU(nn.Module):
    def __init__(self, emb=64, hidden=256):
        super().__init__()
        self.item = nn.Embedding(ev.N_COMPUTERS, emb, padding_idx=0)  # LANL computer numbers start at 1
        self.user = nn.Embedding(ev.N_USERS, emb)
        self.gru = nn.GRU(2 * emb, hidden, batch_first=True)
        self.out = nn.Linear(hidden, ev.N_COMPUTERS)

    def states(self, x, users):
        ue = self.user(users)[:, None, :].expand(-1, x.shape[1], -1)
        return self.gru(torch.cat([self.item(x), ue], dim=-1))[0]


def load_sequences():
    """Load each user's computers in time order, without back-to-back repeats."""
    t = ds.field("time")
    table = ds.dataset(EVALUATION_LOGINS).to_table(filter=t < (ev.VALIDATION[1] + 1) * DAY)
    time_, u, c = (table[x].to_numpy() for x in ("time", "u", "c"))
    order = np.argsort(u, kind="stable")  # the file is already in time order
    time_, u, c = time_[order], u[order], c[order]
    keep = np.r_[True, (u[1:] != u[:-1]) | (c[1:] != c[:-1])]
    return time_[keep], u[keep], c[keep]


def train(time_, u, c, start):
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    xs, ys, us = [], [], []
    bounds = np.r_[np.flatnonzero(np.r_[True, u[1:] != u[:-1]]), len(u)]
    for s, e in zip(bounds[:-1], bounds[1:]):
        n = int(np.searchsorted(time_[s:e], (ev.TRAIN[1] + 1) * DAY))
        blocks = np.arange(1, n, CTX)
        if len(blocks) > MAX_WINDOWS:
            blocks = rng.choice(blocks, MAX_WINDOWS, replace=False)
        for b in blocks:
            hi = min(b + CTX, n)
            x, y = np.zeros(CTX, np.int64), np.zeros(CTX, np.int64)
            x[:hi - b], y[:hi - b] = c[s + b - 1:s + hi - 1], c[s + b:s + hi]
            xs.append(x); ys.append(y); us.append(u[s])
    xs, ys = torch.tensor(np.array(xs)), torch.tensor(np.array(ys))
    us = torch.tensor(np.array(us, dtype=np.int64))
    model = NextComputerGRU().to(DEVICE)
    optimiser, loss_fn, losses = torch.optim.Adam(model.parameters(), lr=2e-3), nn.CrossEntropyLoss(), []
    for epoch in range(EPOCHS):
        total = count = 0
        for idx in torch.randperm(len(xs)).split(BATCH):
            x, y = xs[idx].to(DEVICE), ys[idx].to(DEVICE)
            mask = y > 0
            loss = loss_fn(model.out(model.states(x, us[idx].to(DEVICE))[mask]), y[mask])
            optimiser.zero_grad(); loss.backward(); optimiser.step()
            total += loss.item() * int(mask.sum()); count += int(mask.sum())
        losses.append(total / count)
        print(f"epoch {epoch + 1}/{EPOCHS}: loss {losses[-1]:.3f} ({time.time() - start:.0f}s)", flush=True)
    torch.save({"state_dict": model.state_dict(), "losses": losses, "windows": len(xs)}, MODEL)
    return model, losses, len(xs)


def surprise(model, contexts, lengths, users, targets):
    """Return -log(probability) for each target. With no earlier logins, the score is 0."""
    out = np.zeros(len(targets))
    rows = np.flatnonzero(lengths > 0)
    model.eval()
    with torch.no_grad():
        for part in np.array_split(rows, max(1, len(rows) // 1024)):
            x = torch.tensor(contexts[part]).to(DEVICE)
            h = model.states(x, torch.tensor(users[part]).to(DEVICE))
            last = torch.tensor(lengths[part] - 1).to(DEVICE)
            logits = model.out(h[torch.arange(len(part), device=DEVICE), last])
            logits[:, 0] = -float("inf")
            y = torch.tensor(targets[part]).to(DEVICE)
            out[part] = nn.functional.cross_entropy(logits, y, reduction="none").cpu().numpy()
    return out


def main():
    start = time.time()
    config = json.loads(ev.CONFIG.read_text())
    time_, u, c = load_sequences()
    print(f"{len(u):,} logins after removing back-to-back repeats ({time.time() - start:.0f}s)", flush=True)
    if MODEL.exists():
        saved = torch.load(MODEL, map_location=DEVICE)
        model = NextComputerGRU().to(DEVICE)
        model.load_state_dict(saved["state_dict"])
        losses, windows = saved["losses"], saved["windows"]
    else:
        model, losses, windows = train(time_, u, c, start)

    user_start = np.searchsorted(u, np.arange(ev.N_USERS + 1))

    # Real user-days
    day = time_ // DAY
    idx = np.flatnonzero(day >= ev.VALIDATION[0])
    visits = pd.DataFrame({"i": idx, "u": u[idx], "day": day[idx], "c": c[idx]}).drop_duplicates(["u", "day", "c"])
    i = visits["i"].to_numpy()
    lengths = np.minimum(CTX, i - user_start[u[i]])
    position = (i - lengths)[:, None] + np.arange(CTX)
    contexts = np.where(np.arange(CTX) < lengths[:, None], c[np.minimum(position, len(c) - 1)], 0).astype(np.int64)
    visits["surprise"] = surprise(model, contexts, lengths, u[i].astype(np.int64), c[i].astype(np.int64))
    real_day = visits.groupby(["u", "day"])["surprise"].max().rename("surprise").reset_index()
    print(f"Real days scored: {len(visits):,} first visits ({time.time() - start:.0f}s)", flush=True)

    # Simulated attacks: the same added logins as in the main comparison
    data = ev.Data(ev.VALIDATION, ev.VALIDATION_SEEDS)
    base = daily_features(real_rows(data.pairs), data.refs)
    simulator = AttackSimulator(data.pairs, base, data.refs, *ev.VALIDATION)
    ctx, lens, users, targets, keys = [], [], [], [], []
    for scenario in SCENARIOS:
        for seed in ev.VALIDATION_SEEDS:
            added = simulator.make(scenario, seed)
            rng = np.random.default_rng([seed, SCENARIOS.index(scenario), 1])
            # Use the first hour with activity and a random second within it
            hour = np.array([int(h & -h).bit_length() - 1 for h in added["hours"]])
            added["time"] = added["day"] * DAY + hour * 3600 + rng.integers(0, 3600, len(added))
            for attack, g in added.sort_values("time").groupby("attack"):
                user, earlier_added = int(g["u"].iloc[0]), []
                a, b = user_start[user], user_start[user + 1]
                for row in g.itertuples():
                    # Real and added logins before this one, in time order
                    end = a + np.searchsorted(time_[a:b], row.time)
                    real = [(int(time_[k]), int(c[k])) for k in range(max(a, end - CTX), end)]
                    past = [x for _, x in sorted(real + earlier_added, key=lambda p: p[0])][-CTX:]
                    ctx.append(past + [0] * (CTX - len(past)))
                    lens.append(len(past)); users.append(user); targets.append(int(row.c))
                    keys.append((scenario, seed, attack, row.day))
                    earlier_added.append((int(row.time), int(row.c)))
    added_scores = pd.DataFrame(keys, columns=["scenario", "seed", "attack", "day"])
    added_scores["added"] = surprise(model, np.array(ctx, np.int64), np.array(lens),
                                     np.array(users, np.int64), np.array(targets, np.int64))
    added_scores = added_scores.groupby(["scenario", "seed", "attack", "day"])["added"].max().reset_index()

    real = data.real.merge(real_day, on=["u", "day"], how="left")
    attacks = data.attacks.merge(real_day, on=["u", "day"], how="left").merge(
        added_scores, on=["scenario", "seed", "attack", "day"], how="left")
    assert len(real) == len(data.real) and len(attacks) == len(data.attacks) and attacks["added"].notna().all()
    real_scores = real["surprise"].fillna(0).to_numpy() + np.random.default_rng(0).uniform(0, 1e-6, len(real))
    attack_scores = np.maximum(attacks["surprise"].fillna(0), attacks["added"]).to_numpy()

    limits = {k: float(np.quantile(real_scores, 1 - k / 100)) for k in ev.LIMITS}
    alone = ev.measure(data.real, real_scores, ev.attack_level(data.attacks, attack_scores), limits)

    # Add surprise alerts to v3, only on days that v3 gives low priority
    v3 = ev.build("v3", config["settings"]["v3"], data.train)
    limit = config["alert_limits"]["v3"][str(ev.MAIN_LIMIT)]
    real_v3 = ev.break_ties(v3.score(data.real), "v3", 0) > limit
    attack_v3 = ev.break_ties(v3.score(data.attacks), "v3", 1) > limit
    gate, n_days = config["settings"]["v3"]["gate"], ev.VALIDATION[1] - ev.VALIDATION[0] + 1
    a = np.where(data.real["new_computers"] < gate, real_scores, -np.inf)
    b = np.where(data.attacks["new_computers"] < gate, attack_scores, -np.inf)

    def recall(caught):
        rows = data.attacks[["scenario", "seed", "attack"]].assign(caught=caught)
        r = rows.groupby(["scenario", "seed", "attack"])["caught"].any().groupby("scenario").mean().reindex(SCENARIOS)
        return {**{s: float(v) for s, v in r.items()}, "average of all nine": float(r.mean())}

    combined = {"v3 only": {"real_alerts_per_day": float(real_v3.sum() / n_days), "recall": recall(attack_v3)}}
    for percent in EXTRA:
        extra = np.sort(a)[-round(len(a) * percent / 100) - 1]
        combined[f"v3 + surprise, +{percent}%"] = {
            "real_alerts_per_day": float((real_v3 | (a > extra)).sum() / n_days),
            "recall": recall(attack_v3 | (b > extra))}

    OUTPUT.write_text(json.dumps({
        "note": "Validation data only (days 28-41). Not part of the final test.",
        "training_windows": windows, "train_loss_by_epoch": losses, "real_first_visits": len(visits),
        "median_surprise": {"real_user_days": float(np.median(real_scores)),
                            "added_computers": added_scores.groupby("scenario")["added"].median().to_dict()},
        "surprise_alone": alone, "combined_with_v3": combined}, indent=1) + "\n")
    print("surprise alone, 0.5% limit:", round(alone["average_recall"]["0.5"], 3),
          "| average ROC-AUC:", round(alone["average_auc"], 3))
    print({s: round(r["0.5"], 3) for s, r in alone["recall"].items()})
    print(pd.DataFrame({k: {"alerts/day": v["real_alerts_per_day"], **v["recall"]}
                        for k, v in combined.items()}).T.round(3).to_string())
    print(f"Saved {OUTPUT} ({time.time() - start:.0f}s)")


if __name__ == "__main__":
    main()
