"""
Run extra checks on validation days 28-41. See docs/EVALUATION_PLAN.md, section 8.

These checks help explain the results. They CANNOT change the saved settings.
They do not load any data after day 41.

Run:    .venv/bin/python src/evaluate_checks.py
Output: results/evaluation/validation_checks.json
"""
import json
import time

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

import evaluate_detectors as ev
from attack_simulation import SCENARIOS
from detection_features import feature_list
from paths import EVALUATION_DIR

OUTPUT = EVALUATION_DIR / "validation_checks.json"
MAIN = str(ev.MAIN_LIMIT)
GROUPS = {
    "activity": ["log_events", "hours_active", "night_share", "hub_share"],
    "computers used": ["dev_computers", "computers_vs_own_avg"],
    "new computers": ["dev_new_computers", "new_vs_own_avg"],
    "new computers with 1-2 logins": ["dev_new_single_touch"],
    "likely owner": ["dev_new_foreign", "dev_new_unknown_owner", "dev_owner_strength"],
    "new to the network": ["dev_new_to_network"],
    "no earlier routine access": ["dev_new_unmanaged"],
}
ROUTINE_LIMITS = (1, 5, 10)  # percentage of real user-days from routine accounts


def summary(result):
    return {"average_recall": result["average_recall"][MAIN],
            "recall": {s: result["recall"][s][MAIN] for s in SCENARIOS},
            "share_from_repeat_users": result["real_alerts"]["share_from_repeat_users"],
            "share_from_routine_accounts": result["real_alerts"]["share_from_routine_accounts"]}


def routine_detectors(data, settings):
    """Compare detectors on routine accounts only, using the same share of their real days."""
    train = data.train[data.train["routine"]]
    real = data.real[data.real["routine"]]
    attacks = data.attacks[data.attacks["scenario"] == "routine account"]
    features = feature_list("v2", settings["v3"]["ownership"])
    detectors = {name: ev.build(name, settings[name], data.train) for name in ("v1", "v2", "v3", "Rule 1", "Rule 2")}
    detectors["separate: forest trained on routine accounts"] = ev.Forest(train, features, max_samples="auto")
    detectors["separate: change in new computers"] = ev.Rule("dev_new_computers")
    detectors["separate: change in new computers with another likely owner"] = ev.Rule("dev_new_foreign")
    out = {"training_user_days": len(train), "real_user_days": len(real), "real_accounts": int(real["u"].nunique()),
           "attacks": len(attacks), "attacked_accounts": int(attacks["u"].nunique()), "recall": {}}
    for k, (name, detector) in enumerate(detectors.items()):
        jitter = np.random.default_rng([99, k])
        a = detector.score(real) + jitter.uniform(0, 1e-6, len(real))
        b = detector.score(attacks) + jitter.uniform(0, 1e-6, len(attacks))
        out["recall"][name] = {str(p): float((b > np.quantile(a, 1 - p / 100)).mean()) for p in ROUTINE_LIMITS}
    return out


def main():
    start = time.time()
    config = json.loads(ev.CONFIG.read_text())
    settings = config["settings"]
    data = ev.Data(ev.VALIDATION, ev.VALIDATION_SEEDS)
    out = {"note": "Validation data only (days 28-41). These checks did not change the saved settings."}

    v3 = settings["v3"]
    features = feature_list("v3", v3["ownership"])

    def run(detector, name="v3", on=data, **kwargs):
        return summary(ev.evaluate(name, detector, on, **kwargs)[0])

    out["baseline_v3"] = run(ev.Forest(data.train, features, gate=v3["gate"]))

    out["model_seeds"] = {}
    for name in ("v1", "v2", "v3", "UEBA"):
        columns = config["features"][name]
        rows = [run(ev.Forest(data.train, columns, gate=settings[name].get("gate", 0),
                              max_samples="auto" if name == "UEBA" else 4096, seed=seed), name)
                for seed in range(5)]
        scores = [r["average_recall"] for r in rows]
        out["model_seeds"][name] = {"average_recall": scores, "lowest": min(scores), "highest": max(scores)}
    print(f"Model seeds done ({time.time() - start:.0f}s)", flush=True)

    out["without_feature_group"] = {}
    for group, names in GROUPS.items():
        kept = [f for f in features if f not in names]
        if len(kept) < len(features):
            result = run(ev.Forest(data.train, kept, gate=v3["gate"]))
            result["change"] = result["average_recall"] - out["baseline_v3"]["average_recall"]
            out["without_feature_group"][group] = result

    forest = ev.Forest(data.train, features)
    out["minimum_new_computers"] = {str(g): run(forest, gate=g) for g in (0, 1, 2, 3)}

    out["feature_shift"] = {
        f: {"training_mean": float(data.train[f].mean()), "validation_mean": float(data.real[f].mean()),
            "ks_statistic": float(ks_2samp(data.train[f], data.real[f]).statistic)} for f in features}
    out["ownership_shift"] = {}
    for label, rows in (("training", data.train), ("validation", data.real)):
        total = rows["new_foreign"].sum() + rows["new_unknown_owner"].sum()
        out["ownership_shift"][label] = {"new_non_hub_pairs": int(total),
                                         "another_likely_owner": float(rows["new_foreign"].sum() / total),
                                         "unknown_owner": float(rows["new_unknown_owner"].sum() / total)}

    out["routine_accounts"] = routine_detectors(data, settings)
    print(f"Features and routine accounts done ({time.time() - start:.0f}s)", flush=True)

    out["ownership_limits"] = {"at least 10 logins, over 50%": out["baseline_v3"]}
    for logins, share in ((5, 0.5), (20, 0.5), (10, 0.8)):
        other = ev.Data(ev.VALIDATION, ev.VALIDATION_SEEDS, min_logins=logins, min_share=share)
        detector = ev.Forest(other.train, features, gate=v3["gate"])
        out["ownership_limits"][f"at least {logins} logins, over {share:.0%}"] = run(detector, on=other)

    OUTPUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"v3 average recall: {out['baseline_v3']['average_recall']:.3f}")
    print(pd.Series({k: v["change"] for k, v in out["without_feature_group"].items()}).round(3).to_string())
    for key in ("minimum_new_computers", "ownership_limits"):
        print(key, {k: round(v["average_recall"], 3) for k, v in out[key].items()})
    print("model seeds", {k: (round(v["lowest"], 3), round(v["highest"], 3)) for k, v in out["model_seeds"].items()})
    print("ownership", out["ownership_shift"])
    print("largest feature shifts", sorted(((round(v["ks_statistic"], 3), k) for k, v in out["feature_shift"].items()),
                                           reverse=True)[:4])
    r = out["routine_accounts"]
    print({k: r[k] for k in ("training_user_days", "real_user_days", "real_accounts", "attacks", "attacked_accounts")})
    print(pd.DataFrame(r["recall"]).T.round(3).to_string())
    print(f"Saved {OUTPUT} ({time.time() - start:.0f}s)")


if __name__ == "__main__":
    main()
