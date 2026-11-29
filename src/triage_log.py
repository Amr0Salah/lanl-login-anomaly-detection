"""
Case records and training data rules for alert review. See docs/INCIDENT_TRIAGE.md.

Decisions
  Open       not reviewed yet
  Malicious  an attack is confirmed; a second person must check the decision
  Harmless   evidence supports a legitimate explanation
  Unclear    there is not enough evidence to decide

Training data, user history and reference data
  Malicious  removed (with a second reviewer)
  Unclear    left out until there is a decision
  Harmless   kept
  Open       kept: a high score is not a reason to remove activity
"""
import pandas as pd

DECISIONS = ("Open", "Malicious", "Harmless", "Unclear")
COLUMNS = ["case_id", "user", "day", "source", "score", "model_version", "decision", "reason", "evidence",
           "reviewer", "second_reviewer", "escalated", "incident_id", "review_date"]


def new_cases(rows, source, model_version):
    """Create open cases. `rows` needs user, day and score."""
    cases = pd.DataFrame("", index=range(len(rows)), columns=COLUMNS, dtype=object)
    cases["user"], cases["day"] = rows["user"].to_numpy(), rows["day"].to_numpy()
    cases["score"] = rows["score"].round(4).to_numpy()
    cases["case_id"] = [f"{u}-day{d}" for u, d in zip(cases["user"], cases["day"])]
    return cases.assign(source=source, model_version=model_version, decision="Open", escalated="No")


def check_log(log):
    """Return a list of problems. An empty list means the log can be used."""
    missing = [c for c in COLUMNS if c not in log.columns]
    if missing:
        return [f"missing columns: {missing}"]
    log = log.fillna("").astype({c: str for c in ("decision", "reason", "reviewer", "second_reviewer", "escalated",
                                                  "incident_id", "review_date")})
    problems = [f"{c}: listed more than once" for c in log.loc[log["case_id"].duplicated(), "case_id"]]
    for row in log.itertuples():
        def filled(value):
            return bool(value.strip())

        if row.decision not in DECISIONS:
            problems.append(f"{row.case_id}: unknown decision {row.decision!r}")
        elif row.decision != "Open" and not (filled(row.reason) and filled(row.reviewer) and filled(row.review_date)):
            problems.append(f"{row.case_id}: add a reason, reviewer and review date")
        if row.decision == "Malicious":
            if not filled(row.second_reviewer):
                problems.append(f"{row.case_id}: a Malicious decision needs a second reviewer")
            elif row.second_reviewer.strip().casefold() == row.reviewer.strip().casefold():
                problems.append(f"{row.case_id}: the second reviewer must be a different person")
        if row.escalated not in ("Yes", "No"):
            problems.append(f"{row.case_id}: escalated must be Yes or No")
    return problems


def clean_for_training(pairs, log):
    """Return a copy of the activity to use for training, user history and reference data.

    Whole user-days are removed because the log does not record exact start and end times.
    The original data is not changed.
    """
    problems = check_log(log)
    if problems:
        raise ValueError("The case log cannot be used:\n" + "\n".join(problems))
    excluded = log[log["decision"].isin(["Malicious", "Unclear"])]
    keys = pd.MultiIndex.from_arrays([excluded["user"].str[1:].astype(int), excluded["day"].astype(int)])
    remove = pd.MultiIndex.from_frame(pairs[["u", "day"]]).isin(keys)
    return pairs[~remove].reset_index(drop=True)


def summary(log):
    """Measure reviewed model alerts. Other cases, such as random samples, are counted separately."""
    alerts = log[log["source"] == "model alert"]
    counts = alerts["decision"].value_counts()
    malicious, harmless, unclear = (int(counts.get(d, 0)) for d in ("Malicious", "Harmless", "Unclear"))
    reviewed, decided = malicious + harmless + unclear, malicious + harmless
    return {
        "model_alerts": len(alerts), "reviewed": reviewed, "other_cases": int(len(log) - len(alerts)),
        "precision": malicious / decided if decided else None,
        "unclear_rate": unclear / reviewed if reviewed else None,
        "review_coverage": reviewed / len(alerts) if len(alerts) else None,
        "escalation_rate": (float(((alerts["decision"] != "Open") & (alerts["escalated"] == "Yes")).sum() / reviewed)
                            if reviewed else None),
    }
