"""
Prepare days 0-69 for the evaluation in docs/EVALUATION_PLAN.md.

Days 0-27 come from part 00. Days 28-69 come from a continuous section of the full LANL
dataset, saved as one or more .bz2 files in data/raw/later-days/. The section must start
before the end of part 00, so the overlap can be compared. The script stops if:
  - a .bz2 block is damaged (each block has its own checksum)
  - a line is invalid, or times go backwards
  - any overlapping login differs from part 00
  - a day is missing

Rows from day 70 onwards are never saved or analysed.

Run:    .venv/bin/python src/prepare_evaluation_data.py
Output: data/processed/evaluation_logins.parquet  (time, u, c), days 0-69
        data/processed/pair_days.parquet          one row per user, computer and day

Days are numbered from 0 (time // 86400). u and c are the numbers in the LANL IDs
(U12 -> 12). They identify users and computers and are not used as features.
"""
import bz2
import io

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from paths import EVALUATION_LOGINS, LANL_TXT, LATER_DAYS_DIR, PAIR_DAYS

DAY = 86400
PART00_DAYS = 28   # days 0-27
LAST_DAY = 69
NIGHT = (23, 0, 1, 2, 3, 4, 5)


def parse(raw):
    """Parse complete lines into time, user number and computer number."""
    t = pacsv.read_csv(
        io.BytesIO(raw),
        read_options=pacsv.ReadOptions(column_names=["time", "user", "computer"]),
        convert_options=pacsv.ConvertOptions(
            column_types={"time": pa.int32(), "user": pa.string(), "computer": pa.string()}))
    if not (pc.all(pc.starts_with(t["user"], "U")).as_py() and pc.all(pc.starts_with(t["computer"], "C")).as_py()):
        raise SystemExit("Stopped: unexpected user or computer ID")

    def number(column):
        return pc.cast(pc.utf8_slice_codeunits(column, 1), pa.int32())

    return pa.table({"time": t["time"], "u": number(t["user"]), "c": number(t["computer"])})


def read_part00():
    parts, tail = [], b""
    with open(LANL_TXT, "rb") as f:
        while chunk := f.read(256 * 1024 * 1024):
            chunk = tail + chunk
            cut = chunk.rfind(b"\n") + 1
            tail = chunk[cut:]
            parts.append(parse(chunk[:cut]))
    if tail:
        parts.append(parse(tail))
    return pa.concat_tables(parts).combine_chunks()


def read_later(files, end):
    """Read a continuous section, stopping at the first login at or after `end`."""
    parts, buffer, skipped_first = [], b"", False
    for path in files:
        try:
            buffer += bz2.decompress(path.read_bytes())
        except (OSError, EOFError, ValueError) as error:
            raise SystemExit(f"Stopped: {path.name} is damaged ({error})")
        if not skipped_first:  # a recovered block usually starts in the middle of a line
            buffer = buffer[buffer.index(b"\n") + 1:]
            skipped_first = True
        if len(buffer) < 64 * 1024 * 1024 and path != files[-1]:
            continue
        cut = buffer.rfind(b"\n") + 1
        table = parse(buffer[:cut])
        buffer = buffer[cut:]
        reached_end = table["time"][-1].as_py() >= end
        parts.append(table.filter(pc.less(table["time"], end)))
        if reached_end:
            return pa.concat_tables(parts).combine_chunks()
    raise SystemExit(f"Stopped: the later files end before day {end // DAY}")


def make_pair_days(table):
    """Count logins for each user, computer and day, and record which hours had activity."""
    out = []
    time = table["time"].to_numpy()
    bounds = np.searchsorted(time, np.arange(LAST_DAY + 2) * DAY)
    for day in range(LAST_DAY + 1):
        part = table.slice(bounds[day], bounds[day + 1] - bounds[day])
        hour = (part["time"].to_numpy() // 3600) % 24
        df = pd.DataFrame({
            "u": part["u"].to_numpy(), "c": part["c"].to_numpy(), "n": np.int32(1),
            "night": np.isin(hour, NIGHT).astype("int32"),
            "off": ((hour < 7) | (hour >= 19)).astype("int32"),
            "hour": hour.astype("int8"),
        })
        sums = df.groupby(["u", "c"])[["n", "night", "off"]].sum()
        # one bit per hour, so the hours can be combined across computers
        hours = df[["u", "c", "hour"]].drop_duplicates()
        hours["hours"] = np.left_shift(np.int32(1), hours["hour"].astype("int32"))
        sums["hours"] = hours.groupby(["u", "c"])["hours"].sum().astype("int32")
        sums["day"] = np.int16(day)
        out.append(sums.reset_index())
    return pd.concat(out, ignore_index=True)


def main():
    files = sorted(LATER_DAYS_DIR.glob("*.bz2"))
    if not files:
        raise SystemExit(f"Stopped: no .bz2 files in {LATER_DAYS_DIR} (see data/README.md)")

    part00 = read_part00()
    later = read_later(files, (LAST_DAY + 1) * DAY)
    print(f"Part 00: {part00.num_rows:,} logins. Later section: {later.num_rows:,} logins from {len(files)} files")

    t0, t1 = part00["time"].to_numpy(), later["time"].to_numpy()
    if (np.diff(t0) < 0).any() or (np.diff(t1) < 0).any():
        raise SystemExit("Stopped: times go backwards")

    # The overlap must be identical. Skip the first second, which may be incomplete.
    first = int(t1[0]) + 1
    if first >= PART00_DAYS * DAY:
        raise SystemExit("Stopped: the later section does not overlap part 00")
    a = part00.slice(np.searchsorted(t0, first))
    b = later.slice(np.searchsorted(t1, first), a.num_rows)
    if not a.equals(b):
        raise SystemExit("Stopped: the overlapping logins differ from part 00")
    print(f"Overlap matches exactly: {a.num_rows:,} logins from day {first / DAY:.2f}")

    end00 = PART00_DAYS * DAY
    logins = pa.concat_tables([
        part00.slice(0, np.searchsorted(t0, end00)),
        later.slice(np.searchsorted(t1, end00)),
    ]).combine_chunks()
    time = logins["time"].to_numpy()
    per_day = np.bincount(time // DAY, minlength=LAST_DAY + 1)
    if len(per_day) != LAST_DAY + 1 or (per_day == 0).any() or (np.diff(time) < 0).any():
        raise SystemExit("Stopped: a day is missing, or times go backwards")

    EVALUATION_LOGINS.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(logins, EVALUATION_LOGINS)
    pair_days = make_pair_days(logins)
    if int(pair_days["n"].sum()) != logins.num_rows:
        raise SystemExit("Stopped: the pair totals do not match the logins")
    pair_days.to_parquet(PAIR_DAYS, index=False)
    print(f"Saved days 0-{LAST_DAY}: {logins.num_rows:,} logins and {len(pair_days):,} user-computer-day rows")


if __name__ == "__main__":
    main()
