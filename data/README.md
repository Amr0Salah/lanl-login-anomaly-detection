# Data

The data files are **not included in Git** because they are large.

| Folder | File | Size | Source |
|---|---|---:|---|
| `raw/` | `lanl-auth-dataset-1-00.bz2` | 225 MB | Downloaded from LANL. Do not edit. |
| `interim/` | `lanl-auth-dataset-1-00.txt` | 1.2 GB | Created by `src/load_lanl.py` |
| `processed/` | `lanl-auth-dataset-1-00.parquet` | 280 MB | Created by `src/preprocess_lanl.py` |

## Get the data

1. Request `lanl-auth-dataset-1-00.bz2` from the [LANL dataset page](https://csr.lanl.gov/data/auth/).
2. Put it in `data/raw/`.
3. From the project root, run:

```zsh
.venv/bin/python src/load_lanl.py
.venv/bin/python src/preprocess_lanl.py
```

The second command is needed only for the additional experiments. The exploration, investigations and v1–v3 models use the `.txt` file.

## Format

Each line is one successful login, with no header row: `time,user,computer` (for example, `1,U1,C1`). `time` is a seconds offset that starts at 1, not a calendar date. The `.parquet` file adds `timestamp`, `hour` and `day_of_week`, based on a **made-up start date** of 2024-01-01.

LANL releases the data under CC0 1.0. For more details and the citation, see [DOCUMENTATION.md](../docs/DOCUMENTATION.md#3-data).

`src/import_DB.py` loads a separate Kaggle dataset. `kagglehub` stores it outside this project, and the models do not use it.
