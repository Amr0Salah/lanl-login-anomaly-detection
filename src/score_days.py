"""
Save v3, then create alerts with the details needed for review.

  .venv/bin/python src/score_days.py fit                        train and save v3
  .venv/bin/python src/score_days.py score --first 42 --last 69 create alerts and review lists

v3 uses the settings and fixed 0.5% alert limit in results/evaluation/frozen_settings.json.
It scores complete days. It is not a live system.

`fit` saves models/v3_detector.joblib. Reference data and user history are rebuilt from
data/processed/pair_days.parquet. Its checksum is saved, so a change can be detected.

`score` saves these files in results/alerts/:
  alerts.csv           one row for each alert
  alert_computers.csv  the computers used in each alert, with login times
  case_log.csv         one open case for each alert, plus a random sample without alerts
`score` never replaces an existing case log, because it may include review decisions.

To use review decisions, add: fit --decisions results/alerts/case_log.csv
This saves a separate test model and does not replace v3. A model trained on cleaned data
needs a new alert limit and an independent test before use. See docs/INCIDENT_TRIAGE.md.

Only load .joblib files you trust, because loading one can run code.
"""
import argparse
import hashlib
import json
import sys

import joblib
import numpy as np
import pandas as pd
import pyarrow.dataset as ds
import sklearn

import evaluate_detectors as ev
import triage_log
from detection_features import References, add_history, daily_features, real_rows
from paths import ALERTS_DIR, EVALUATION_LOGINS, MODEL_DIR, PAIR_DAYS

DETECTOR = MODEL_DIR / "v3_detector.joblib"
CLEANED = MODEL_DIR / "v3_detector_cleaned_untested.joblib"
CASE_LOG = ALERTS_DIR / "case_log.csv"
FEATURE_CODE = ("src/detection_features.py",)
DAY = 86400
SAMPLE = 25  # random user-days without alerts, for each group
DETAILS = ["events", "hours_active", "night_share", "hub_share", "computers", "new_computers", "new_single_touch",
           "new_to_network", "new_unmanaged", "new_foreign", "new_unknown_owner", "routine"]


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_days(last_day, log=None):
    pairs = pd.read_parquet(PAIR_DAYS, filters=[("day", "<=", last_day)])
    if log is not None:
        pairs = triage_log.clean_for_training(pairs, log)
    refs = References(pairs)
    return pairs, refs, add_history(daily_features(real_rows(pairs), refs))


def fit(decisions=None):
    config = json.loads(ev.CONFIG.read_text())
    log = pd.read_csv(decisions, keep_default_na=False) if decisions else None
    _, _, days = build_days(ev.TRAIN[1], log)
    train = days[days["day"].between(*ev.TRAIN)].reset_index(drop=True)
    detector = ev.build("v3", config["settings"]["v3"], train)
    path = CLEANED if decisions else DETECTOR
    joblib.dump({
        "model": detector.model, "features": detector.features, "minimum_new_computers": detector.gate,
        # The limit was chosen for the original model, so it cannot be used for a cleaned model
        "alert_limit": None if decisions else config["alert_limits"]["v3"][str(ev.MAIN_LIMIT)],
        "training_days": ev.TRAIN, "training_user_days": len(train),
        "version": f"v3-{checksum(ev.CONFIG)[:8]}",
        "pair_days_sha256": checksum(PAIR_DAYS),
        "feature_code_sha256": {f: ev.file_hash(f) for f in FEATURE_CODE},
        "scikit_learn": sklearn.__version__,
    }, path)
    print(f"Saved {path}: trained on {len(train):,} user-days")
    if decisions:
        print("This model is for testing only. Choose a new alert limit, then test it on independent data before use.")


def load_detector():
    if not DETECTOR.exists():
        sys.exit("Stopped: run `score_days.py fit` first")
    saved = joblib.load(DETECTOR)
    if saved["scikit_learn"] != sklearn.__version__:
        sys.exit(f"Stopped: the model was saved using scikit-learn {saved['scikit_learn']}")
    if saved["pair_days_sha256"] != checksum(PAIR_DAYS):
        sys.exit("Stopped: pair_days.parquet has changed since the model was saved")
    if any(ev.file_hash(f) != value for f, value in saved["feature_code_sha256"].items()):
        sys.exit("Stopped: the feature code has changed since the model was saved")
    return saved


def login_times(alerts):
    """Find the number of logins and the first and last login for each alert and computer."""
    users, first, last = alerts["u"].unique().tolist(), int(alerts["day"].min()), int(alerts["day"].max())
    t = ds.field("time")
    table = ds.dataset(EVALUATION_LOGINS).to_table(
        filter=(t >= first * DAY) & (t < (last + 1) * DAY) & ds.field("u").isin(users)).to_pandas()
    table["day"] = table["time"] // DAY
    table = table.merge(alerts[["u", "day"]], on=["u", "day"])
    out = table.groupby(["u", "day", "c"], as_index=False)["time"].agg(logins="size", first="min", last="max")
    for c in ("first", "last"):
        s = out[c] % DAY
        out[f"{c}_login"] = [f"{x // 3600:02d}:{x % 3600 // 60:02d}:{x % 60:02d}" for x in s]
    return out.drop(columns=["first", "last"])


def score(first, last):
    saved = load_detector()
    if not saved["training_days"][1] < first <= last:
        sys.exit("Stopped: choose days after the training period")
    pairs, refs, days = build_days(last)
    if pairs["day"].max() != last:
        sys.exit(f"Stopped: there is no data for day {last}")
    rows = days[days["day"].between(first, last)].reset_index(drop=True)
    rows["score"] = (-saved["model"].score_samples(rows[saved["features"]].to_numpy())
                     - 10 * (rows["new_computers"] < saved["minimum_new_computers"]))
    rows["user"] = "U" + rows["u"].astype(str)
    alert = rows["score"] > saved["alert_limit"]
    alerts = rows[alert].sort_values("score", ascending=False)
    alerts.insert(0, "case_id", alerts["user"] + "-day" + alerts["day"].astype(str))

    # Add what was known about each computer before that day
    computers = login_times(alerts)
    u, c, d = (computers[x].to_numpy() for x in ("u", "c", "day"))
    owner, hub = refs.owner[d, c], refs.hub[d, c]
    computers["new_to_user"] = refs.first_use(u, c) >= d
    computers["new_to_network"] = refs.computer_first[c] >= d
    computers["earlier_users"] = refs.users_before[d, c]
    computers["earlier_routine_access"] = refs.managed[d, c]
    computers["likely_owner"] = np.select(
        [hub, owner == 0, owner == u], ["not estimated (hub)", "unknown", "this user"], "another user")
    computers.insert(0, "case_id", "U" + computers["u"].astype(str) + "-day" + computers["day"].astype(str))
    computers["computer"] = "C" + computers["c"].astype(str)
    used = computers.groupby("case_id")["logins"].sum()
    expected = alerts.set_index("case_id")["events"].sort_index()
    if not (expected.index.equals(used.index) and (expected == used).all()):
        sys.exit("Stopped: login times do not match the alert totals")

    # Choose days without alerts at random, including days that v3 gives low priority
    quiet = rows[~alert]
    low = quiet["new_computers"] < saved["minimum_new_computers"]
    samples = [(quiet[low], "random sample: fewer than 2 new computers"),
               (quiet[~low], "random sample: at least 2 new computers")]
    cases = [triage_log.new_cases(alerts, "model alert", saved["version"])]
    cases += [triage_log.new_cases(g.sample(min(SAMPLE, len(g)), random_state=0), label, saved["version"])
              for g, label in samples]
    log = pd.concat(cases, ignore_index=True)

    ALERTS_DIR.mkdir(parents=True, exist_ok=True)
    alerts[["case_id", "user", "day", "score", *DETAILS]].round(4).to_csv(ALERTS_DIR / "alerts.csv", index=False)
    columns = ["case_id", "computer", "logins", "first_login", "last_login", "new_to_user", "new_to_network",
               "earlier_users", "earlier_routine_access", "likely_owner"]
    computers.sort_values(["case_id", "first_login", "c"])[columns].to_csv(
        ALERTS_DIR / "alert_computers.csv", index=False)
    if CASE_LOG.exists():
        print(f"Kept the existing {CASE_LOG}. Any new cases must be added by hand.")
    else:
        log.to_csv(CASE_LOG, index=False)
    per_day = alerts["day"].value_counts().reindex(range(first, last + 1), fill_value=0)
    print(f"{len(alerts)} alerts from {alerts['user'].nunique()} users on days {first}-{last}: "
          f"{per_day.mean():.1f} per day on average, {per_day.min()}-{per_day.max()} per day")
    print(f"Saved {len(computers):,} alert and computer rows, and {len(log) - len(alerts)} sample cases without alerts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    a = commands.add_parser("fit")
    a.add_argument("--decisions", help="case log to use when choosing which activity to train on")
    b = commands.add_parser("score")
    b.add_argument("--first", type=int, required=True)
    b.add_argument("--last", type=int, required=True)
    args = parser.parse_args()
    fit(args.decisions) if args.command == "fit" else score(args.first, args.last)
