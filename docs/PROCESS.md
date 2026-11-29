# Project Process

This document explains how the project developed: what was tried, what went wrong, what changed and why. For methods and full results, see [DOCUMENTATION.md](DOCUMENTATION.md).

**About this record:**

- It was written on 29 November 2026 using working notes, saved results and file dates. It was not written as each step happened.
- The dates show when the work was done. **Git commit dates show when the files were committed**, so they can be different.
- Git contains the final files, not every earlier version. This document describes important earlier versions and mistakes.
- If there is no record of why a decision was made, this document says so.

Days are numbered **0–27**, except in section 4, where they are numbered **1–28**.

## 1. Loading and checking the data

**17–24 November 2026**

**Goal:** load the data and understand its structure.

**What was done**

1. The first dataset was a small Kaggle web-traffic dataset with 282 rows. `import_DB.py` downloads it and finds the CSV file automatically, instead of using a fixed filename. The LANL analysis and models do not use this dataset.
2. The project then moved to one part of the LANL login dataset. Its 225 MB archive becomes a 1.2 GB text file with **67,054,840 logins**.
3. The file has no header row, so the columns were named `time`, `user` and `computer`.

**Problems and changes**

| Problem | What changed |
|---|---|
| Homebrew's Python did not allow packages to be installed for the whole system. | The project uses its own virtual environment, `.venv`. |
| User and computer names repeat many times, so storing them as ordinary text would use a lot of memory. | `load_lanl.py` stores them as categories. The loaded table uses about 512 MB. A separate run of `read_header.py`, which does not use categories, reached about 3 GB at its peak. These figures measure different things, so they cannot be compared directly. |
| The first preview read only 10 rows, so its shape was `(10, 3)`. | The row limit was removed. The table's shape and a separate line count both gave 67,054,840 rows. |

**What was learned**

- The file has 9,924 users, 14,822 computers and 2,418,312 different time values.
- `time` counts seconds over 28 days. **The real dates cannot be found from this file.** LANL's website also says that the collection dates are withheld.
