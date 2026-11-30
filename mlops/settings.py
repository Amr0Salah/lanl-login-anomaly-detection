"""Load and check the settings in mlops/config/. See docs/MLOPS_PLAN.md, section 6."""
import json
import math

from mlops import ROOT

from detection_features import feature_list

CONFIG_DIR = ROOT / "mlops" / "config"
NAMES = ("candidate", "benchmark", "promotion")
LAST_ALLOWED_DAY = 69                                        # days 70-232 need a new test plan
USED_SEEDS = {*range(100, 110), *range(1000, 1020)}          # validation and final test
V3_FEATURES = feature_list("v3", "B foreign")

FIELDS = {
    "candidate": {"id", "model", "training_days", "features", "minimum_new_computers", "trees", "rows_per_tree",
                  "seed"},
    "benchmark": {"id", "history_days", "limit_days", "comparison_days", "attack_seeds", "alert_limit_percent",
                  "other_alert_limits_percent", "bootstrap_samples"},
    "promotion": {"minimum_gain_points", "minimum_gain_without_routine_accounts_points", "confidence_level_percent",
                  "interval_must_be_above_points", "maximum_alert_increase_percent",
                  "maximum_drop_for_one_attack_type_points", "maximum_attempts"},
}


class SettingsError(ValueError):
    """The settings cannot be used."""


def is_whole(x):
    return isinstance(x, int) and not isinstance(x, bool)


def is_number(x):
    return (is_whole(x) or isinstance(x, float)) and math.isfinite(x)


def read_json(path):
    """Read a JSON object. Repeated names and values such as NaN are errors."""
    def unique(pairs):
        names = [name for name, _ in pairs]
        if len(names) != len(set(names)):
            raise SettingsError(f"{path.name}: a name is used more than once")
        return dict(pairs)

    def invalid(value):
        raise SettingsError(f"{path.name}: {value} is not allowed")

    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique, parse_constant=invalid)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SettingsError(f"{path.name}: cannot be read ({error})") from error
    if not isinstance(data, dict):
        raise SettingsError(f"{path.name}: must contain a JSON object")
    return data


def load(folder=CONFIG_DIR):
    """Return the three settings files. Stop if they have any problems."""
    settings = {name: read_json(folder / f"{name}.json") for name in NAMES}
    problems = check(settings)
    if problems:
        raise SettingsError("\n".join(problems))
    return settings


def check(settings):
    """Return a list of problems. An empty list means the settings can be used."""
    problems = []
    for name in NAMES:
        missing, extra = FIELDS[name] - settings[name].keys(), settings[name].keys() - FIELDS[name]
        if missing or extra:
            problems.append(f"{name}: missing {sorted(missing)}, unexpected {sorted(extra)}")
    if problems:
        return problems  # the other checks need every field
    candidate, benchmark, promotion = (settings[name] for name in NAMES)

    def need(condition, message):
        if not condition:
            problems.append(message)

    for name, part in (("candidate", candidate), ("benchmark", benchmark)):
        need(isinstance(part["id"], str) and part["id"].strip(), f"{name}: id must be text")

    # Periods, in time order
    periods = [("history_days", benchmark), ("training_days", candidate), ("limit_days", benchmark),
               ("comparison_days", benchmark)]
    valid = True
    for name, part in periods:
        days = part[name]
        if not (isinstance(days, list) and len(days) == 2 and all(is_whole(d) for d in days)
                and 0 <= days[0] <= days[1]):
            problems.append(f"{name}: must be [first day, last day]")
            valid = False
        elif days[1] > LAST_ALLOWED_DAY:
            problems.append(f"{name}: days after {LAST_ALLOWED_DAY} are blocked")
    if valid:
        need(benchmark["history_days"][0] == 0, "history_days: must start on day 0")
        for (first, a), (second, b) in zip(periods, periods[1:], strict=False):
            need(a[first][1] < b[second][0], f"{first} must end before {second} starts")

    # Candidate
    features = candidate["features"]
    need(candidate["model"] == "v3", "candidate: model must be v3")
    if not (isinstance(features, list) and features and all(isinstance(f, str) for f in features)):
        problems.append("candidate: features must be a list of names")
    else:
        need(len(features) == len(set(features)), "candidate: a feature is listed more than once")
        unknown = sorted(set(features) - set(V3_FEATURES))
        need(not unknown, f"candidate: unknown features {unknown}")
    need(is_whole(candidate["seed"]) and candidate["seed"] == 0, "candidate: seed must be 0")
    need(is_whole(candidate["minimum_new_computers"]) and candidate["minimum_new_computers"] >= 0,
         "candidate: minimum_new_computers must be 0 or more")
    for name in ("trees", "rows_per_tree"):
        need(is_whole(candidate[name]) and candidate[name] > 0, f"candidate: {name} must be above 0")

    # Benchmark
    seeds = benchmark["attack_seeds"]
    if not (isinstance(seeds, list) and seeds and all(is_whole(s) and s >= 0 for s in seeds)):
        problems.append("benchmark: attack_seeds must be a list of whole numbers")
    else:
        need(len(seeds) == len(set(seeds)), "benchmark: an attack seed is listed more than once")
        need(not USED_SEEDS & set(seeds), "benchmark: validation and final test seeds cannot be used")
    others = benchmark["other_alert_limits_percent"]
    if not isinstance(others, list):
        problems.append("benchmark: other_alert_limits_percent must be a list")
        others = []
    limits = [benchmark["alert_limit_percent"], *others]
    if not all(is_number(x) and 0 < x < 100 for x in limits):
        problems.append("benchmark: alert limits must be between 0 and 100")
    else:
        need(len(limits) == len(set(limits)), "benchmark: an alert limit is listed more than once")
    need(is_whole(benchmark["bootstrap_samples"]) and benchmark["bootstrap_samples"] >= 1000,
         "benchmark: bootstrap_samples must be at least 1000")

    # Promotion rules
    for name, value in promotion.items():
        need(is_number(value) and value >= 0, f"promotion: {name} must be 0 or more")
    level = promotion["confidence_level_percent"]
    need(is_number(level) and 0 < level < 100, "promotion: confidence_level_percent must be between 0 and 100")
    need(is_whole(promotion["maximum_attempts"]) and promotion["maximum_attempts"] > 0,
         "promotion: maximum_attempts must be a whole number above 0")
    return problems
