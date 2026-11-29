import pandas as pd

from paths import LANL_TXT

# The LANL file has no header row, so we name the columns ourselves.
# This reads the whole file (all ~67M rows).
df = pd.read_csv(
    LANL_TXT,
    header=None,
    names=["time", "user", "computer"],
)

print("Columns:", list(df.columns))
print(df.head())
print("Shape:", df.shape)

# Count every row in the file (streams through it, uses almost no memory)
with open(LANL_TXT, "rb") as f:
    total_rows = sum(1 for _ in f)
print(f"Total rows in file: {total_rows:,}")

# Number of unique values in each column
print("\nUnique values per column:")
print(df.nunique())



