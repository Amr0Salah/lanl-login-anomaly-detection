"""
Check important files. These checks never load a model.

  python -m mlops.checks protected   the frozen evaluation files and final test have not changed
  python -m mlops.checks settings    the files in mlops/config/ are valid
  python -m mlops.checks champion    the champion matches its saved checksum
"""
import argparse
import hashlib
import sys

from mlops import ROOT
from mlops.settings import SettingsError, load, read_json

FROZEN_SETTINGS = "results/evaluation/frozen_settings.json"
FROZEN_FILES = {"src/detection_features.py", "src/attack_simulation.py", "src/evaluate_detectors.py",
                "src/lanl_common.py", "docs/EVALUATION_PLAN.md"}
# frozen_settings.json contains the checksums of the frozen files. Its own checksum is saved
# here, so changing a frozen file and its saved checksum together does not pass this check.
PROTECTED_RESULTS = {
    FROZEN_SETTINGS: "5492b2f9095b26a48a4fc045c87e426e7c45b505572ddb0ad942a4f73a68b0f8",
    "results/evaluation/final_test.json": "7e943f175d11b8161d6520aaf2e1e4f0593db916d353bc1b8e5d326065a360c8",
    "results/evaluation/final_test_attacks.csv": "e430affcfdfb6e9690c779511ae5777d0f3132b1457cbce0212dc141dab74136",
}
CHAMPION_FILES = {"model.joblib", "model.json"}


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def same(path, expected):
    return path.is_file() and not path.is_symlink() and checksum(path) == expected


def protected_files(root=ROOT):
    """Return a list of problems with the frozen evaluation files and final test results."""
    problems = [f"{name}: missing or changed" for name, expected in PROTECTED_RESULTS.items()
                if not same(root / name, expected)]
    if f"{FROZEN_SETTINGS}: missing or changed" in problems:
        return problems  # its checksums cannot be trusted
    saved = read_json(root / FROZEN_SETTINGS)["code_sha256"]
    if set(saved) != FROZEN_FILES:
        problems.append(f"{FROZEN_SETTINGS}: does not list the expected files")
    return problems + [f"{name}: missing or changed" for name, expected in saved.items()
                       if not same(root / name, expected)]


def champion(root=ROOT):
    """Return a list of problems with the champion. There may be no champion before phase 2."""
    folder = root / "models" / "champion"
    if folder.is_symlink():
        return ["models/champion: links are not allowed"]
    if not folder.exists():
        return []
    files = {path.name for path in folder.iterdir()}
    if files != CHAMPION_FILES:
        return [f"models/champion: expected {sorted(CHAMPION_FILES)}, found {sorted(files)}"]
    if any(path.is_symlink() or not path.is_file() for path in folder.iterdir()):
        return ["models/champion: both must be normal files"]
    try:
        expected = read_json(folder / "model.json").get("model_sha256")
    except SettingsError as error:
        return [str(error)]
    if checksum(folder / "model.joblib") != expected:
        return ["models/champion/model.joblib: does not match the checksum in model.json"]
    return []


def settings():
    """Return a list of problems with the settings."""
    try:
        load()
    except SettingsError as error:
        return str(error).splitlines()
    return []


def main():
    checks = {"protected": protected_files, "settings": settings, "champion": champion}
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", choices=checks)
    name = parser.parse_args().check
    problems = checks[name]()
    if problems:
        sys.exit(f"Failed: {name}\n" + "\n".join(f"  - {p}" for p in problems))
    if name == "champion" and not (ROOT / "models" / "champion").exists():
        print("Passed: there is no champion yet. It will be added in phase 2.")
    else:
        print(f"Passed: {name}")


if __name__ == "__main__":
    main()
