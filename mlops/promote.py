"""
Decide whether a candidate passes the promotion rules in docs/MLOPS_PLAN.md, section 6.

This code only makes the decision. It does not change any files or load any models.
Recall is a share from 0 to 1. Differences in recall are in percentage points.
"""
from mlops.settings import is_number

from attack_simulation import SCENARIOS

ROUTINE = "routine account"
ROUNDING = 1e-9  # so that tiny rounding errors do not decide a result that is exactly on a limit


class InvalidResult(ValueError):
    """A required result is missing or invalid, so no decision can be made."""


def check_result(name, result):
    if not isinstance(result, dict) or set(result) != {"recall", "alerts_per_day"}:
        raise InvalidResult(f"{name}: recall and alerts_per_day are required")
    recall = result["recall"]
    if not isinstance(recall, dict) or set(recall) != set(SCENARIOS):
        raise InvalidResult(f"{name}: recall is required for each of the nine attack types")
    if not all(is_number(x) and 0 <= x <= 1 for x in recall.values()):
        raise InvalidResult(f"{name}: recall must be from 0 to 1")
    if not (is_number(result["alerts_per_day"]) and result["alerts_per_day"] >= 0):
        raise InvalidResult(f"{name}: alerts_per_day must be 0 or more")


def average(recall, leave_out=()):
    kept = [recall[s] for s in SCENARIOS if s not in leave_out]
    return sum(kept) / len(kept)


def decide(champion, candidate, interval_points, files_valid, rules):
    """Apply every rule.

    champion, candidate  {"recall": {attack type: share}, "alerts_per_day": number}
    interval_points      paired confidence interval for the gain, as [low, high] in points,
                         at the level set in `rules`
    files_valid          True only if every file check passed
    rules                the promotion settings
    """
    check_result("champion", champion)
    check_result("candidate", candidate)
    if not (isinstance(interval_points, (list, tuple)) and len(interval_points) == 2
            and all(is_number(x) for x in interval_points) and interval_points[0] <= interval_points[1]):
        raise InvalidResult("the confidence interval must be [low, high]")
    if not isinstance(files_valid, bool):
        raise InvalidResult("files_valid must be True or False")

    old, new = champion["recall"], candidate["recall"]
    gain = 100 * (average(new) - average(old))
    gain_others = 100 * (average(new, [ROUTINE]) - average(old, [ROUTINE]))
    change = {s: 100 * (new[s] - old[s]) for s in SCENARIOS}
    most_alerts = champion["alerts_per_day"] * (1 + rules["maximum_alert_increase_percent"] / 100)
    lowest = -rules["maximum_drop_for_one_attack_type_points"]
    drops = [s for s in SCENARIOS if s != ROUTINE and change[s] < lowest - ROUNDING]

    passed = {
        "average recall is higher": gain >= rules["minimum_gain_points"] - ROUNDING,
        "other eight attack types are not worse overall":
            gain_others >= rules["minimum_gain_without_routine_accounts_points"] - ROUNDING,
        "gain is clear": interval_points[0] > rules["interval_must_be_above_points"],
        "not too many more alerts": candidate["alerts_per_day"] <= most_alerts + ROUNDING,
        "no large drop for one attack type": not drops,
        "files are valid": files_valid,
    }
    warnings = []
    if change[ROUTINE] < -ROUNDING:
        warnings.append(f"recall for routine accounts fell by {-change[ROUTINE]:.1f} points")
    return {
        "promote": all(passed.values()),
        "passed": passed,
        "failed": [rule for rule, ok in passed.items() if not ok],
        "gain_points": gain,
        "gain_without_routine_accounts_points": gain_others,
        "interval_points": list(interval_points),
        "large_drops": drops,
        "warnings": warnings,
    }
