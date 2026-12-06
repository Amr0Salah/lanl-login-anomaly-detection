"""
Create champion 1 from the published v3, and check that it gives the same scores.

  python -m mlops.champion create    save the published v3 as champion 1 (run once, on the maintainer's computer)
  python -m mlops.champion compare   load the champion and check its scores against model.json

Both commands load a model, so they must only be used with trusted files: the published
v3 on the maintainer's computer, or the champion on `main`. Pull request checks never run them.

The score check uses days 42-69, the days the published v3 scored for alerts. It compares a
checksum of every score, the number of alerts, and the alert IDs in results/alerts/alerts.csv.
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

from mlops import ROOT, checks
from mlops import data as data_release
from mlops.settings import SettingsError, read_json

PUBLISHED = ROOT / "models" / "v3_detector.joblib"
FOLDER = ROOT / "models" / "champion"
ALERTS = ROOT / "results" / "alerts" / "alerts.csv"
FROZEN = ROOT / checks.FROZEN_SETTINGS
SCORE_DAYS = (42, 69)
ALERT_LIMIT_DAYS = (28, 41)
COMPRESSION = 3
DECIMALS = 10
PACKAGES = ("numpy", "pandas", "scipy", "pyarrow", "scikit-learn", "joblib")


def score(saved, first=SCORE_DAYS[0], last=SCORE_DAYS[1]):
    """Score every real user-day in the period, in the same way as src/score_days.py."""
    import score_days  # loads the project's feature code

    _, _, days = score_days.build_days(last)
    rows = days[days["day"].between(first, last)].sort_values(["day", "u"]).reset_index(drop=True)
    scores = (-saved["model"].score_samples(rows[saved["features"]].to_numpy())
              - 10 * (rows["new_computers"] < saved["minimum_new_computers"]).to_numpy())
    return rows[["u", "day"]], np.asarray(scores, dtype=np.float64)


def alert_ids(keys, scores, limit):
    alert = scores > limit
    return sorted(f"U{u}-day{d}" for u, d in zip(keys["u"][alert], keys["day"][alert], strict=True))


def summary(keys, scores, limit):
    """Checksums of the scores and alerts. Two runs match only if every score and alert matches."""
    ids = keys["u"].to_numpy(np.int64).tobytes() + keys["day"].to_numpy(np.int64).tobytes()
    alerts = alert_ids(keys, scores, limit)
    return {
        "days": list(SCORE_DAYS),
        "user_days": len(keys),
        "scores_sha256": hashlib.sha256(ids + scores.tobytes()).hexdigest(),
        f"scores_rounded_{DECIMALS}_sha256": hashlib.sha256(ids + np.round(scores, DECIMALS).tobytes()).hexdigest(),
        "alerts": len(alerts),
        "alerts_sha256": hashlib.sha256("\n".join(alerts).encode()).hexdigest(),
    }


def published_alerts():
    return sorted(pd.read_csv(ALERTS)["case_id"])


def packages():
    return {"python": platform.python_version(), **{name: metadata.version(name) for name in PACKAGES}}


def check_saved(saved, data):
    """Return a list of problems that stop a saved model from scoring this data correctly."""
    import evaluate_detectors as ev

    problems = []
    if saved.get("pair_days_sha256") != data["sha256"]:
        problems.append("the model was not trained on the approved data")
    if any(ev.file_hash(f) != value for f, value in saved.get("feature_code_sha256", {}).items()):
        problems.append("the feature code has changed since the model was saved")
    if saved.get("scikit_learn") != metadata.version("scikit-learn"):
        problems.append(f"the model was saved using scikit-learn {saved.get('scikit_learn')}")
    return problems


def create():
    """Save the published v3 as champion 1. Never replaces an existing champion."""
    import joblib

    if FOLDER.exists():
        sys.exit("Stopped: models/champion already exists. A champion is only created once.")
    data = data_release.load()
    problems = data_release.check(data=data)
    if not PUBLISHED.is_file():
        problems.append("models/v3_detector.joblib is missing. Run `src/score_days.py fit` first.")
    if problems:
        sys.exit("Stopped:\n" + "\n".join(f"  - {p}" for p in problems))

    saved = joblib.load(PUBLISHED)  # trusted: created on this computer by src/score_days.py
    expected_version = f"v3-{checks.checksum(FROZEN)[:8]}"
    problems = check_saved(saved, data)
    if saved["version"] != expected_version:
        problems.append(f"expected the published v3 ({expected_version}), found {saved['version']}")
    if problems:
        sys.exit("Stopped:\n" + "\n".join(f"  - {p}" for p in problems))

    keys, scores = score(saved)
    reference = summary(keys, scores, saved["alert_limit"])
    if alert_ids(keys, scores, saved["alert_limit"]) != published_alerts():
        sys.exit("Stopped: the published v3 does not reproduce results/alerts/alerts.csv")

    # Save a compressed copy, then load it again and check that every score is the same
    with tempfile.TemporaryDirectory() as temporary:
        model = os.path.join(temporary, "model.joblib")
        joblib.dump(saved, model, compress=COMPRESSION)
        champion = joblib.load(model)
        keys, scores = score(champion)
        if summary(keys, scores, champion["alert_limit"]) != reference:
            sys.exit("Stopped: the compressed copy does not give exactly the same scores")

        config = json.loads(FROZEN.read_text())
        details = {
            "champion_version": 1,
            "model_version": saved["version"],
            "model_sha256": checks.checksum(Path(model)),
            "source": "The published v3 (models/v3_detector.joblib, created by src/score_days.py fit), "
                      f"saved again with compress={COMPRESSION}. The model itself is unchanged.",
            "published_v3_sha256": checks.checksum(PUBLISHED),
            "training_days": list(saved["training_days"]),
            "training_user_days": saved["training_user_days"],
            "features": saved["features"],
            "settings": {"ownership": config["settings"]["v3"]["ownership"],
                         "minimum_new_computers": saved["minimum_new_computers"],
                         "trees": saved["model"].n_estimators, "rows_per_tree": saved["model"].max_samples,
                         "seed": saved["model"].random_state},
            "alert_limit": saved["alert_limit"],
            "alert_limit_percent": 0.5,
            "alert_limit_days": list(ALERT_LIMIT_DAYS),
            "data": {name: data[name] for name in ("release", "file", "sha256", "days")},
            "feature_code_sha256": saved["feature_code_sha256"],
            "code_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                                          check=True).stdout.strip(),
            "packages": packages(),
            "score_check": {**reference, "platform": f"{platform.system()} {platform.machine()}"},
            "benchmark_id": None,
            "attempt": None,
            "results": None,
            "promotion_decision": "First champion. Added by a reviewed pull request, not by CT.",
            "run_link": None,
        }
        FOLDER.mkdir(parents=True)
        shutil.move(model, FOLDER / "model.joblib")
    (FOLDER / "model.json").write_text(json.dumps(details, indent=1) + "\n")
    print(f"Saved champion 1: {details['model_sha256'][:12]}, "
          f"{(FOLDER / 'model.joblib').stat().st_size / 1e6:.1f} MB (published v3: {PUBLISHED.stat().st_size / 1e6:.1f} MB)")
    print(f"Scores for days {SCORE_DAYS[0]}-{SCORE_DAYS[1]}: {reference['user_days']:,} user-days, "
          f"{reference['alerts']} alerts, identical to the published v3")


def load_trusted(action):
    """Check the champion and data, then load the champion. Stop if any check fails.

    Only use this with the champion on `main`. Returns the model, model.json and the data settings.
    """
    import joblib

    stop = f"Failed: {action}\n"
    problems = checks.champion()
    if not problems and not FOLDER.exists():
        problems = ["models/champion does not exist yet"]
    try:
        data = data_release.load()
        problems += data_release.check(data=data)
    except SettingsError as error:
        problems.append(str(error))
    if problems:
        sys.exit(stop + "\n".join(f"  - {p}" for p in problems))

    details = read_json(FOLDER / "model.json")
    champion = joblib.load(FOLDER / "model.joblib")  # trusted: its checksum matches model.json on main
    problems = check_saved(champion, data)
    if champion["features"] != details["features"] or champion["alert_limit"] != details["alert_limit"]:
        problems.append("the model does not match model.json")
    if problems:
        sys.exit(stop + "\n".join(f"  - {p}" for p in problems))
    return champion, details, data


def compare():
    """Load the champion and check that it gives the scores saved in model.json."""
    champion, details, _ = load_trusted("compare")
    keys, scores = score(champion)
    result = summary(keys, scores, details["alert_limit"])
    expected = details["score_check"]
    rounded = f"scores_rounded_{DECIMALS}_sha256"
    same_alerts = (result["alerts"] == expected["alerts"] and result["alerts_sha256"] == expected["alerts_sha256"]
                   and alert_ids(keys, scores, details["alert_limit"]) == published_alerts())
    rows = [
        ("Platform", expected["platform"], f"{platform.system()} {platform.machine()}"),
        ("User-days scored", f"{expected['user_days']:,}", f"{result['user_days']:,}"),
        ("Every score identical", "", "yes" if result["scores_sha256"] == expected["scores_sha256"] else "no"),
        (f"Scores identical to {DECIMALS} decimal places", "", "yes" if result[rounded] == expected[rounded] else "no"),
        ("Alerts", str(expected["alerts"]), str(result["alerts"])),
        ("Alerts match results/alerts/alerts.csv", "", "yes" if same_alerts else "no"),
    ]
    if result["scores_sha256"] == expected["scores_sha256"] and same_alerts:
        outcome = "Passed: every score and alert is identical to the published v3"
    elif result[rounded] == expected[rounded] and same_alerts:
        outcome = (f"Passed: scores match to {DECIMALS} decimal places and every alert is identical. "
                   "The last digits differ, probably because of the platform.")
    else:
        outcome = "Failed: the champion does not give the same scores as the published v3"

    table = "\n".join(["| Check | Saved in model.json | This run |", "|---|---|---|",
                       *(f"| {a} | {b} | {c} |" for a, b, c in rows)])
    report = f"## Champion score check\n\n{table}\n\n**{outcome}**\n"
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write(report)
    if outcome.startswith("Failed"):
        sys.exit(1)


def main():
    actions = {"create": create, "compare": compare}
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=actions)
    actions[parser.parse_args().action]()


if __name__ == "__main__":
    main()
