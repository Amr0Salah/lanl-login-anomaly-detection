"""
Compare the detectors using docs/EVALUATION_PLAN.md.

  .venv/bin/python src/evaluate_detectors.py select   choose settings on validation days 28-41
  .venv/bin/python src/evaluate_detectors.py test     run the final test once on days 42-69

`select` does not load any data after day 41. `test` uses the settings saved by `select`.
It runs only if those settings and the evaluation code are committed, and only if there
are no saved final test results.

Output: results/evaluation/
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time

import numpy as np
import pandas as pd
import sklearn
from scipy import sparse
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler

from attack_simulation import SCENARIOS, AttackSimulator
from detection_features import (AFFINITY_LIMITS, OWNERSHIP, References, add_history, daily_features, feature_list,
                                low_affinity, real_rows, ueba_features)
from lanl_common import train_als
from paths import EVALUATION_DIR, MODEL_DIR, PAIR_DAYS, PROJECT_ROOT

TRAIN = (7, 27)
VALIDATION, VALIDATION_SEEDS = (28, 41), range(100, 110)
TEST, TEST_SEEDS = (42, 69), range(1000, 1020)
LIMITS = (0.1, 0.5, 1.0)         # alert limits, as a percentage of real user-days
MAIN_LIMIT = 0.5
CLOSE = 0.01                     # options this close to the best result are treated as similar
BOOTSTRAPS = 2000
N_USERS, N_COMPUTERS = 11363, 22285  # full dataset size + 1, so ALS starts the same way in every run
GATES = (0, 1, 2)
NEIGHBOURS = (20, 50, 100)
LOF_ROWS = 20_000
CONFIG = EVALUATION_DIR / "frozen_settings.json"
TEST_OUTPUT = EVALUATION_DIR / "final_test.json"
DETECTORS = ["v1", "v2", "v3", "UEBA", "Rule 1", "Rule 2", "LOF"]
FROZEN_CODE = ["src/detection_features.py", "src/attack_simulation.py", "src/evaluate_detectors.py",
               "src/lanl_common.py", "docs/EVALUATION_PLAN.md"]


# ------------------------------------------------------------ data
class WeeklyAffinity:
    """ALS affinity scores. Each week uses a model trained only on earlier weeks."""

    def __init__(self, pairs, last_day):
        self.models = {}
        for week in range(1, last_day // 7 + 1):
            path = MODEL_DIR / f"evaluation_als_week_{week}.npz"
            past = pairs[pairs["day"] < week * 7]
            if path.exists() and int(np.load(path)["logins"]) == int(past["n"].sum()):
                saved = np.load(path)
                self.models[week] = saved["X"], saved["Y"]
                continue
            total = past.groupby(["u", "c"])["n"].sum()
            counts = sparse.csr_matrix(
                (total.to_numpy(float), (total.index.get_level_values(0), total.index.get_level_values(1))),
                shape=(N_USERS, N_COMPUTERS))
            X, Y = train_als(counts, verbose=False)
            np.savez(path, X=X, Y=Y, logins=int(past["n"].sum()))
            self.models[week] = X, Y

    def __call__(self, u, c, day):
        out = np.zeros(len(u))
        for week in np.unique(day // 7):
            if week in self.models:  # there is no earlier week for days 0-6
                rows = day // 7 == week
                X, Y = self.models[week]
                out[rows] = (X[u[rows]] * Y[c[rows]]).sum(axis=1)
        return out


class Data:
    """Real activity up to the last day of a period, with simulated attacks in that period."""

    def __init__(self, period, seeds, **owner_rules):
        self.period = period
        self.pairs = pd.read_parquet(PAIR_DAYS, filters=[("day", "<=", period[1])])
        assert self.pairs["day"].max() == period[1]
        self.refs = References(self.pairs, **owner_rules)
        self.affinity = WeeklyAffinity(self.pairs, period[1])
        base = daily_features(real_rows(self.pairs), self.refs, self.affinity)
        self.days = add_history(base)
        self.train = self.days[self.days["day"].between(*TRAIN)].reset_index(drop=True)
        self.real = self.days[self.days["day"].between(*period)].reset_index(drop=True)
        simulator = AttackSimulator(self.pairs, base, self.refs, *period)
        attacks = []
        for scenario in SCENARIOS:
            for seed in seeds:
                added = simulator.make(scenario, seed)
                simulator.check(scenario, added)
                attacks.append(simulator.features(added, self.affinity).assign(scenario=scenario, seed=seed))
        self.attacks = pd.concat(attacks, ignore_index=True)


# ------------------------------------------------------------ detectors
class Forest:
    def __init__(self, train, features, gate=0, max_samples=4096, seed=0):
        self.features, self.gate = features, gate
        self.model = IsolationForest(n_estimators=300, max_samples=max_samples, random_state=seed,
                                     n_jobs=-1).fit(train[features].to_numpy())

    def score(self, rows, gate=None):
        gate = self.gate if gate is None else gate
        return (-self.model.score_samples(rows[self.features].to_numpy())
                - 10 * (rows["new_computers"].to_numpy() < gate))


class Rule:
    def __init__(self, feature):
        self.features = [feature]

    def score(self, rows):
        return rows[self.features[0]].to_numpy(float)


class LOF:
    def __init__(self, train, features, neighbours):
        self.features = features
        sample = train.iloc[np.random.default_rng(0).permutation(len(train))[:LOF_ROWS]]
        self.scaler = StandardScaler().fit(sample[features].to_numpy())
        self.model = LocalOutlierFactor(n_neighbors=neighbours, novelty=True, n_jobs=-1).fit(
            self.scaler.transform(sample[features].to_numpy()))

    def score(self, rows):
        return -self.model.score_samples(self.scaler.transform(rows[self.features].to_numpy()))


def build(name, settings, train):
    if name in ("v1", "v2", "v3"):
        return Forest(train, feature_list(name, settings["ownership"]), gate=settings.get("gate", 0))
    if name == "UEBA":
        return Forest(train, ueba_features(settings["affinity_limit"]), max_samples="auto")
    if name == "Rule 1":
        return Rule("new_computers")
    if name == "Rule 2":
        return Rule(low_affinity(settings["affinity_limit"]))
    return LOF(train, feature_list("v3", settings["ownership"]), settings["neighbours"])


# ------------------------------------------------------------ measures
def break_ties(scores, name, part):
    """Add a tiny random amount, so equal scores are ordered the same way in every run."""
    return scores + np.random.default_rng([DETECTORS.index(name), part]).uniform(0, 1e-6, len(scores))


def attack_level(attacks, scores):
    """Return one row per attack, using the highest score from its attacked days."""
    return attacks[["scenario", "seed", "attack", "u"]].assign(score=scores).groupby(
        ["scenario", "seed", "attack", "u"], as_index=False)["score"].max()


def measure(real, real_scores, attacks, limits):
    """Measure recall, ROC-AUC and real alerts. `limits` maps percentages to score limits."""
    out = {"recall": {}, "auc": {}}
    for scenario, g in attacks.groupby("scenario"):
        out["recall"][scenario] = {str(k): float((g["score"] > v).mean()) for k, v in limits.items()}
        labels = np.r_[np.zeros(len(real_scores)), np.ones(len(g))]
        out["auc"][scenario] = float(roc_auc_score(labels, np.r_[real_scores, g["score"]]))
    out["average_recall"] = {str(k): float(np.mean([r[str(k)] for r in out["recall"].values()])) for k in limits}
    out["average_auc"] = float(np.mean(list(out["auc"].values())))
    alerts = real[real_scores > limits[MAIN_LIMIT]]
    first, last = int(real["day"].min()), int(real["day"].max())
    per_day = alerts["day"].value_counts().reindex(range(first, last + 1), fill_value=0)
    per_user = alerts["u"].value_counts()
    out["real_alerts"] = {
        "alerts": len(alerts), "share_of_user_days": len(alerts) / len(real),
        "per_day_average": float(per_day.mean()), "per_day_highest": int(per_day.max()),
        "users": int(len(per_user)), "most_from_one_user": int(per_user.max()) if len(per_user) else 0,
        "share_from_repeat_users": float(per_user[per_user >= 3].sum() / max(len(alerts), 1)),
        "share_from_routine_accounts": float(alerts["routine"].mean()) if len(alerts) else 0.0,
    }
    return out


def evaluate(name, detector, data, limits=None, **kwargs):
    real_scores = break_ties(detector.score(data.real, **kwargs), name, 0)
    attacks = attack_level(data.attacks, break_ties(detector.score(data.attacks, **kwargs), name, 1))
    if limits is None:
        limits = {k: float(np.quantile(real_scores, 1 - k / 100)) for k in LIMITS}
    return measure(data.real, real_scores, attacks, limits), limits, real_scores, attacks


def choose(options):
    """Apply section 7 of the plan. `options` must be in the order listed in the plan."""
    best = max(o["average_recall_main"] for o in options)
    close = [o for o in options if best - o["average_recall_main"] <= CLOSE]
    return min(close, key=lambda o: (o["n_features"], o["share_from_repeat_users"], options.index(o)))


# ------------------------------------------------------------ stage 1: choose settings
def option_row(name, settings, detector, result):
    return {
        "detector": name, "settings": settings, "n_features": len(detector.features),
        "average_recall_main": result["average_recall"][str(MAIN_LIMIT)],
        "share_from_repeat_users": result["real_alerts"]["share_from_repeat_users"],
        "share_from_routine_accounts": result["real_alerts"]["share_from_routine_accounts"],
        **{f"recall: {s}": result["recall"][s][str(MAIN_LIMIT)] for s in SCENARIOS},
    }


def select():
    start = time.time()
    if CONFIG.exists():
        sys.exit(f"Stopped: {CONFIG} already exists. Choices must not be changed after they are saved.")
    data = Data(VALIDATION, VALIDATION_SEEDS)
    print(f"Data ready ({time.time() - start:.0f}s): {len(data.train):,} training and {len(data.real):,} "
          f"validation user-days, {len(data.attacks):,} attacked user-days", flush=True)

    options = {name: [] for name in DETECTORS}

    def add(name, settings, detector, **kwargs):
        result, *_ = evaluate(name, detector, data, **kwargs)
        options[name].append(option_row(name, settings, detector, result))

    for ownership in OWNERSHIP:
        for name in ("v1", "v2"):
            add(name, {"ownership": ownership}, build(name, {"ownership": ownership}, data.train))
        forest = build("v3", {"ownership": ownership}, data.train)
        for gate in GATES:
            add("v3", {"ownership": ownership, "gate": gate}, forest, gate=gate)
    for limit in AFFINITY_LIMITS:
        for name in ("UEBA", "Rule 2"):
            add(name, {"affinity_limit": limit}, build(name, {"affinity_limit": limit}, data.train))
    add("Rule 1", {}, build("Rule 1", {}, data.train))
    chosen = {name: choose(options[name]) for name in DETECTORS if name != "LOF"}
    for k in NEIGHBOURS:  # LOF uses v3's chosen features
        settings = {"ownership": chosen["v3"]["settings"]["ownership"], "neighbours": k}
        add("LOF", settings, build("LOF", settings, data.train))
    chosen["LOF"] = choose(options["LOF"])
    main = choose([chosen[v] for v in ("v1", "v2", "v3")])["detector"]
    print(f"Options compared ({time.time() - start:.0f}s)", flush=True)

    # Use the saved settings to calculate the final validation results and alert limits
    results, limits = {}, {}
    for name in DETECTORS:
        results[name], limits[name], *_ = evaluate(name, build(name, chosen[name]["settings"], data.train), data)
    sizes = data.attacks.groupby(["scenario", "seed", "attack"], as_index=False)["u"].first()

    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame([{**o, "settings": json.dumps(o["settings"]), "chosen": o is chosen[o["detector"]]}
                          for rows in options.values() for o in rows])
    table.round(4).to_csv(EVALUATION_DIR / "validation_options.csv", index=False)
    (EVALUATION_DIR / "validation.json").write_text(json.dumps({
        "period": VALIDATION, "seeds": list(VALIDATION_SEEDS),
        "training_user_days": len(data.train), "real_user_days": len(data.real),
        "attacks": sizes.groupby("scenario").size().reindex(SCENARIOS).astype(int).to_dict(),
        "attacked_accounts": sizes.groupby("scenario")["u"].nunique().reindex(SCENARIOS).astype(int).to_dict(),
        "results": results}, indent=1) + "\n")
    CONFIG.write_text(json.dumps({
        "main_model": main,
        "settings": {name: chosen[name]["settings"] for name in DETECTORS},
        "features": {name: build_features(name, chosen[name]["settings"]) for name in DETECTORS},
        "alert_limits": {name: {str(k): v for k, v in limits[name].items()} for name in DETECTORS},
        "scikit_learn": sklearn.__version__, "numpy": np.__version__,
        "code_sha256": {f: file_hash(f) for f in FROZEN_CODE},
    }, indent=1) + "\n")

    show = table[table["chosen"]].set_index("detector").loc[DETECTORS]
    print(show[["settings", "n_features", "average_recall_main", "share_from_repeat_users"]].round(3).to_string())
    print(f"Main model: {main}. Saved {CONFIG} ({time.time() - start:.0f}s)")


def build_features(name, settings):
    if name in ("v1", "v2", "v3", "LOF"):
        return feature_list("v3" if name == "LOF" else name, settings["ownership"])
    if name == "UEBA":
        return ueba_features(settings["affinity_limit"])
    return ["new_computers"] if name == "Rule 1" else [low_affinity(settings["affinity_limit"])]


def file_hash(name):
    return hashlib.sha256((PROJECT_ROOT / name).read_bytes()).hexdigest()


# ------------------------------------------------------------ stage 2: final test
def bootstrap(caught, main):
    """Resample accounts, including all their attacks. `caught` has one row per attack."""
    users, user_index = np.unique(caught["u"], return_inverse=True)
    scenario_index = caught["scenario"].map(SCENARIOS.index).to_numpy()
    shape = (len(SCENARIOS), len(users))
    size = np.zeros(shape)
    np.add.at(size, (scenario_index, user_index), 1)
    hits = np.zeros((len(DETECTORS), *shape))
    for k, name in enumerate(DETECTORS):
        np.add.at(hits[k], (scenario_index, user_index), caught[name].to_numpy(float))
    rng = np.random.default_rng(0)
    recall = np.full((BOOTSTRAPS, len(DETECTORS), len(SCENARIOS)), np.nan)
    for b in range(BOOTSTRAPS):
        w = np.bincount(rng.integers(0, len(users), len(users)), minlength=len(users))
        n = size @ w
        if (n > 0).all():
            recall[b] = (hits @ w) / n
    valid = recall[np.isfinite(recall).all(axis=(1, 2))]
    average = valid.mean(axis=2)
    m = DETECTORS.index(main)

    def interval(x):
        return [float(v) for v in np.quantile(x, [0.025, 0.975])]

    return {
        "samples_used": len(valid), "accounts": len(users),
        "average_recall": {d: interval(average[:, k]) for k, d in enumerate(DETECTORS)},
        "scenario_recall": {d: {s: interval(valid[:, k, j]) for j, s in enumerate(SCENARIOS)}
                            for k, d in enumerate(DETECTORS)},
        "main_minus_other": {d: interval(average[:, m] - average[:, k])
                             for k, d in enumerate(DETECTORS) if d != main},
    }


def committed(*names):
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", *names], cwd=PROJECT_ROOT, capture_output=True)
    changed = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *names], cwd=PROJECT_ROOT)
    return tracked.returncode == 0 and changed.returncode == 0


def test():
    start = time.time()
    if TEST_OUTPUT.exists():
        sys.exit("Stopped: the final test has already been run")
    if not CONFIG.exists():
        sys.exit("Stopped: choose the settings first")
    if not committed(str(CONFIG.relative_to(PROJECT_ROOT)), *FROZEN_CODE):
        sys.exit("Stopped: commit the saved settings, plan and evaluation code before the final test")
    config = json.loads(CONFIG.read_text())
    changed = [f for f, value in config["code_sha256"].items() if file_hash(f) != value]
    if changed:
        sys.exit(f"Stopped: changed since the settings were chosen: {changed}")

    data = Data(TEST, TEST_SEEDS)
    results, own_limit, caught = {}, {}, None
    for name in DETECTORS:
        detector = build(name, config["settings"][name], data.train)
        assert detector.features == config["features"][name]
        limits = {k: config["alert_limits"][name][str(k)] for k in LIMITS}
        results[name], _, real_scores, attacks = evaluate(name, detector, data, limits)
        now = {k: float(np.quantile(real_scores, 1 - k / 100)) for k in LIMITS}
        own_limit[name] = measure(data.real, real_scores, attacks, now)["average_recall"]
        if caught is None:
            caught = attacks[["scenario", "seed", "attack", "u"]].copy()
        assert caught[["scenario", "seed", "attack", "u"]].equals(attacks[["scenario", "seed", "attack", "u"]])
        caught[name] = attacks["score"] > limits[MAIN_LIMIT]

    main = config["main_model"]
    output = {
        "period": TEST, "seeds": list(TEST_SEEDS), "main_model": main,
        "training_user_days": len(data.train), "real_user_days": len(data.real),
        "attacks": caught.groupby("scenario").size().reindex(SCENARIOS).astype(int).to_dict(),
        "attacked_accounts": caught.groupby("scenario")["u"].nunique().reindex(SCENARIOS).astype(int).to_dict(),
        "results": results,
        "average_recall_with_test_period_limits": own_limit,
        "confidence_intervals_95": bootstrap(caught, main),
    }
    TEST_OUTPUT.write_text(json.dumps(output, indent=1) + "\n")
    caught.to_csv(EVALUATION_DIR / "final_test_attacks.csv", index=False)
    print(pd.DataFrame({d: {"average recall, 0.5% limit": r["average_recall"]["0.5"],
                            "average ROC-AUC": r["average_auc"],
                            "real alerts per day": r["real_alerts"]["per_day_average"]}
                        for d, r in results.items()}).T.round(3).to_string())
    print(f"Saved {TEST_OUTPUT} ({time.time() - start:.0f}s)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["select", "test"])
    {"select": select, "test": test}[parser.parse_args().stage]()
