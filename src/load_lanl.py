import bz2
import os
import shutil

import pandas as pd

from paths import LANL_BZ2, LANL_TXT

BZ2_FILE, TXT_FILE = LANL_BZ2.name, LANL_TXT.name
bz2_path, txt_path = LANL_BZ2, LANL_TXT
os.makedirs(txt_path.parent, exist_ok=True)

# 1. Extract the .bz2 (only the first time; the original .bz2 is kept)
if not os.path.exists(txt_path):
    print(f"Extracting {BZ2_FILE} -> {TXT_FILE} ...")
    with bz2.open(bz2_path, "rb") as src, open(txt_path, "wb") as dst:
        shutil.copyfileobj(src, dst, length=16 * 1024 * 1024)

# 2. Load into a DataFrame
#    Each line is: time,user,computer  (e.g. "1,U1,C1"), no header row.
#    user/computer are stored as categories to keep memory low (~67M rows).
print(f"Loading {TXT_FILE} ...")
df = pd.read_csv(
    txt_path,
    header=None,
    names=["time", "user", "computer"],
    dtype={"time": "int32", "user": "category", "computer": "category"},
    engine="pyarrow",
)

print("Shape:", df.shape)
print(f"Memory: {df.memory_usage(deep=True).sum() / 1024**2:.0f} MB")
print(df.head())
