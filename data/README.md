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

The second command is needed for the additional experiments. It also creates the data used for some report charts. The exploration and investigations use the `.txt` file. The detectors use the evaluation data below.

## Later days for the evaluation

| Folder | File | Size | Source |
|---|---|---:|---|
| `raw/later-days/` | `block-*.bz2` (2,557 files) | 404 MB | Undamaged section of the full LANL download |
| `processed/` | `evaluation_logins.parquet` | 573 MB | Created by `src/prepare_evaluation_data.py` (days 0–69) |
| `processed/` | `pair_days.parquet` | 16 MB | Created by `src/prepare_evaluation_data.py` |

The evaluation needs days 28–69. The full download (`lanl-auth-dataset-1.bz2`) used here was **damaged**: two of its 14,633 blocks failed their error checks, and some sections were missing. These steps were used to recover a continuous section:

1. Put a **copy** of the download in a new, empty folder. Allow at least 5 GB of space.
2. In that folder, run `bzip2recover lanl-auth-dataset-1.bz2`. This creates one file for each block.
3. Run `bzip2 -t` on each block file. Find a continuous, undamaged section that starts before day 28 and goes past day 69. Check the first and last times in each block, because **missing sections may only show up as a jump in time**.
4. Copy only those blocks to `data/raw/later-days/`. Keep their numbers in the file names so they stay in order. This project used blocks 473–3029, saved as `block-00473.bz2` to `block-03029.bz2`. **Other copies may need different blocks.**
5. Run `.venv/bin/python src/prepare_evaluation_data.py`.

The script needs `load_lanl.py` to be run first. It stops if a block is damaged, times go backwards, a day is missing, or any login in the overlap differs from part 00. In this project, all **27,295,559 overlapping logins matched exactly**. Logins from day 70 onwards are not saved or analysed, so they can be used for future tests.

## Format

Each line is one successful login, with no header row: `time,user,computer` (for example, `1,U1,C1`). `time` is a seconds offset that starts at 1, not a calendar date. The `.parquet` file adds `timestamp`, `hour` and `day_of_week`, based on a **made-up start date** of 2024-01-01.

LANL releases the data under CC0 1.0. For more details and the citation, see [DOCUMENTATION.md](../docs/DOCUMENTATION.md#3-data).

`src/import_DB.py` loads a separate Kaggle dataset. `kagglehub` stores it outside this project, and the models do not use it.
