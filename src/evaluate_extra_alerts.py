"""
Test extra alerts for attacks that v3 often misses. Uses validation days 28-41 only.

v3 gives low priority to days with fewer than two new computers. Each method below scores
ONLY these days and adds alerts to v3's own alerts. These methods were not part of the
final test. They would need an independent test on days 70 onwards before use.

  night change   change in the number of logins at hours 23 and 0-5 from the user's earlier days
  low affinity   the lowest affinity score that day, if one computer was new to the user
  forest         an Isolation Forest trained on days with fewer than two new computers

Run:    .venv/bin/python src/evaluate_extra_alerts.py
Output: results/evaluation/validation_extra_alerts.json
"""
import json

import numpy as np
import pandas as pd

import evaluate_detectors as ev
from attack_simulation import SCENARIOS
from detection_features import feature_list
from paths import EVALUATION_DIR

OUTPUT = EVALUATION_DIR / "validation_extra_alerts.json"
EXTRA = (0.1, 0.25, 0.5)  # extra alerts, as a percentage of all real user-days
MISSED = ["one new computer", "slow", "familiar computers at night"]


def add_night_change(data):
    """Compare night logins with the user's real earlier days."""
    days = data.days[["u", "day"]].copy()
    days["night"] = data.days["events"] * data.days["night_share"]
    days = days.sort_values(["u", "day"])
    earlier = days.groupby("u")["night"].shift()
    g = earlier.groupby(days["u"])
    days["mean"] = g.expanding().mean().reset_index(level=0, drop=True)
    days["std"] = g.expanding().std().reset_index(level=0, drop=True).fillna(0)
    for rows in (data.train, data.real, data.attacks):
        past = rows[["u", "day"]].merge(days, on=["u", "day"], how="left")
        assert len(past) == len(rows)
        night = rows["events"].to_numpy() * rows["night_share"].to_numpy()
        change = (night - past["mean"].fillna(0).to_numpy()) / (past["std"].to_numpy() + 1)
        # With no history, the change is unknown and gets the lowest priority
        rows["night_change"] = np.where(past["mean"].isna(), -np.inf, change)


def main():
    config = json.loads(ev.CONFIG.read_text())
    data = ev.Data(ev.VALIDATION, ev.VALIDATION_SEEDS)
    add_night_change(data)
    gate = config["settings"]["v3"]["gate"]
    v3 = ev.build("v3", config["settings"]["v3"], data.train)
    limit = config["alert_limits"]["v3"][str(ev.MAIN_LIMIT)]
    real_v3 = ev.break_ties(v3.score(data.real), "v3", 0) > limit
    attack_v3 = ev.break_ties(v3.score(data.attacks), "v3", 1) > limit

    features = feature_list("v3", config["settings"]["v3"]["ownership"]) + ["affinity_min"]
    forest = ev.Forest(data.train[data.train["new_computers"] < gate], features)
    methods = {
        "night change": lambda r: r["night_change"].to_numpy(),
        "low affinity": lambda r: np.where(r["new_computers"] == 1, -r["affinity_min"], -np.inf),
        "forest": lambda r: forest.score(r),
    }

    def recall(caught):
        attacks = data.attacks[["scenario", "seed", "attack"]].assign(caught=caught)
        by_attack = attacks.groupby(["scenario", "seed", "attack"])["caught"].any()
        r = by_attack.groupby("scenario").mean().reindex(SCENARIOS)
        return {**{s: float(r[s]) for s in MISSED}, "average of all nine": float(r.mean())}

    n_days = ev.VALIDATION[1] - ev.VALIDATION[0] + 1
    out = {
        "note": "Validation data only (days 28-41). These methods were not part of the final test and need an "
                "independent test before use.",
        "v3 only": {"real_alerts_per_day": float(real_v3.sum() / n_days), "recall": recall(attack_v3)},
        "v3 plus extra alerts": {},
    }
    real_quiet = (data.real["new_computers"] < gate).to_numpy()
    attack_quiet = (data.attacks["new_computers"] < gate).to_numpy()
    out["share_of_real_days_with_fewer_than_two_new_computers"] = float(real_quiet.mean())
    out["share_of_attacked_days_with_fewer_than_two_new_computers"] = {
        s: float(attack_quiet[(data.attacks["scenario"] == s).to_numpy()].mean()) for s in MISSED}
    for k, (name, method) in enumerate(methods.items()):
        jitter = np.random.default_rng([7, k])
        a = np.where(real_quiet, method(data.real), -np.inf) + jitter.uniform(0, 1e-6, len(data.real))
        b = np.where(attack_quiet, method(data.attacks), -np.inf) + jitter.uniform(0, 1e-6, len(data.attacks))
        for percent in EXTRA:
            extra = np.sort(a)[-round(len(a) * percent / 100) - 1]
            out["v3 plus extra alerts"][f"{name}, +{percent}%"] = {
                "real_alerts_per_day": float((real_v3 | (a > extra)).sum() / n_days),
                "recall": recall(attack_v3 | (b > extra))}

    OUTPUT.write_text(json.dumps(out, indent=1) + "\n")
    rows = {"v3 only": out["v3 only"], **out["v3 plus extra alerts"]}
    print(pd.DataFrame({k: {"alerts/day": v["real_alerts_per_day"], **v["recall"]}
                        for k, v in rows.items()}).T.round(3).to_string())
    print({k: v for k, v in out.items() if k.startswith("share")})


if __name__ == "__main__":
    main()
