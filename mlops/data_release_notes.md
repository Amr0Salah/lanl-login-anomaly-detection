Prepared data for the MLOps example (CE and CT). **Do not replace this file.** A new version needs a new release.

| | |
|---|---|
| File | `pair_days.parquet` (16,139,656 bytes) |
| SHA-256 | `15726bb05295ce41a46e4a7fc450864e2612068875f75a2e33510be0e63cae66` |
| Days | 0–69, numbered from 0 |
| Rows | 1,885,389: one for each user, computer and day with at least one successful login |
| Created by | `src/prepare_evaluation_data.py` |

**Columns:** `u` (user number), `c` (computer number), `n` (logins), `night` (logins from 23:00 to 05:59), `off` (logins before 07:00 or from 19:00), `hours` (which hours of the day had logins, one bit per hour) and `day`.

## Source and licence

The data comes from *User-Computer Authentication Associations in Time* by A. D. Kent, Los Alamos National Laboratory, 2014 ([doi:10.11578/1160076](https://doi.org/10.11578/1160076)). LANL releases it under **CC0 1.0**, and this prepared file uses the same licence. LANL had already replaced the user and computer names with numbers.

The full LANL download used for days 28–69 was damaged. An undamaged, continuous section was recovered, and every login that overlapped with the first part of the data matched exactly. See [data/README.md](https://github.com/Amr0Salah/lanl-login-anomaly-detection/blob/main/data/README.md#later-days-for-the-evaluation).

## Limits

- **There are no attack labels.** CE and CT measure detection using simulated attacks.
- **Days 42–69 were already used for the final test**, so results on them are not a new independent test.
- No case decisions are included. No cases have been reviewed.
- Days 70 onwards are not included. They need a new test plan first.
