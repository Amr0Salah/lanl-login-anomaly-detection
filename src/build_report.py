"""
Build the multi-page HTML report in results/reports/.

Edit:   src/report/content.html (text), layout.html (page layout), report.css, report.js
Run:    .venv/bin/python src/build_report.py
Needs:  the saved files in results/ and the .parquet file from preprocess_lanl.py

All result tables, figures and charts, and the main numbers in the text ({{NUM:...}}), are
filled in from saved files. Other numbers in the text and captions are written by hand in
content.html. Check them whenever the results change.
"""
import html
import json
import math
import re
import shutil

import matplotlib.image as mpimg
import pandas as pd

from attack_simulation import SCENARIOS
from detection_features import OWNERSHIP
from evaluate_detectors import DETECTORS
from paths import LANL_PARQUET, PROJECT_ROOT, REPORTS_DIR, RESULTS_DIR

SOURCE = PROJECT_ROOT / "src" / "report"
SITE = "LANL Login Anomaly Study"

# section id in content.html, page file, menu title, menu group
PAGES = [
    ("summary", "index.html", "Main findings", "Overview"),
    ("data", "data.html", "Data and method", "Overview"),
    ("time", "time.html", "Activity over time", "Data analysis"),
    ("users", "users.html", "Users", "Data analysis"),
    ("computers", "computers.html", "Computers", "Data analysis"),
    ("pairs", "pairs.html", "User-computer pairs", "Data analysis"),
    ("features", "features.html", "Exploratory features", "Data analysis"),
    ("screening", "screening.html", "First checks for unusual activity", "Investigations"),
    ("cases", "investigations.html", "Account investigations", "Investigations"),
    ("model", "model.html", "Anomaly model", "Detection"),
    ("results", "results.html", "Detection results", "Detection"),
    ("final", "final-test.html", "Final test", "Detection"),
    ("checks", "checks.html", "Extra checks", "Detection"),
    ("alerts", "alerts.html", "Alerts for review", "Detection"),
    ("experiments", "experiments.html", "Additional experiments", "Detection"),
    ("limits", "limitations.html", "Limitations", "Conclusions"),
    ("next", "conclusion.html", "Conclusion and next steps", "Conclusions"),
    ("files", "references.html", "Files and references", "Conclusions"),
]

INTRO = """<header class="intro">
  <div class="eyebrow">Security analytics · LANL login data</div>
  <h1>LANL Login Anomaly Study</h1>
  <p class="lede">What can 67 million logins show about unusual account activity? This report covers the data, four account investigations, an independent test of seven detectors, and additional experiments.</p>
  <div class="callout"><b>This is a research prototype.</b> The data has no attack labels, so detection was tested with simulated attacks. No account is confirmed as malicious, and performance on real attacks is unknown.</div>
</header>"""
NOTICE = ('<p class="notice"><b>Research prototype:</b> detection was tested with simulated attacks, and no account is '
          'confirmed as malicious. <b>Days are numbered from {days}.</b> '
          '<a href="#how-days-are-numbered">How days are numbered</a></p>')

# ------------------------------------------------------------ tables from saved results
LABELS = {
    "user": "User", "day": "Day", "hour": "Hour", "events": "Logins",
    "distinct_computers": "Computers", "active_days": "Active days", "distinct_users": "Users",
    "new_computers": "New computers", "computers_that_day": "Computers that day", "usual_avg": "User's average",
    "z": "Standard deviations above average", "computers_in_hour": "Computers", "night_share": "Share in quiet hours",
    "computers": "Computers", "% computers": "% of computers", "% events": "% of logins",
    "mean": "Mean", "50%": "Median", "90%": "90th percentile", "99%": "99th percentile", "max": "Maximum",
    "score": "Score", "anomaly_score": "Score", "n_events": "Logins", "n_computers": "Computers",
    "n_new_computers": "New computers", "frac_off_hours": "Off-hours share", "affinity_min": "Lowest affinity",
    "rare_computers": "Rare computers", "new_single_touch": "New with 1–2 logins",
    "new_to_network": "New to the network", "new_unmanaged": "No earlier routine access",
    "new_foreign": "Another likely owner", "new_unknown_owner": "Unknown owner",
}


def check(condition, message):
    if not condition:
        raise SystemExit(f"Report not built: {message}")


def format_cell(value):
    """Return (text, is_number)."""
    s = str(value).strip()
    try:
        x = float(s)
    except ValueError:
        # Percentages, ranges and signed changes are aligned like numbers
        return html.escape(s), bool(re.fullmatch(r"[+−]?[\d.,]+(–[\d.,]+)?%?|[+−]?[\d.]+ to [+−]?[\d.]+", s))
    if "e+" in s or abs(x) >= 1000:
        return f"{x:,.0f}", True
    return s, True


def whole_numbers(rows):
    """Show counts without decimals. Scores are already text, so they do not change."""
    return [[int(v) if isinstance(v, float) and v.is_integer() else v for v in row] for row in rows]


def make_table(head, rows, first="", tall=False):
    head = [first if (i == 0 and not h) else LABELS.get(h, h) for i, h in enumerate(head)]
    cells = [[format_cell(v) for v in row] for row in rows]
    cls = [' class="n"' if all(row[i][1] for row in cells) else "" for i in range(len(head))]
    th = "".join(f"<th{c}>{html.escape(h)}</th>" for c, h in zip(cls, head))
    trs = "\n".join("<tr>" + "".join(f"<td{c}>{v}</td>" for c, (v, _) in zip(cls, row)) + "</tr>" for row in cells)
    box = 'class="tbl tall" tabindex="0" role="region" aria-label="Table"' if tall else 'class="tbl"'
    return f"<div {box}><table><thead><tr>{th}</tr></thead><tbody>\n{trs}\n</tbody></table></div>"


def read_md_table(file, marker):
    """Read the first Markdown table after the line containing marker."""
    path = RESULTS_DIR / file
    check(path.exists(), f"missing {path}")
    lines = path.read_text().splitlines()
    start = next((i for i, line in enumerate(lines) if marker in line), None)
    check(start is not None, f'"{marker}" not found in {path}')
    first = next((i for i in range(start, len(lines)) if lines[i].startswith("|")), None)
    check(first is not None, f'no table after "{marker}" in {path}')

    def split(line):
        return [c.strip() for c in line.strip()[1:-1].split("|")]

    head, rows = split(lines[first]), []
    for line in lines[first + 2:]:
        if not line.startswith("|"):
            break
        rows.append(split(line))
    check(rows and all(len(r) == len(head) for r in rows), f'unexpected table after "{marker}" in {path}')
    return head, rows


def read_csv(file):
    path = RESULTS_DIR / file
    check(path.exists(), f"missing {path}")
    return pd.read_csv(path)


def read_json(file):
    path = RESULTS_DIR / file
    check(path.exists(), f"missing {path}")
    return json.loads(path.read_text())


def percent(x, digits=1):
    return f"{100 * x:.{digits}f}%"


def points(x):
    """Show a change in percentage points, such as +1.3 or −4.8."""
    size = f"{abs(100 * x):.1f}"
    return size if size == "0.0" else f"{'−' if x < 0 else '+'}{size}"


def add_evaluation(tables, charts):
    """Add the validation, final test, extra check and alert results."""
    final = read_json("evaluation/final_test.json")
    validation = read_json("evaluation/validation.json")["results"]
    checks = read_json("evaluation/validation_checks.json")
    extra = read_json("evaluation/validation_extra_alerts.json")
    gru = read_json("evaluation/validation_gru.json")
    results, intervals = final["results"], final["confidence_intervals_95"]
    check(list(results) == DETECTORS and final["main_model"] == "v3", "the final test detectors have changed")
    names = {s: s[0].upper() + s[1:] for s in SCENARIOS}

    def ci(pair):
        return f"{100 * pair[0]:.1f}–{100 * pair[1]:.1f}%"

    ranked = sorted(DETECTORS, key=lambda d: -results[d]["average_recall"]["0.5"])
    tables["final_summary"] = make_table(
        ["Detector", "Average caught", "95% confidence interval", "Validation", "Real alerts per day", "Most in one day",
         "Alerts from users with at least 3 alert days", "Average ROC-AUC"],
        [[d, percent(results[d]["average_recall"]["0.5"]), ci(intervals["average_recall"][d]),
          percent(validation[d]["average_recall"]["0.5"]), f"{results[d]['real_alerts']['per_day_average']:.1f}",
          results[d]["real_alerts"]["per_day_highest"],
          percent(results[d]["real_alerts"]["share_from_repeat_users"], 0), f"{results[d]['average_auc']:.3f}"]
         for d in ranked])
    tables["final_scenarios"] = make_table(
        ["Simulated attack", "Attacks", "Accounts", *DETECTORS],
        [[names[s], final["attacks"][s], final["attacked_accounts"][s],
          *[percent(results[d]["recall"][s]["0.5"], 0) for d in DETECTORS]] for s in SCENARIOS])
    tables["final_limits"] = make_table(
        ["Detector", "Top 0.1% limit", "Top 0.5% limit", "Top 1% limit", "0.5% limit set on test days"],
        [[d, *[percent(results[d]["average_recall"][k]) for k in ("0.1", "0.5", "1.0")],
          percent(final["average_recall_with_test_period_limits"][d]["0.5"])] for d in ranked])
    tables["final_differences"] = make_table(
        ["v3 compared with", "95% confidence interval (percentage points)"],
        [[d, f"{points(lo)} to {points(hi)}"] for d, (lo, hi) in intervals["main_minus_other"].items()])
    charts["final"] = [[round(100 * results[d]["average_recall"]["0.5"], 1) for d in ranked]]
    charts["final_names"] = ranked

    options = read_csv("evaluation/validation_options.csv")
    v3 = options[options["detector"] == "v3"].assign(s=lambda x: x["settings"].map(json.loads))
    rows = []
    for option in OWNERSHIP:
        r = {g: v3[v3["s"].map(lambda s: s == {"ownership": option, "gate": g})]["average_recall_main"].iloc[0]
             for g in (0, 1, 2)}
        rows.append([option[2:].capitalize(), *[percent(r[g]) for g in (0, 1, 2)]])
    tables["ownership_options"] = make_table(
        ["Ownership features in v3", "No minimum", "At least 1 new computer", "At least 2 new computers"], rows)

    fix = read_csv("anomaly_detection/ownership_fix_by_seed.csv")
    groups = {"all ordinary": "Ordinary users", "10 hosts on routine accounts": "Routine accounts"}
    fix = fix[fix["attack group"].isin(groups) & (fix["alert limit (%)"] == 0.5)]
    mean = fix.groupby(["model", "attack group", "method"])["recall"].mean()
    tables["fix_effect"] = make_table(
        ["Model", "Attack group", "Old method", "Fixed method", "Change (percentage points)"],
        [[m, label, percent(mean[m, g, "old"]), percent(mean[m, g, "fixed"]),
          points(mean[m, g, "fixed"] - mean[m, g, "old"])]
         for g, label in groups.items() for m in ("v1 global", "v2 personal", "v3 tuned")])

    base = checks["baseline_v3"]["average_recall"]
    removed = sorted(checks["without_feature_group"].items(), key=lambda x: x[1]["change"])
    tables["ablation"] = make_table(
        ["Removed from v3", "Average caught", "Change (percentage points)"],
        [["Nothing (saved v3)", percent(base), "0.0"],
         *[[k[0].upper() + k[1:], percent(v["average_recall"]), points(v["change"])] for k, v in removed]])
    tables["owner_limits"] = make_table(
        ["Evidence needed to identify a likely owner", "Average caught by v3"],
        [[k[0].upper() + k[1:], percent(v["average_recall"])] for k, v in checks["ownership_limits"].items()])
    tables["minimum_new"] = make_table(
        ["Minimum new computers", "Average caught by v3"],
        [[k, percent(v["average_recall"])] for k, v in checks["minimum_new_computers"].items()])
    tables["model_seeds"] = make_table(
        ["Detector", "Lowest", "Highest"],
        [[k, percent(v["lowest"]), percent(v["highest"])] for k, v in checks["model_seeds"].items()])
    routine = checks["routine_accounts"]
    tables["routine_detectors"] = make_table(
        ["Detector", *[f"Top {k}% of routine-account days" for k in ("1", "5", "10")]],
        [[k[0].upper() + k[1:] if k.startswith("separate") else k, *[percent(v[p], 0) for p in ("1", "5", "10")]]
         for k, v in routine["recall"].items()])

    missed = ["one new computer", "slow", "familiar computers at night", "average of all nine"]

    def extra_row(label, r):
        return [label, f"{r['real_alerts_per_day']:.1f}", *[percent(r["recall"][s]) for s in missed]]

    head = ["Method", "Real alerts per day", *[s[0].upper() + s[1:] for s in missed]]
    at_one = validation["v3"]
    wider = {"real_alerts_per_day": None, "recall": {
        **{s: at_one["recall"][s]["1.0"] for s in missed[:3]}, missed[3]: at_one["average_recall"]["1.0"]}}
    real_days = read_json("evaluation/validation.json")["real_user_days"]
    wider["real_alerts_per_day"] = real_days / 100 / 14  # 1% of real user-days over 14 days
    tables["extra_alerts"] = make_table(head, [
        extra_row("v3", extra["v3 only"]), extra_row("v3 with a 1% limit", wider),
        *[extra_row(f"v3 + {k}", r) for k, r in extra["v3 plus extra alerts"].items() if "0.1%" not in k]])
    tables["gru_alerts"] = make_table(head, [
        extra_row(k if k != "v3 only" else "v3", r) for k, r in gru["combined_with_v3"].items()])
    alone = gru["surprise_alone"]
    tables["gru_scenarios"] = make_table(
        ["Simulated attack", "Caught by surprise score", "Caught by v3"],
        [*[[names[s], percent(alone["recall"][s]["0.5"]), percent(validation["v3"]["recall"][s]["0.5"])]
           for s in SCENARIOS],
         ["Average of all nine", percent(alone["average_recall"]["0.5"]),
          percent(validation["v3"]["average_recall"]["0.5"])]])

    alerts = read_csv("alerts/alerts.csv")
    first, last = final["period"]
    per_day = alerts["day"].value_counts().reindex(range(first, last + 1), fill_value=0)
    check(len(alerts) == results["v3"]["real_alerts"]["alerts"] == per_day.sum(),
          "alerts.csv does not match the final test")
    charts["final_alert_days"] = per_day.tolist()
    alerts.insert(0, "Rank", range(1, len(alerts) + 1))
    alerts["score"] = alerts["score"].map("{:.3f}".format)
    columns = ["Rank", "user", "day", "score", "events", "computers", "new_computers", "new_foreign",
               "new_unknown_owner", "new_single_touch", "new_to_network", "new_unmanaged"]
    tables["review20"] = make_table(
        columns, whole_numbers(alerts[columns].head(20).astype(object).values.tolist()), tall=True)

    def recall(d):
        return percent(results[d]["average_recall"]["0.5"])

    low, high = intervals["main_minus_other"]["Rule 2"]
    blind = max(results[d]["recall"][s]["0.5"] for d in DETECTORS for s in missed[:3])
    ownership = checks["ownership_shift"]
    without_owner = checks["without_feature_group"]["likely owner"]["change"]
    return {
        "final_v3": recall("v3"), "final_v3_ci": ci(intervals["average_recall"]["v3"]),
        "final_rule2": recall("Rule 2"), "final_v1": recall("v1"), "final_v2": recall("v2"),
        "final_ueba": recall("UEBA"), "final_rule1": recall("Rule 1"), "final_lof": recall("LOF"),
        "final_lead": f"{100 * low:.1f}–{100 * high:.1f}",
        "final_v3_alerts": f"{results['v3']['real_alerts']['per_day_average']:.1f}",
        "final_rule2_alerts": f"{results['Rule 2']['real_alerts']['per_day_average']:.1f}",
        "final_v3_own": percent(final["average_recall_with_test_period_limits"]["v3"]["0.5"]),
        "final_rule2_own": percent(final["average_recall_with_test_period_limits"]["Rule 2"]["0.5"]),
        "final_blind": f"{math.ceil(100 * blind)}%",  # round up, because the text says "no more than"
        "final_user_days": f"{final['real_user_days']:,}",
        "final_routine_accounts": str(final["attacked_accounts"]["routine account"]),
        "validation_v3": percent(validation["v3"]["average_recall"]["0.5"]),
        "validation_rule2": percent(validation["Rule 2"]["average_recall"]["0.5"]),
        "validation_no_owner": next(row[3] for row in rows if row[0] == "None"),
        "owner_points": f"{abs(100 * without_owner):.1f}",
        "owner_train": percent(ownership["training"]["another_likely_owner"]),
        "owner_validation": percent(ownership["validation"]["another_likely_owner"]),
        "alerts": f"{len(alerts):,}", "alert_users": f"{alerts['user'].nunique():,}",
        "alerts_low": str(per_day.min()), "alerts_high": str(per_day.max()),
        "routine_alerts": str(int(alerts["routine"].sum())),
        "routine_days": str(routine["real_user_days"]), "routine_check_accounts": str(routine["real_accounts"]),
        "gru_alone": percent(alone["average_recall"]["0.5"]), "gru_auc": f"{alone['average_auc']:.3f}",
    }


def add_experiments(tables, charts):
    """Add the ALS, GRU and second UEBA results. Their days are numbered from 1."""
    als, gru, ueba = (read_json(f"additional_experiments/{n}.json") for n in ("als", "gru", "ueba"))
    r = als["results"]
    labels = {"recall_at_10": "Recall@10: average share of each user's new computers in the top 10 suggestions",
              "auc_random_computers": "ROC-AUC: actual new pairs vs random computers",
              "auc_popularity_weighted_computers": "ROC-AUC: actual new pairs vs computers chosen by popularity*"}
    tables["als"] = make_table(["Test", "ALS", "Popularity"], [
        [label, f"{r[k]['als']:.3f}", f"{r[k]['popularity']:.3f}"] for k, label in labels.items()])
    charts["als"] = [[round(100 * r["recall_at_10"][k], 1) for k in ("popularity", "als")]]

    g = gru["results"]
    methods = {"frequency": "User's most-used computers", "markov": "Markov (previous → next computer)", "gru": "GRU"}
    tables["gru"] = make_table(["Method", "Top-1 accuracy", "Top-10 accuracy"], [
        [label, percent(g["accuracy_top_1"][k]), percent(g["accuracy_top_10"][k])] for k, label in methods.items()])
    charts["gru"] = [[round(100 * g["accuracy_top_1"][k], 1) for k in methods]]

    attacks = ueba["results"]["attacks"]
    rules = {"rule: # new computers": "Count new computers",
             "rule: # new low-affinity computers": "Count new low-affinity computers",
             "UEBA model (Isolation Forest)": "UEBA model"}
    tables["ueba"] = make_table(["Scenario", "Method", "ROC-AUC", "Caught in top 1%"], [
        [s.capitalize(), label, f"{attacks[s][k]['auc']:.3f}", percent(attacks[s][k]["caught_top_1_percent"])]
        for s in attacks for k, label in rules.items()])
    charts["ueba"] = [[round(100 * attacks[s][k]["caught_top_1_percent"], 1) for s in attacks] for k in rules]

    gain = {k: 100 * (g[k]["gru"] - g[k]["markov"]) for k in ("accuracy_top_1", "accuracy_top_10")}
    return {
        "experiment_date": max(x["run_date"] for x in (als, gru, ueba)),
        "als_recall": f"{r['recall_at_10']['als']:.3f}", "popularity_recall": f"{r['recall_at_10']['popularity']:.3f}",
        "gru_predictions": f"{g['test_predictions']:,}",
        "gru_logins": f"{g['logins_after_collapsing_repeats'] / 1e6:.1f} million",
        "gru_gain_1": f"{gain['accuracy_top_1']:.1f}", "gru_gain_10": f"{gain['accuracy_top_10']:.1f}",
        "gru_losses": ", ".join(f"{x:.3f}" for x in g["train_loss_by_epoch"]), "gru_perplexity": f"{g['perplexity']:.1f}",
    }


def load_results():
    exploration = "exploration/report.md"
    features = "features/features_report.md"
    model = "anomaly_detection/ml_report.md"
    tables = {
        "users_computers": make_table(*read_md_table(exploration, "Top 10 users by distinct computers"), first="User"),
        "users_events": make_table(*read_md_table(exploration, "Top 10 users by event volume"), first="User"),
        "top_computers": make_table(*read_md_table(exploration, "Top 10 computers by distinct users"), first="Computer"),
        "bursts": make_table(*read_md_table(exploration, "Largest single-day bursts")),
        "spikes": make_table(*read_md_table(exploration, "Top 15 spikes")),
        "fanout": make_table(*read_md_table(exploration, "Top 15 user-hours")),
        "quiet": make_table(*read_md_table(exploration, "highest share of activity in quiet hours")),
        "feature_summary": make_table(*read_md_table(features, "Distribution of each engineered feature"),
                                      first="Feature", tall=True),
    }

    # Computer groups: the Markdown table rounds login totals, so use the exact ones
    head, rows = read_md_table(features, "Computer groups by number of distinct users")
    computers = read_csv("exploration/computer_stats.csv")
    group = pd.cut(computers["distinct_users"], [0, 1, 9, 99, float("inf")], labels=False)
    logins, sizes = computers.groupby(group)["events"].sum(), group.value_counts()
    check([int(r[1]) for r in rows] == [sizes.get(i, 0) for i in range(4)],
          "computer groups differ between features_report.md and computer_stats.csv")
    names = ["1", "2–9", "10–99", "100 or more (hubs)"]
    tables["computer_types"] = make_table(
        ["Users per computer", *head[1:]],
        [[name, r[1], int(logins[i]), *r[3:]] for i, (name, r) in enumerate(zip(names, rows))])

    # v1-v3 detection results
    versions, limits = ("v1", "v2", "v3"), ("0.1", "0.5", "1.0")
    head, rows = read_md_table(model, "## Results: detection of planted attacks")
    detection = {r[0]: r[1:] for r in rows}
    attack_names = {
        "3 hosts": "3 computers", "5 hosts": "5 computers", "10 hosts": "10 computers", "20 hosts": "20 computers",
        "all ordinary": "All ordinary users", "10 hosts on routine accounts": "Routine accounts (10 computers)",
    }
    check(set(detection) == set(attack_names) and head[1:] == [f"{v} @top{b}%" for v in versions for b in limits],
          "the detection table in ml_report.md has changed")
    tables["detection"] = make_table(
        ["Attack group", *[f"{v}, top {b.removesuffix('.0')}%" for v in versions for b in limits]],
        [[attack_names[k], *v] for k, v in detection.items()])

    def recall(key):
        return [[int(x.rstrip("%")) for x in detection[key][i:i + 3]] for i in (0, 3, 6)]

    # v1-v3 alerts on the original data
    head, rows = read_md_table(model, "## Results: noise in the real alert list")
    measures = {
        "alerts": "Alerts", "distinct users": "Different users", "alerts from U4075": "Alerts from U4075",
        "max alerts from one user": "Most alerts from one user",
        "alerts from repeat users (≥3 days)": "Alerts from users with at least 3 alert days",
        "alerts from routine accounts": "Alerts from routine accounts",
        "alerts with <2 new computers": "Alerts with fewer than 2 new computers",
    }
    check(head[1:] == list(measures) and [r[0][:2] for r in rows] == list(versions),
          "the alert table in ml_report.md has changed")
    tables["noise"] = make_table(
        ["Measure", *versions],
        [[name, *[r[i + 1] for r in rows]] for i, name in enumerate(measures.values())])

    alerts = read_csv("anomaly_detection/alerts_top0.1pct.csv")
    alert_days = alerts["day"].value_counts().reindex(range(18, 28), fill_value=0).tolist()
    check(sum(alert_days) == len(alerts), "v3 alerts include days outside 18–27")
    alerts.insert(0, "Rank", range(1, len(alerts) + 1))
    alerts["score"] = alerts["score"].map("{:.3f}".format)
    columns = ["Rank", "user", "day", "score", "events", "computers", "new_computers", "new_single_touch",
               "new_foreign", "new_unknown_owner", "new_to_network", "new_unmanaged"]
    alert_rows = whole_numbers(alerts[columns].astype(object).values.tolist())
    tables["alerts68"] = make_table(columns, alert_rows, tall=True)

    ueba = read_csv("additional_experiments/top_alerts_test_week.csv")
    ueba["anomaly_score"] = ueba["anomaly_score"].map("{:.3f}".format)
    number = add_evaluation(tables, chart_values := {})
    number |= add_experiments(tables, chart_values)
    tables["ueba20"] = make_table(list(ueba.columns), ueba.astype(object).values.tolist(), tall=True)

    # Login totals, without the final second (see "How days are numbered")
    check(LANL_PARQUET.exists(), f"missing {LANL_PARQUET} (run load_lanl.py, then preprocess_lanl.py)")
    t = pd.read_parquet(LANL_PARQUET, columns=["time"])["time"]
    t = t[t < 28 * 86400]
    chart_values |= {
        "days": (t // 86400).value_counts().sort_index().div(1e6).round(2).tolist(),
        "hours": ((t // 3600) % 24).value_counts().sort_index().div(1e6).round(2).tolist(),
        "ordinary": recall("all ordinary"),
        "routine": recall("10 hosts on routine accounts"),
    }
    check(len(chart_values["days"]) == 28 and len(chart_values["hours"]) == 24, "unexpected number of days or hours")
    return tables, chart_values, number


# ------------------------------------------------------------ content -> pages
def fill(text, tables, chart_values, numbers):
    number = 0

    def figure(match):
        nonlocal number
        number += 1
        parts = match.group(2).split("|")
        check(len(parts) == 4, f"a figure needs path|title|alt text|caption: {match.group(2)[:60]}")
        path, title, alt, caption = parts
        check((RESULTS_DIR / path).exists(), f"missing {RESULTS_DIR / path}")
        height, width = mpimg.imread(RESULTS_DIR / path).shape[:2]
        cls = ' class="narrow"' if match.group(1) == "NARROW" else ""
        return (f'<figure{cls}><a href="../{path}"><img src="../{path}" width="{width}" height="{height}" '
                f'loading="lazy" alt="{html.escape(alt)}"></a>'
                f"<figcaption><b>Figure {number}. {title}.</b> {caption}</figcaption></figure>")

    def lookup(values, as_json=False):
        def replace(match):
            check(match.group(1) in values, f"unknown placeholder {match.group(0)}")
            value = values[match.group(1)]
            return json.dumps(value) if as_json else value
        return replace

    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"\{\{NUM:(\w+)\}\}", lookup(numbers), text)
    text = re.sub(r"\{\{(FIG|NARROW):(.+?)\}\}", figure, text)
    text = re.sub(r"\{\{TABLE:(\w+)\}\}", lookup(tables), text)
    text = re.sub(r"\{\{JSON:(\w+)\}\}", lookup(chart_values, as_json=True), text)
    check("{{" not in text, "content.html has an unfilled placeholder")
    return text, number


def plain(text):
    return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def add_heading_ids(section):
    """Give every <h3> an id. Return the section and its (id, title) list."""
    found = []

    def add(match):
        attrs, inner = match.groups()
        title = plain(re.sub(r'<span class="tag">.*?</span>', "", inner))
        given = re.search(r'id="([^"]+)"', attrs)
        ident = given.group(1) if given else slug(title)
        found.append((ident, title))
        return f'<h3 id="{ident}">{inner}</h3>'

    return re.sub(r"<h3([^>]*)>(.*?)</h3>", add, section, flags=re.S), found


def make_menu(current, headings):
    out, group = [], None
    for n, (ident, file, title, page_group) in enumerate(PAGES, 1):
        if page_group != group:
            if group:
                out.append("</ol>")
            out.append(f'<p class="menu-group">{page_group}</p>\n<ol>')
            group = page_group
        mark = ' aria-current="page"' if ident == current else ""
        item = f'<li><a href="{file}"{mark}><span class="num">{n}</span>{html.escape(title)}</a>'
        if ident == current and headings[ident]:
            links = "".join(f'<li><a href="#{h}">{html.escape(t)}</a></li>' for h, t in headings[ident])
            item += f'\n<ol class="sub">{links}</ol>'
        out.append(item + "</li>")
    return "\n".join([*out, "</ol>"])


def make_pager(index):
    links = []
    if index > 0:
        _, file, title, _ = PAGES[index - 1]
        links.append(f'<a class="prev" rel="prev" href="{file}"><small>← Previous</small>{html.escape(title)}</a>')
    if index < len(PAGES) - 1:
        _, file, title, _ = PAGES[index + 1]
        links.append(f'<a class="next" rel="next" href="{file}"><small>Next →</small>{html.escape(title)}</a>')
    return "\n".join(links)


def build_pages(text):
    sections = dict(re.findall(r'(?s)<section id="([\w-]+)">(.*?)</section>', text))
    check(list(sections) == [p[0] for p in PAGES], "the sections in content.html do not match PAGES")

    # Find where every id ends up, so links between sections can point to the right page
    headings, location = {}, {}
    for ident, file, _, _ in PAGES:
        sections[ident], headings[ident] = add_heading_ids(sections[ident])
        ids = re.findall(r'\bid="([^"]+)"', sections[ident])
        check(len(ids) == len(set(ids)), f"duplicate id in section {ident}")
        for i in ids:
            location.setdefault(i, []).append(file)
    for ident, file, _, _ in PAGES:
        location[ident] = [file]  # a section id links to the top of its page

    layout = (SOURCE / "layout.html").read_text()
    pages = {}
    for index, (ident, file, title, _) in enumerate(PAGES):
        def relink(match):
            target = match.group(1)
            files = location.get(target, [])
            if target in sections:
                return f'href="{files[0]}"'
            if file in files:
                return match.group(0)
            check(len(files) == 1, f"link to #{target} in section {ident} matches {len(files)} pages")
            return f'href="{files[0]}#{target}"'

        section = re.sub(r'<div class="eyebrow">.*?</div>', f'<div class="eyebrow">{index + 1} · {html.escape(title)}</div>',
                         sections[ident], count=1)
        description = plain(re.search(r"<h2>(.*?)</h2>", section, re.S).group(1))
        if index == 0:
            intro = INTRO
        else:
            # One main heading per page: h2 -> h1, h3 -> h2
            section = re.sub(r"<(/?)h2\b", r"<\1h1", section)
            section = re.sub(r"<(/?)h3\b", r"<\1h2", section)
            intro = ""
            notice = NOTICE.format(days="1" if ident == "experiments" else "0")
            if ident != "data":
                section = section.replace("</h1>", f"</h1>\n  {notice}", 1)
            else:
                section = section.replace("</h1>", "</h1>\n  " + notice.split(" <b>Days")[0] + "</p>", 1)
        section = re.sub(r'href="#([\w-]+)"', relink, section)

        parts = {
            "TITLE": SITE if index == 0 else f"{title} | {SITE}",
            "DESCRIPTION": html.escape(f"{SITE}: {description}"),
            "MENU": make_menu(ident, headings),
            "INTRO": intro,
            "SECTION": f'<section class="page" id="{ident}">{section}</section>',
            "PAGER": make_pager(index),
            "REFERENCES": dict((p[0], p[1]) for p in PAGES)["files"],
        }
        pages[file] = re.sub(r"\[\[([A-Z]+)\]\]", lambda m: parts[m.group(1)], layout)
    return pages


def main():
    tables, chart_values, numbers = load_results()
    text, figures = fill((SOURCE / "content.html").read_text(), tables, chart_values, numbers)
    pages = build_pages(text)  # nothing is written unless every page builds

    assets = REPORTS_DIR / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for name in ("report.css", "report.js"):
        shutil.copyfile(SOURCE / name, assets / name)
    for file, page in pages.items():
        (REPORTS_DIR / file).write_text(page)
    print(f"Built {len(pages)} pages with {figures} figures and {len(tables)} tables from saved results")
    print(f"Open {REPORTS_DIR / 'index.html'}")


if __name__ == "__main__":
    main()
