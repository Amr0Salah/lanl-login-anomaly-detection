import pandas as pd

from paths import LANL_PARQUET, LANL_TXT

# ---- Settings ---------------------------------------------------------------
INPUT_FILE = LANL_TXT
OUTPUT_FILE = LANL_PARQUET

# The real start date of the LANL data is not published, so we choose one.
# time = 1 becomes exactly this timestamp; every other value is offset from it.
START_TIMESTAMP = pd.Timestamp("2024-01-01 00:00:00")
# -----------------------------------------------------------------------------

# 1. Load the raw data (no header row in the file)
df = pd.read_csv(
    INPUT_FILE,
    header=None,
    names=["time", "user", "computer"],
    dtype={"time": "int32", "user": "category", "computer": "category"},
    engine="pyarrow",
)

# 2. Convert the time column (seconds since start, beginning at 1) to a timestamp
df["timestamp"] = START_TIMESTAMP + pd.to_timedelta(df["time"] - 1, unit="s")

# 3. Time features
#    hour:        0–23
#    day_of_week: 0 = Monday ... 6 = Sunday (depends on START_TIMESTAMP)
df["hour"] = df["timestamp"].dt.hour.astype("int8")
df["day_of_week"] = df["timestamp"].dt.day_of_week.astype("int8")

# 4. Check the result
print("Shape:", df.shape)
print(df.dtypes, "\n")
print(df.head(), "\n")
print("First timestamp:", df["timestamp"].min())
print("Last timestamp: ", df["timestamp"].max())
print("\nRows per day of week (0 = Monday):")
print(df["day_of_week"].value_counts().sort_index())

# 5. Save so later scripts can load it in seconds:
#    df = pd.read_parquet(LANL_PARQUET)  # from paths import LANL_PARQUET
OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
df.to_parquet(OUTPUT_FILE, index=False)
print(f"\nSaved to {OUTPUT_FILE}")
