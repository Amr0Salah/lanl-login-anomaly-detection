"""
Get and check the approved data. See docs/MLOPS_PLAN.md, section 8.

  python -m mlops.data check      the local pair_days.parquet matches the approved version
  python -m mlops.data download   download the approved version, unless the local file already matches

The data is published as a GitHub Release. A published version is never replaced, so a
new version needs a new release name and a reviewed change to mlops/config/data.json.
"""
import argparse
import hashlib
import os
import re
import sys
import tempfile
import urllib.request
from pathlib import Path

from mlops import ROOT
from mlops.settings import LAST_ALLOWED_DAY, SettingsError, is_whole, read_json

from paths import PAIR_DAYS

DATA_SETTINGS = ROOT / "mlops" / "config" / "data.json"
FIELDS = {"repository", "release", "file", "bytes", "sha256", "days", "licence", "source"}
NAME = re.compile(r"[A-Za-z0-9._-]+")


def load(path=DATA_SETTINGS):
    """Return the data settings. Stop if they have any problems."""
    data = read_json(path)
    problems = []
    if set(data) != FIELDS:
        problems.append(f"data: missing {sorted(FIELDS - set(data))}, unexpected {sorted(set(data) - FIELDS)}")
    else:
        owner, _, repo = data["repository"].partition("/")
        if not (NAME.fullmatch(owner) and NAME.fullmatch(repo)):
            problems.append("data: repository must be owner/name")
        for name in ("release", "file"):
            if not (isinstance(data[name], str) and NAME.fullmatch(data[name])):
                problems.append(f"data: {name} must be a simple name")
        if not (is_whole(data["bytes"]) and data["bytes"] > 0):
            problems.append("data: bytes must be above 0")
        if not (isinstance(data["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", data["sha256"])):
            problems.append("data: sha256 must be 64 lowercase hexadecimal characters")
        days = data["days"]
        if not (isinstance(days, list) and len(days) == 2 and all(is_whole(d) for d in days)
                and 0 <= days[0] <= days[1] <= LAST_ALLOWED_DAY):
            problems.append(f"data: days must be [first day, last day], ending by day {LAST_ALLOWED_DAY}")
    if problems:
        raise SettingsError("\n".join(problems))
    return data


def url(data):
    return f"https://github.com/{data['repository']}/releases/download/{data['release']}/{data['file']}"


def checksum(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def matches(path, data):
    path = Path(path)
    return (path.is_file() and not path.is_symlink() and path.stat().st_size == data["bytes"]
            and checksum(path) == data["sha256"])


def check(path=PAIR_DAYS, data=None):
    """Return a list of problems with the local data file."""
    data = data or load()
    if not Path(path).exists():
        return [f"{path.name}: missing. Run `python -m mlops.data download`."]
    if not matches(path, data):
        return [f"{path.name}: does not match the approved version ({data['release']})"]
    return []


def download(path=PAIR_DAYS, data=None, opener=urllib.request.urlopen):
    """Download the approved version. Never replace a local file that is different."""
    data = data or load()
    path = Path(path)
    if path.exists():
        if matches(path, data):
            return "already downloaded"
        raise SettingsError(f"{path.name}: a different file is already here. Move it away first.")
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".download-")
    try:
        with os.fdopen(handle, "wb") as file, opener(url(data), timeout=120) as response:
            size = 0
            for block in iter(lambda: response.read(1 << 20), b""):
                size += len(block)
                if size > data["bytes"]:
                    raise SettingsError(f"{data['file']}: larger than the approved version")
                file.write(block)
        if not matches(temporary, data):
            raise SettingsError(f"{data['file']}: the download does not match the approved checksum")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
    return "downloaded and checked"


def main():
    actions = {"check": check, "download": download}
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=actions)
    action = parser.parse_args().action
    try:
        data = load()
        if action == "check":
            problems = check(data=data)
            if problems:
                raise SettingsError("\n".join(problems))
            print(f"Passed: {PAIR_DAYS.name} matches {data['release']}")
        else:
            print(f"{PAIR_DAYS.name} ({data['release']}): {download(data=data)}")
    except (SettingsError, OSError) as error:
        sys.exit(f"Failed: {action}\n  - {error}")


if __name__ == "__main__":
    main()
