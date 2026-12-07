"""
CE: evaluate the champion and Rule 2 on the approved benchmark. See docs/MLOPS_PLAN.md, section 5.

  python -m mlops.evaluate --reason "why this run was started" [--output mlops-output]

CE never trains or replaces v3. Rule 2 needs ALS scores, so ALS is trained for each week
using only earlier weeks, as in the final test.

**All detection results use simulated attacks.** Precision, F1 and real-attack detection
rates cannot be reported, because the data has no attack labels.

The benchmark (mlops/config/benchmark.json) sets the days and attack seeds:
  history_days      build user history
  limit_days        set each model's temporary alert limits, using real activity only
  comparison_days   measure recall on simulated attacks, and real alerts

Output: <output>/ce_results.json and ce_summary.md. CT will use the same functions.
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from mlops import ROOT
from mlops import champion as champion_files
from mlops.settings import load as load_settings

import evaluate_detectors as ev
from attack_simulation import SCENARIOS, AttackSimulator
from detection_features import References, add_history, daily_features, real_rows
from paths import PAIR_DAYS

FROZEN = ROOT / "results" / "evaluation" / "frozen_settings.json"
OUTPUT = ROOT / "mlops-output"
CHAMPION = "champion"
RULE_2 = "Rule 2"
SIMULATED = ("All detection results use simulated attacks, not real ones. Days 42-69 were already used "
             "for the final test, so this is a practice benchmark, not an independent test.")
CHANGE_WARNING = 0.2  # standardised difference in a feature's average that is shown as a warning


# ------------------------------------------------------------ data
class Benchmark:
    """Real activity and simulated attacks for the approved benchmark."""

    def __init__(self, pairs, benchmark, affinity):
        """`affinity(u, c, day)` returns ALS scores that use only earlier weeks."""
        last = benchmark["comparison_days"][1]
        pairs = pairs[pairs["day"] <= last]
        if pairs["day"].max() != last:
            raise ValueError(f"there is no data for day {last}")
        self.settings = benchmark
        self.refs = References(pairs)
        base = daily_features(real_rows(pairs), self.refs, affinity)
        self.days = add_history(base)
        self.limit_rows = self.between(benchmark["limit_days"])
        self.real = self.between(benchmark["comparison_days"])
        simulator = AttackSimulator(pairs, base, self.refs, *benchmark["comparison_days"])
        attacks = []
        for scenario in SCENARIOS:
            for seed in benchmark["attack_seeds"]:
                added = simulator.make(scenario, seed)
                simulator.check(scenario, added)
                attacks.append(simulator.features(added, affinity).assign(scenario=scenario, seed=seed))
        self.attacks = pd.concat(attacks, ignore_index=True)

    def between(self, days):
        return self.days[self.days["day"].between(*days)].reset_index(drop=True)

    def percentages(self):
        return [self.settings["alert_limit_percent"], *self.settings["other_alert_limits_percent"]]


class SavedForest(ev.Forest):
    """A saved v3 model. It scores in the same way as a newly trained one, without training again."""

    def __init__(self, saved):
        self.model, self.features, self.gate = saved["model"], saved["features"], saved["minimum_new_computers"]


# ------------------------------------------------------------ measures
def evaluate_model(name, detector, bench, saved_limit=None):
    """Score real activity and attacks, and measure recall, ROC-AUC and real alerts.

    `name` is "v3" for the champion and candidates, or "Rule 2". It sets how equal scores are ordered.
    Temporary alert limits come from the limit days. Returns the results and one row per attack.
    """
    main = bench.settings["alert_limit_percent"]
    if main != ev.MAIN_LIMIT:
        raise ValueError(f"the main alert limit must be {ev.MAIN_LIMIT}%")
    limit_scores = ev.break_ties(detector.score(bench.limit_rows), name, 2)
    limits = {p: float(np.quantile(limit_scores, 1 - p / 100)) for p in bench.percentages()}
    raw = detector.score(bench.real)
    real_scores = ev.break_ties(raw, name, 0)
    attacks = ev.attack_level(bench.attacks, ev.break_ties(detector.score(bench.attacks), name, 1))
    result = ev.measure(bench.real, real_scores, attacks, limits)
    result["limits"] = {str(p): v for p, v in limits.items()}
    if saved_limit is not None:
        per_day = pd.Series(raw > saved_limit).groupby(bench.real["day"]).sum()
        result["alerts_with_saved_limit"] = {"limit": saved_limit, "per_day_average": float(per_day.mean()),
                                             "per_day_highest": int(per_day.max())}
    caught = attacks[["scenario", "seed", "attack", "u"]].assign(caught=attacks["score"] > limits[main])
    return result, caught


def decision_input(result, main):
    """The two results the promotion rules use."""
    return {"recall": {s: result["recall"][s][str(main)] for s in SCENARIOS},
            "alerts_per_day": result["real_alerts"]["per_day_average"]}


def bootstrap(caught, models, samples, level, differences=(), seed=0):
    """Confidence intervals that resample accounts, keeping all of each account's attacks.

    caught       one row per attack, with `u`, `scenario` and a True/False column for each model
    differences  pairs (new, old): intervals for new minus old average recall, in points
    The same resampled accounts are used for every model, so differences are paired.
    """
    users, user_index = np.unique(caught["u"], return_inverse=True)
    scenario_index = caught["scenario"].map(SCENARIOS.index).to_numpy()
    shape = (len(SCENARIOS), len(users))
    size = np.zeros(shape)
    np.add.at(size, (scenario_index, user_index), 1)
    hits = np.zeros((len(models), *shape))
    for k, name in enumerate(models):
        np.add.at(hits[k], (scenario_index, user_index), caught[name].to_numpy(float))
    rng = np.random.default_rng(seed)
    recall = np.full((samples, len(models), len(SCENARIOS)), np.nan)
    for b in range(samples):
        w = np.bincount(rng.integers(0, len(users), len(users)), minlength=len(users))
        n = size @ w
        if (n > 0).all():  # every attack type needs at least one attack
            recall[b] = (hits @ w) / n
    valid = recall[np.isfinite(recall).all(axis=(1, 2))]
    # Exact sums, so the intervals cannot change in the last digit on a different processor
    average = 100 * np.array([[math.fsum(row) / len(row) for row in sample] for sample in valid]).reshape(
        valid.shape[:2])
    tail = (100 - level) / 200

    def interval(x):
        return [float(v) for v in np.quantile(x, [tail, 1 - tail])]

    return {
        "level_percent": level, "samples_used": len(valid), "accounts": len(users),
        "average_recall_points": {m: interval(average[:, k]) for k, m in enumerate(models)},
        "difference_points": {f"{new} minus {old}": interval(average[:, models.index(new)]
                                                              - average[:, models.index(old)])
                              for new, old in differences},
    }


def exact_mean(values):
    """The average of the values that are not missing.

    math.fsum adds without rounding errors, so the result does not depend on the order of the
    additions. numpy's sums can change in the last digit on different processors, which would
    change the results checksum between runs.
    """
    values = values[~np.isnan(values)]
    return math.fsum(values) / len(values) if len(values) else math.nan


def exact_spread(values):
    """The standard deviation of the values that are not missing, using exact sums."""
    values = values[~np.isnan(values)]
    if not len(values):
        return math.nan
    mean = math.fsum(values) / len(values)
    return math.sqrt(math.fsum((values - mean) ** 2) / len(values))


def data_changes(bench, features, training_days):
    """Compare each feature's average and missing values with the training days. Warnings only."""
    train, now = bench.between(training_days), bench.real
    rows = {}
    for f in features:
        a, b = train[f].to_numpy(float), now[f].to_numpy(float)
        before, after, spread = exact_mean(a), exact_mean(b), exact_spread(a)
        rows[f] = {
            "training_average": before, "comparison_average": after,
            "standardised_difference": (after - before) / spread if spread > 0 else 0.0,
            "training_missing_share": float(np.isnan(a).mean()), "comparison_missing_share": float(np.isnan(b).mean()),
        }
    warnings = [f for f, r in rows.items() if abs(r["standardised_difference"]) >= CHANGE_WARNING
                or r["comparison_missing_share"] > r["training_missing_share"]]
    return {"features": rows, "warnings": warnings, "warning_level": CHANGE_WARNING}


def rule_2_note(results, main):
    """Say clearly if Rule 2 scores higher than the champion. This never decides a promotion."""
    a = results[CHAMPION]["average_recall"][str(main)]
    b = results[RULE_2]["average_recall"][str(main)]
    if b > a:
        return f"Rule 2 scored higher than the champion: {100 * b:.1f}% compared with {100 * a:.1f}% average recall."
    return f"Rule 2 did not score higher than the champion: {100 * b:.1f}% compared with {100 * a:.1f}%."


def results_checksum(output):
    """A checksum of the results only, so two runs can be compared. The reason and run link are left out."""
    kept = {k: v for k, v in output.items() if k not in ("reason", "run_link", "code_commit", "seconds")}
    return hashlib.sha256(json.dumps(kept, sort_keys=True).encode()).hexdigest()


# ------------------------------------------------------------ CE run
def summary_table(output):
    main = str(output["benchmark"]["alert_limit_percent"])
    res = output["results"]
    lines = [
        "## CE: champion evaluation", "",
        f"**{SIMULATED}**", "",
        f"Benchmark `{output['benchmark']['id']}`. Champion {output['champion']['champion_version']} "
        f"(`{output['champion']['model_sha256'][:12]}`). Reason: {output['reason']}", "",
        f"| Attack type | Champion recall | Rule 2 recall |", "|---|---:|---:|",
        *(f"| {s} | {100 * res[CHAMPION]['recall'][s][main]:.1f}% | {100 * res[RULE_2]['recall'][s][main]:.1f}% |"
          for s in SCENARIOS),
        f"| **Average** | **{100 * res[CHAMPION]['average_recall'][main]:.1f}%** | "
        f"**{100 * res[RULE_2]['average_recall'][main]:.1f}%** |", "",
        "| Measure | Champion | Rule 2 |", "|---|---:|---:|",
        *(f"| Average recall, {p}% limit | {100 * res[CHAMPION]['average_recall'][p]:.1f}% | "
          f"{100 * res[RULE_2]['average_recall'][p]:.1f}% |" for p in res[CHAMPION]["average_recall"] if p != main),
        f"| Average ROC-AUC | {res[CHAMPION]['average_auc']:.3f} | {res[RULE_2]['average_auc']:.3f} |",
        *(f"| {label} | {res[CHAMPION]['real_alerts'][key]:{fmt}} | {res[RULE_2]['real_alerts'][key]:{fmt}} |"
          for label, key, fmt in (("Real alerts per day", "per_day_average", ".1f"),
                                  ("Most real alerts on one day", "per_day_highest", "d"),
                                  ("Share of alerts from users with 3 or more alerts", "share_from_repeat_users", ".1%"),
                                  ("Share of alerts from routine accounts", "share_from_routine_accounts", ".1%"))),
        "",
    ]
    saved = res[CHAMPION]["alerts_with_saved_limit"]
    ci = output["confidence_intervals"]
    low, high = ci["average_recall_points"][CHAMPION]
    lines += [
        f"With its saved alert limit, the champion creates {saved['per_day_average']:.1f} real alerts per day "
        f"(highest {saved['per_day_highest']}). The table uses temporary limits from days "
        f"{output['benchmark']['limit_days'][0]}-{output['benchmark']['limit_days'][1]}.", "",
        f"Champion average recall, {ci['level_percent']}% interval: {low:.1f} to {high:.1f}%. "
        f"{output['rule_2']}", "",
        "Data changes: " + (", ".join(output["data_changes"]["warnings"]) or "none above the warning level")
        + ". These are warnings only.", "",
        f"Results checksum: `{output['results_sha256']}`", "",
    ]
    return "\n".join(lines)


def compare(bench, champion, details, rule_2, settings, reason, data_sha256):
    """Evaluate the champion and Rule 2 on the same real days and attacks. Returns the CE output."""
    benchmark, rules = settings["benchmark"], settings["promotion"]
    main = benchmark["alert_limit_percent"]
    results, caught = {}, None
    for name, detector, ties, saved in ((CHAMPION, champion, "v3", details["alert_limit"]),
                                        (RULE_2, rule_2, RULE_2, None)):
        results[name], attacks = evaluate_model(ties, detector, bench, saved)
        if caught is None:
            caught = attacks.drop(columns="caught")
        if not caught[["scenario", "seed", "attack", "u"]].equals(attacks[["scenario", "seed", "attack", "u"]]):
            raise RuntimeError("the models were not scored on the same attacks")
        caught[name] = attacks["caught"].to_numpy()

    sizes = caught.groupby(["scenario", "seed", "attack"], as_index=False)["u"].first()
    output = {
        "kind": "CE",
        "reason": reason,
        "note": SIMULATED,
        "benchmark": benchmark,
        "champion": {k: details[k] for k in ("champion_version", "model_version", "model_sha256")},
        "data_sha256": data_sha256,
        "user_days": {"limit": len(bench.limit_rows), "comparison": len(bench.real)},
        "attacks": sizes.groupby("scenario").size().reindex(SCENARIOS).astype(int).to_dict(),
        "attacked_accounts": sizes.groupby("scenario")["u"].nunique().reindex(SCENARIOS).astype(int).to_dict(),
        "results": results,
        "decision_input": {name: decision_input(results[name], main) for name in results},
        "confidence_intervals": bootstrap(caught, [CHAMPION, RULE_2], benchmark["bootstrap_samples"],
                                          rules["confidence_level_percent"], [(CHAMPION, RULE_2)]),
        "rule_2": rule_2_note(results, main),
        "data_changes": data_changes(bench, champion.features, details["training_days"]),
        "five_seeds": "Not run by CE. The champion always uses seed 0. CT reports five seeds for each candidate.",
    }
    output["results_sha256"] = results_checksum(output)
    return output


def run(reason, folder=OUTPUT):
    """Run CE on the real data. Only use this with the champion on `main`."""
    start = time.time()
    model, details, data = champion_files.load_trusted("CE")
    settings = load_settings()
    frozen = json.loads(FROZEN.read_text())

    pairs = pd.read_parquet(PAIR_DAYS)
    last = settings["benchmark"]["comparison_days"][1]
    bench = Benchmark(pairs, settings["benchmark"], ev.WeeklyAffinity(pairs, last))
    print(f"Data ready ({time.time() - start:.0f}s): {len(bench.limit_rows):,} limit and {len(bench.real):,} "
          f"comparison user-days, {len(bench.attacks):,} attacked user-days", flush=True)

    rule_2 = ev.build(RULE_2, frozen["settings"][RULE_2], None)
    output = compare(bench, SavedForest(model), details, rule_2, settings, reason, data["sha256"])
    output["code_commit"] = os.environ.get("GITHUB_SHA") or subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if os.environ.get("GITHUB_RUN_ID"):
        output["run_link"] = (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}"
                              f"/actions/runs/{os.environ['GITHUB_RUN_ID']}")
    output["seconds"] = round(time.time() - start)

    # CE must never change the champion
    if champion_files.checks.champion() or (
            champion_files.checks.checksum(champion_files.FOLDER / "model.joblib") != details["model_sha256"]):
        raise RuntimeError("the champion changed during CE")

    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ce_results.json").write_text(json.dumps(output, indent=1) + "\n")
    report = summary_table(output)
    (folder / "ce_summary.md").write_text(report)
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(report)
    print(f"Saved {folder / 'ce_results.json'} ({output['seconds']}s)")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reason", required=True, help="why this run was started (public)")
    parser.add_argument("--output", default=str(OUTPUT), help="folder for the results")
    args = parser.parse_args()
    reason = " ".join(args.reason.split())
    if not reason or len(reason) > 300:
        sys.exit("Stopped: the reason must be 1 to 300 characters")
    run(reason, Path(args.output))


if __name__ == "__main__":
    main()
