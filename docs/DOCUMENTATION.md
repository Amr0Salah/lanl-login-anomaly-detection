# LANL Login Anomaly Detection: Technical Documentation

This document describes the data, preparation, features, models, tests, results and limitations of the project. For a short summary, see [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md).

## Contents

1. [Goal and scope](#1-goal-and-scope)
2. [Process summary](#2-process-summary)
3. [Data](#3-data)
4. [Data preparation](#4-data-preparation)
5. [Exploratory analysis](#5-exploratory-analysis)
6. [Account investigations](#6-account-investigations)
7. [Main model: v3](#7-main-model-v3)
8. [Additional experiments](#8-additional-experiments)
9. [Limitations](#9-limitations)
10. [How to reproduce the work](#10-how-to-reproduce-the-work)
11. [Files and outputs](#11-files-and-outputs)
12. [Recommended next steps](#12-recommended-next-steps)
13. [References](#13-references)

---

## 1. Goal and scope

The project applies **User and Entity Behaviour Analytics (UEBA)** to login records. It learns how accounts normally behave and ranks unusual activity for an analyst to review. The main target is **lateral movement**, where an attacker uses an account to move between computers. Account takeover and insider misuse can leave similar traces.

The project also tests two related ideas:

- **Recommendation:** which computers is a user likely to use?
- **Behavioural cloning:** which computer will a user log in to next? Here this means learning from recorded sequences. There is no simulator or decision-making agent.

**An alert means "unusual", not "malicious".** The data has no attack labels, so the project cannot measure how well it detects real attacks.

## 2. Process summary

| Step | What was done | Main file |
|---|---|---|
| 1 | Extracted and loaded the LANL file | [load_lanl.py](../src/load_lanl.py) |
| 2 | Checked its structure, row count and unique values | [read_header.py](../src/read_header.py) |
| 3 | Analysed time, users, computers and user-computer pairs | [analyze_lanl.py](../src/analyze_lanl.py), [eda_features.py](../src/eda_features.py) |
| 4 | Investigated four unusual accounts | [deepdive_users.py](../src/deepdive_users.py) |
| 5 | Compared v1–v3 on days 18–27, before and after fixing `new_foreign` | [ml_anomaly.py](../src/ml_anomaly.py) |
| 6 | Added timestamp, hour and weekday columns for the additional experiments | [preprocess_lanl.py](../src/preprocess_lanl.py) |
| 7 | Tested collaborative filtering, a sequence model and a second UEBA detector | [train_affinity.py](../src/train_affinity.py), [train_sequence.py](../src/train_sequence.py), [train_ueba.py](../src/train_ueba.py) |
| 8 | Prepared days 0–69 and calculated features using only earlier days | [prepare_evaluation_data.py](../src/prepare_evaluation_data.py), [detection_features.py](../src/detection_features.py) |
| 9 | Chose settings using days 28–41 and ran one final test on days 42–69 | [evaluate_detectors.py](../src/evaluate_detectors.py) |
| 10 | Ran extra checks on validation data only | [evaluate_checks.py](../src/evaluate_checks.py), [evaluate_extra_alerts.py](../src/evaluate_extra_alerts.py), [evaluate_gru.py](../src/evaluate_gru.py) |
| 11 | Saved v3 and created alerts and open cases | [score_days.py](../src/score_days.py), [triage_log.py](../src/triage_log.py) |

Steps 3–4 read the extracted text file directly. Step 5 and steps 9–11 use data prepared in step 8. Step 7 uses the output of step 6, which is also used for some charts in the report.

A separate Kaggle web-traffic dataset (282 rows, 16 columns) can be loaded with [import_DB.py](../src/import_DB.py). **It is not used in any analysis or model described here.**

### Day numbering

The scripts number days in two ways:

| Convention | Used in | Calculation |
|---|---|---|
| **From day 0** | Sections 5–7: exploration, investigations, main model and evaluation | `time // 86400` |
| **From day 1** | Section 8: additional experiments, days 1–28 | `(time - 1) // 86400 + 1` |

Add 1 to a day in the first convention to get the second: day 22 becomes day 23. Their boundaries differ by one second, so daily totals can differ slightly. The exploration and investigation scripts count the 25 logins in the final second of part 00 on day 27. The evaluation counts them on day 28, where they belong.

## 3. Data

### 3.1 Source

The data comes from Los Alamos National Laboratory (LANL): *User-Computer Authentication Associations in Time*. According to the [official dataset page](https://csr.lanl.gov/data/auth/):

- The full dataset has 708,304,516 **successful** logins by 11,362 users to 22,284 computers over nine months.
- User and computer names are anonymised. The collection dates are withheld.
- Some central computers (Active Directory servers) and their login events were removed.
- The data is released under CC0 1.0.

This project uses one of the nine parts, `lanl-auth-dataset-1-00.bz2`. LANL describes each part as covering 30 days, but the timestamps in this file cover **28 days**. The exploration and investigations use that measured range.

**Later days for evaluation:** the full dataset was downloaded, but the file is damaged. `bzip2` found errors in 2 of its 14,633 blocks. Some sections are also missing, because the times jump. One continuous section covers days 16–232, and every block in it passes its built-in error check. All **27,295,559 logins that overlap part 00 match exactly**. Days 28–69 come from this section, but there was no separate copy of those days to compare. Days 70–232 have not been analysed.

The prepared evaluation data covers days 0–69. It has **161,171,071 logins** and 1,885,389 user-computer-day rows.

### 3.2 Structure

Each line is one login. The file has no header row:

```text
1,U1,C1
1,U1,C2
2,U2,C3
```

| Field | Type | Meaning |
|---|---|---|
| `time` | Integer | Seconds offset, starting at 1. This is not a calendar timestamp. |
| `user` | Category | Anonymised account ID. The data does not say whether it is a person or a service. |
| `computer` | Category | Anonymised ID of the computer the user logged in to |

### 3.3 Size and quality

| Check | Result |
|---|---:|
| Login events | 67,054,840 |
| Users | 9,924 |
| Computers | 14,822 |
| Different user-computer pairs | 106,693 |
| Time range | 1–2,419,200 seconds (28 days) |
| Seconds with at least one login | 2,418,312 (888 have none) |
| Missing values | 0 |
| Exact duplicate rows | 0 |
| In time order | Yes |

### 3.4 What the data does not contain

The file has no attack labels, failed logins, source computer, IP address, location, login type or user role. It therefore cannot show password guessing, where a login came from, or whether the activity was authorised.

## 4. Data preparation

### 4.1 Loading

`load_lanl.py` extracts the archive once and keeps the original. It stores `time` as a 32-bit integer and the IDs as categories. The loaded table uses about 512 MB. Peak memory use is higher.

No rows were removed for data-quality reasons. The models turn IDs into number codes for grouping or lookup, and the **codes are not treated as quantities**. IDs follow the order in which users and computers first appear, so using the numbers as measurements would reveal time information.

### 4.2 Timestamp, hour and weekday

`preprocess_lanl.py` keeps the original fields and adds three columns:

| Added field | Calculation |
|---|---|
| `timestamp` | `2024-01-01 00:00:00 + (time - 1) seconds` |
| `hour` | Hour of `timestamp`, 0–23 |
| `day_of_week` | 0 = Monday to 6 = Sunday |

For example, `time = 112928` becomes `2024-01-02 07:22:07`. The result is saved as `lanl-auth-dataset-1-00.parquet`, with 6 columns.

**The start date is made up.** Elapsed time is exact, but the calendar dates, weekdays and clock times are assumptions. Activity is highest at hours 8–15, and the assumed Saturdays and Sundays have about half the average activity of other days. These patterns fit a working week, but do not prove the real dates or times.

## 5. Exploratory analysis

This section uses days **0–27**.

### 5.1 Time

- There are about 27.7 logins per second on average, with a peak of 1,025 at `time = 112928`.
- Activity is highest at hour 10, at 1.9 times the quietest hour (hour 3).
- The quietest hour still has 52% of peak activity. Automated accounts could explain this, but the data does not confirm it.
- Day 5 has the fewest logins, with about 0.5 million. The cause is unknown.

![Login activity over time](../results/features/f1_time.png)

### 5.2 Users

- The median user has 2,442 logins, uses 9 computers and is active on 21 days.
- Activity is uneven: the top 1% of users make 32.4% of logins, and the Gini coefficient is 0.74 (0 means every user is equally active).
- U12 is the busiest account, with 2,676,710 logins.
- For the median user, 71% of logins are to one computer.

### 5.3 Computers

| Users per computer | Computers | % of computers | % of logins |
|---|---:|---:|---:|
| 1 | 9,419 | 63.5% | 41.7% |
| 2–9 | 4,900 | 33.1% | 22.3% |
| 10–99 | 409 | 2.8% | 11.5% |
| 100 or more ("hubs") | 94 | 0.6% | 24.5% |

A computer with one user may be a personal workstation, and one with many users may be a server. The data does not confirm computer types.

### 5.4 User-computer pairs

- Only 0.0725% of possible user-computer pairs appear.
- After the first week, a median of about 2,144 new pairs appear each day. **New access alone is therefore common.**
- 30.3% of pairs are active on only one day.
- 67% of week-1 pairs are active again in week 4.

These results support comparing users with their own history and combining new access with other signals. They also show why the first days need a warm-up period: 42,177 pairs are "new" on day 0 only because the file starts there.

More detail is in the [analysis report](../results/exploration/report.md) and [feature report](../results/features/features_report.md). The per-user features in `user_features.csv` are for exploration. The anomaly models do not use that file.

## 6. Account investigations

Four accounts with unusually broad access were reviewed. This section uses days **0–27**. The explanations below are **hypotheses**, because the data cannot show intent or authorisation.

| Account | What the data shows | Possible explanation and action |
|---|---|---|
| **U8060** | Day 11: reached 71 new computers in 189 minutes and did not use 70 of them again. Day 22: reached 44 more, with a median of 104.5 logins each, and used 2 of them again. | **Highest priority for review.** Check who owns the account and whether the work was authorised. |
| **U5204** | Days 15–16: reached 124 new computers. U4258 had used 75 of them on day 1. | Possibly IT work. Check with the account owner. |
| **U4258** | Repeatedly uses over 100 computers in a day. Of 15 new computers on day 24, 13 were new to the network and 14 were used again. | Possibly an administrator setting up computers. |
| **U4075** | Uses 626 computers over 28 active days. 93.8% of its logins are at hour 15. | Possibly a scheduled job. |

Full details: [U8060](../results/investigations/deepdive_U8060.md), [U5204](../results/investigations/deepdive_U5204.md), [U4258](../results/investigations/deepdive_U4258.md) and [U4075](../results/investigations/deepdive_U4075.md). The U4258 overlap includes all computer types, including hubs.

## 7. Main model: v3

This section numbers days from **0**. The test plan, including the detectors, attacks, measures and rules for making choices, is in [EVALUATION_PLAN.md](EVALUATION_PLAN.md). It was saved in Git **before analysing any behaviour after day 27**.

### 7.1 Why Isolation Forest?

- **It needs no attack labels**, and this data has none.
- **It can combine several behaviour signals** without a hand-written rule for each combination.
- **It handles large numbers of user-days** without calculating the distance between every pair.

An Isolation Forest splits the data at random. Unusual rows tend to be separated in fewer splits, so they receive higher anomaly scores here. **The score is not the probability of an attack.** Unusually high and unusually low values can both raise the score.

### 7.2 User-days and time split

Each row describes **one user on one active day**. This gives more context than a single login, but can hide short bursts. The score is only available after the day ends.

| Days | Use | User-days |
|---|---|---:|
| 0–6 | Build user history | Not used to fit the models |
| 7–27 | Train the models | 148,459 |
| 28–41 | Validation: choose features, settings and alert limits | 100,049 |
| 42–69 | Final test: run once | 162,463 |
| 70–232 | Kept for future tests | Not analysed |

### 7.3 Use only earlier days

All detectors in the evaluation use [detection_features.py](../src/detection_features.py). Features for a day use that day's activity, along with user history and reference data from **earlier days only**. This also applies to training days.

- A **hub** is a computer with at least 100 users on earlier days.
- A computer's **likely owner** is the user who made **more than 50%** of its logins on earlier days. The computer must have **at least 10** earlier logins in total. Otherwise, its owner is **unknown**. This is an estimate, not an ownership record.
- A **routine account** used a median of at least 20 computers per active day, with at least 5 earlier active days. It may be an administrator account, but this is not confirmed.
- **"Unmanaged"** means that no routine account had used the computer on an earlier day. It does not show whether IT manages it.
- **ALS affinity** for each seven-day block uses a model trained only on earlier blocks.

Simulated attacks do not change this reference data or the scores of real user-days. [Automated tests](../tests/) check these rules, including ties, weak evidence, and same-day or future activity.

### 7.4 Features

These daily measurements are used to create some of the model features:

| Measurement | Definition |
|---|---|
| `computers` | Different computers used that day |
| `new_computers` | Computers the user had not used on an earlier day. Day 0 is excluded. |
| `new_single_touch` | New computers with 1–2 logins by the user that day |
| `new_foreign` | New non-hub computers with **another likely owner** |
| `new_unknown_owner` | New non-hub computers with an **unknown owner** |
| `owner_strength` | Total of the likely owners' shares of earlier logins, for computers counted in `new_foreign` |
| `new_to_network` | Computers new to the user that also first appear in the data that day |
| `new_unmanaged` | New computers with no earlier routine-account login |

v3 uses these 12 features:

| # | Feature | What it measures |
|---:|---|---|
| 1 | `log_events` | `log(1 + logins)`, which reduces the effect of very large counts |
| 2 | `hours_active` | Number of different hours with activity |
| 3 | `night_share` | Share of logins at hours 23 and 0–5 |
| 4 | `hub_share` | Share of logins to hubs |
| 5 | `dev_computers` | Change in `computers` |
| 6 | `dev_new_computers` | Change in `new_computers` |
| 7 | `dev_new_single_touch` | Change in `new_single_touch` |
| 8 | `dev_new_foreign` | Change in `new_foreign` |
| 9 | `dev_new_to_network` | Change in `new_to_network` |
| 10 | `dev_new_unmanaged` | Change in `new_unmanaged` |
| 11 | `computers_vs_own_avg` | `computers` compared with the user's average |
| 12 | `new_vs_own_avg` | `new_computers` compared with the user's average |

Features 5–12 compare the day with **the same user's earlier active days**:

```text
z     = (today - previous mean) / (previous standard deviation + 1)
dev   = sign(z) × log(1 + |z|)
ratio = today / (previous mean + 1)
```

If there is no history, `z` is today's value, and the ratio uses today's value as the mean. Several features overlap, so they are not separate evidence.

### 7.5 Versions and settings

| Version | Main idea | Ownership feature chosen | Features |
|---|---|---|---:|
| **v1** | Mainly uses the log of access counts | Owner strength | 11 |
| **v2** | Replaces these with changes from the user's history | Owner strength | 11 |
| **v3** | Adds `dev_new_unmanaged` and puts days with **fewer than two new computers** below all other days | `new_foreign` | 12 |

All three use 300 trees, `max_samples=4096` and random seed 0. v3 subtracts 10 from the scores of days with fewer than two new computers. **v3 gives low priority to attacks that use fewer than two new computers in a day.**

Settings were chosen using average recall at the 0.5% limit on validation data. If options were within 1 percentage point of the best, the plan used the number of features, then the share of alerts from users with at least three alert days, then the order listed in the plan.

### 7.6 The `new_foreign` fix

In the old version, likely owners came from days 0–17, including the training days. Computers with an unknown owner were also counted as another user's.

| New non-hub pairs | Training, days 7–17 | Days 18–27 |
|---|---:|---:|
| **Old:** counted as another user's | 74.9% | **100.0%** |
| **Fixed:** another likely owner | 43.0% | 42.6% |
| **Fixed:** unknown owner | 57.0% | 57.4% |

With the new time split, 42.8% of these pairs have another likely owner in training and 51.9% in validation. Some of this difference may come from having more earlier data in validation.

If a computer is new to a user, that user **cannot already be its owner**. Four ownership options were therefore compared. These are v3's average recalls on validation data:

| Ownership features | No minimum | At least 1 new computer | At least 2 new computers |
|---|---:|---:|---:|
| None | 53.0% | 54.3% | 56.9% |
| **`new_foreign`** | 59.4% | 60.1% | **61.7% (chosen)** |
| `new_foreign` and `new_unknown_owner` | 57.8% | 58.8% | 60.8% |
| Owner strength | 60.4% | 61.0% | 62.1% |

The best `new_foreign` and owner strength options are within 1 point. They also tie on the first two tie-breakers, so the option listed first was chosen.

**Effect on v1–v3:** the old and fixed methods were tested on the same attacks in days 18–27. This is **not an independent test**. The table shows average recall across five sets of attacks at the 0.5% limit:

| Model | Ordinary users: old → fixed | Routine accounts: old → fixed |
|---|---:|---:|
| v1 | 82.8% → 88.2% | 100% → 100% |
| v2 | 81.2% → 88.2% | 86.7% → 86.7% |
| v3 | 91.4% → 93.6% | 86.7% → 86.7% |

v3's lead is smaller after the fix. On the original 115 attacks, its ordinary-user recall stays at 93%. In its top 0.1% alerts on the original data, 48 of 68 stay the same. One is now from a routine account (U4075).

**Comparison check:** the first version matched only 25 of 54 saved recall results. The original script sorted IDs like text, so the same seed chose different attacks. With the original order, all 115 attacks and 1,100 rows of simulated logins matched. The old alert table also matched, as did 52 of 54 recall results. The other two each differ by one attack.

See the [full comparison](../results/anomaly_detection/ml_report.md).

### 7.7 Final test

The test compares seven detectors on nine types of simulated attack. Each type counts equally in **average recall**, the main measure. Detectors use fixed alert limits set from the highest-scoring **0.5% of real user-days in validation**. The test ran once on days 42–69, using the saved settings.

| Detector | Average recall | 95% confidence interval | Validation | Real alerts per day |
|---|---:|---:|---:|---:|
| **v3 (main model)** | **62.3%** | 61.8–62.7% | 61.7% | 23.6 |
| Rule 2: count new low-affinity computers | 61.5% | 61.1–61.9% | 62.2% | 20.5 |
| v2 | 59.6% | 59.0–60.2% | 58.0% | 19.9 |
| v1 | 58.7% | 58.2–59.1% | 58.0% | 21.2 |
| UEBA | 54.3% | 53.8–54.8% | 55.2% | 18.9 |
| Rule 1: count new computers | 49.1% | 48.7–49.5% | 49.8% | 20.9 |
| LOF | 31.7% | 28.8–33.9% | 30.4% | 26.9 |

- **v3 compared with Rule 2:** the 95% confidence interval for v3's lead is **0.3–1.3 percentage points**. However, v3 creates more real alerts (23.6 compared with 20.5 per day). With each 0.5% limit set using real activity from the test days, v3 catches 63.8% and Rule 2 catches 62.9%. The confidence interval does not apply to this second comparison.
- **v3 compared with Rule 1:** v3's lead is 12.6–13.7 points.
- **Similar results in validation:** v3 catches 61.7% in validation and 62.3% in the final test. Rule 2 was slightly ahead in validation.

Recall by attack type at the 0.5% validation limit:

| Simulated attack | v1 | v2 | **v3** | UEBA | Rule 1 | Rule 2 | LOF |
|---|---:|---:|---:|---:|---:|---:|---:|
| Burst 3 | 89% | 88% | **98%** | 54% | 18% | 95% | 0% |
| Burst 5 | 100% | 100% | **100%** | 100% | 100% | 100% | 9% |
| Burst 10 | 100% | 100% | **100%** | 100% | 100% | 100% | 99% |
| Burst 20 | 100% | 100% | **100%** | 100% | 100% | 100% | 100% |
| Routine account | 100% | 98% | **100%** | 100% | 100% | 100% | 70% |
| Popular computers | 20% | 30% | **50%** | 30% | 18% | 52% | 0% |
| One new computer | 4% | 4% | **3%** | 1% | 1% | 1% | 1% |
| Slow | 13% | 11% | **8%** | 3% | 4% | 5% | 4% |
| Familiar computers at night | 2% | 5% | **1%** | 1% | 1% | 0% | 1% |

Percentages are rounded, so 100% does not always mean that every attack was caught.

**No detector catches more than 14% of any of the last three types.** Only 13 routine accounts were attacked, so those results are uncertain.

The 95% confidence intervals use 2,000 bootstrap samples. Each sample resamples user accounts, including all their attacks. This allows for repeated attacks on the same account. Attacks from different accounts may still be related.

Full results: [final_test.json](../results/evaluation/final_test.json), [saved settings](../results/evaluation/frozen_settings.json) and [validation options](../results/evaluation/validation_options.csv).

### 7.8 Extra checks on validation data

These checks **did not change the saved settings or the final test**.

| Check | Result |
|---|---|
| **Five model seeds** | v3's average recall is 61.5–62.7%. Rule 2 (62.2%) is within this range. |
| **Without the likely-owner feature** | v3 falls by 4.8 points, the largest drop |
| **Without `new_to_network`** | v3 rises by 2.3 points. The feature was not removed because the settings were already saved. |
| **Other ownership limits** | v3's average recall is 61.7–62.4%, so the limits have little effect |
| **At least three new computers** | v3 catches 63.5%. Three was not one of the planned options, so it was not used. |
| **Separate routine-account detectors** | None is clearly better than v3. There are only 160 user-days from 12 accounts. |

These methods add alerts only on days with fewer than two new computers:

| Method | Real alerts per day | One new computer | Slow | Familiar, at night | Average recall |
|---|---:|---:|---:|---:|---:|
| v3 | 35.8 | 3.6% | 9.2% | 0.4% | 61.7% |
| v3 + separate forest, 0.25% extra | 53.6 | 19.6% | 28.2% | 3.4% | 66.0% |
| v3 + separate forest, 0.5% extra | 71.5 | 35.6% | 46.2% | 5.4% | **70.0%** |
| v3 + change in night logins, 0.5% extra | 71.5 | 3.8% | 11.0% | 48.6% | 67.3% |

With a 1% limit, v3 catches 67.3% on average and creates about 71 alerts per day. The separate forest does better with a similar number of alerts, but **needs an independent test on days 70 onwards**.

**GRU surprise score:** this GRU was trained on days 0–27 and tested on validation days 28–41. Each user-day's score is the highest surprise (`-log(probability)`) for the first visit to any computer that day. Attack scores also include the added computers.

| Method | Real alerts per day | One new computer | Slow | Familiar, at night | Average recall |
|---|---:|---:|---:|---:|---:|
| Surprise score alone, 0.5% limit | 35.8 | 13.2% | 34.6% | 0.6% | 16.2% |
| v3 + surprise, 0.25% extra | 53.6 | 11.2% | 32.4% | 0.6% | 65.2% |
| v3 + surprise, 0.5% extra | 71.5 | 21.4% | 49.0% | 0.8% | 68.2% |

For comparison, Rule 2's average recall is 62.2%, and Rule 1's is 49.8%. The surprise score's average ROC-AUC is 0.956, but **its average recall is low at small alert limits**. It is most useful for slow attacks. As a source of extra alerts, the separate forest does better on average (70.0%) with the same number of alerts. This test uses one trained GRU and validation data only.

Full results: [validation checks](../results/evaluation/validation_checks.json), [extra alerts](../results/evaluation/validation_extra_alerts.json) and [GRU](../results/evaluation/validation_gru.json).

### 7.9 Saved model and alerts

`score_days.py` saves v3 with its settings, fixed alert limit and checksums for its feature code and data. It rebuilds the reference data and user history from the prepared data. It stops if the data, feature code or scikit-learn version changes.

On days 42–69, it creates **661 alerts from 579 users**, matching the final test. There are 0–72 alerts per day. Of these, 11 are from routine accounts. The results include login times and the computers used. The case log has one open case for each alert, plus **50 random user-days without alerts** to help find missed attacks.

U8060 has alerts on days 45, 46 and 49. On day 45, it used 103 computers, **90 of them new to it**. This is the fourth-highest score. The reason is unknown, and **no case has been reviewed**.

See the [incident triage guide](INCIDENT_TRIAGE.md) and [saved alerts](../results/alerts/).

## 8. Additional experiments

These experiments were done after the original v3 and do not replace it. This section numbers days from **1 to 28**. The scripts now save their results and settings as JSON. Most recorded results below are from 24 November 2026. A full run in a clean environment on 29 November had the same ALS and UEBA results after rounding. The GRU results also matched after rounding, but its model weights were different.

### 8.1 Collaborative filtering

**Goal:** learn which computers suit each user, based on user-computer login patterns.

**Method:** implicit-feedback alternating least squares (ALS) learns 64 numbers for each user and each computer. Multiplying matching numbers and adding the results gives an **affinity score**. A higher score means a better fit, but the score is not a probability. The model gives frequent pairs more weight, using `1 + 10 × log(1 + login count)`. It uses regularisation of 0.1 and 12 iterations.

**Split:** training on days 1–21, testing on days 22–28. Recommendations were tested on 4,515 users with training history and new test-period computers. There were 11,258 new pairs before users without training history were removed.

| Test | ALS | Popularity |
|---|---:|---:|
| Recall@10 for new computers | **0.342** | 0.269 |
| ROC-AUC: actual new pairs vs random computers | 0.762 | **0.798** |
| ROC-AUC: actual new pairs vs popularity-weighted computers | **0.685** | 0.482 |

ALS gives better recommendations, but the results for separating actual access from simulated access are mixed. The last comparison **puts popularity at a disadvantage**, because the simulated computers were also chosen by popularity. Some simulated pairs may also be ones the user really used: each is resampled only once if it appeared in training, and test-period pairs are not excluded. Computers not seen in training have no learned pattern and score zero.

### 8.2 Sequence model

**Goal:** predict the next different computer a user logs in to.

**Method:** a gated recurrent unit (GRU), a type of neural network for sequences, uses the user ID and earlier computers in order. Back-to-back logins to the same computer are combined, leaving 39,599,618 logins. The model does not use the time of day or the time between logins.

| Setting | Value |
|---|---|
| User and computer representations | 64 values each |
| GRU hidden size | 256 |
| Training | Adam, learning rate 0.002, batch size 128, 3 epochs |
| Training data | 167,692 windows of up to 64 predictions, with at most 64 windows per user |
| Test data | Up to the first 200 predictions per user from day 22 onwards |
| Training loss by epoch | 1.982, 0.858, 0.770 |

| Method | Top-1 accuracy | Top-10 accuracy |
|---|---:|---:|
| **GRU** | **0.708** | **0.962** |
| Previous → next computer (Markov) | 0.628 | 0.954 |
| User's most-used computers | 0.607 | 0.950 |

The test has 1,129,890 predictions, and the GRU's perplexity is 3.4. The GRU is 8.0 percentage points better than Markov for top-1 accuracy, but only 0.8 points better for top-10. Because of the 200-prediction limit, results for busy users may cover only the start of the test period. The two simpler methods use each user's full training history, while the GRU's training windows are capped.

**This tests prediction, not attack detection.** For a separate validation test of the surprise score, see [section 7.8](#78-extra-checks-on-validation-data).

### 8.3 Second UEBA detector

**Goal:** test whether user and peer patterns can help find unusual user-days.

| Period | Purpose | User-days |
|---|---|---:|
| Days 1–14 | Train a separate ALS model and count users per computer | Not used to fit the detector |
| Days 8–14 | Calculate each user's normal activity | Not used to fit the detector |
| Days 15–21 | Fit the Isolation Forest | 50,037 |
| Days 22–28 | Test | 51,023 |

The detector uses 300 trees, random seed 0 and scikit-learn's default values for other model settings. It uses these 12 features:

| # | Feature | Definition |
|---:|---|---|
| 1 | `log_events` | `log(1 + logins)` |
| 2 | `n_computers` | Different computers used |
| 3 | `n_new_computers` | Computers not used by this user on an earlier day |
| 4 | `new_low_affinity` | New computers with affinity below 0.05 |
| 5 | `frac_off_hours` | Share of logins before 07:00 or from 19:00, using the assumed clock |
| 6 | `affinity_min` | Lowest affinity among the day's computers |
| 7 | `affinity_mean` | Average affinity, counting each computer once |
| 8 | `rare_computers` | Computers with 0 or 1 users in days 1–14 |
| 9 | `z_events` | Change in `log_events` from the user's normal |
| 10 | `z_computers` | Change in `n_computers` from the user's normal |
| 11 | `z_new` | Change in `n_new_computers` from the user's normal |
| 12 | `is_weekend` | 1 for an assumed Saturday or Sunday, otherwise 0 |

The `z_` features use `(today - user's mean) / max(user's standard deviation, 0.5)`. If the user has no history in days 8–14, the mean is the average of the user means. If the standard deviation is unavailable, including when there is only one day of history, it is set to 1.

`rare_computers` can include a user's own computer. A near-zero affinity can also mean there is no history. Neither is suspicious by itself.

**Test:** simulated attacks were added to the same 300 user-days, one scenario at a time. Both use computers that the victim had not used in days 1–21, with more popular computers more likely to be chosen. Each computer receives 1–3 logins.

- **Lateral movement:** 5–15 computers at hours 0–5
- **Stealthy takeover:** 1–3 computers at hours 9–16

The alert limit is the top 1%, or about 511 user-days across the test period.

| Scenario | Method | ROC-AUC | Caught in top 1% |
|---|---|---:|---:|
| Lateral movement | UEBA model | 0.999 | 97.7% |
| Lateral movement | Count new computers | 0.999 | **100.0%** |
| Lateral movement | Count new low-affinity computers | 0.999 | 97.3% |
| Stealthy takeover | UEBA model | 0.925 | 21.0% |
| Stealthy takeover | Count new computers | **0.954** | 12.7% |
| Stealthy takeover | Count new low-affinity computers | 0.921 | **23.0%** |

**The UEBA model did not consistently beat the simple rules.** An earlier version had ROC-AUCs of 0.998 for lateral movement and 0.875 for stealthy takeover, and caught 91.3% and 6.7%. Two features (`new_low_affinity` and `z_new`) were then added, and the period used for each user's normal activity was changed. All of this happened at once, so the effect of each change is unknown.

These changes were made after seeing test results, and the final test reused the same week and victim user-days. The 0.05 affinity limit was also chosen after looking at similar simulated access. **The final scores are likely optimistic.**

In the original data, U4075 takes up 6 of the UEBA model's [20 highest-scoring user-days](../results/additional_experiments/top_alerts_test_week.csv). The evaluation in [section 7.7](#77-final-test) tests an updated UEBA detector that uses only earlier days for its history and reference data.

**Do not compare these results with the final test.** They use different simulated attacks, victims, features, time periods and numbers of attacks.

## 9. Limitations

### Data

1. **There are no attack labels.** Precision, F1, recall and the false-positive rate for real attacks are unknown.
2. **The data is incomplete.** It has only successful logins, and some Active Directory servers were removed. It also has no source computers or user roles.
3. **The full download is damaged.** The evaluation uses one continuous section that passes its error checks. Its overlap matches part 00, but there was no separate copy of days 28–69 to compare.
4. **The data covers one network.** "New" means new in this data. Real dates, weekdays and clock times are unknown.

### Evaluation

5. **The simulated attacks are simplified.** Some features directly measure what they add. The nine types count equally, which may not match how often they happen.
6. **The confidence intervals are limited.** They allow for repeated attacks on the same accounts, but not for other networks, time periods or attack types. The final test uses one trained model for each detector.
7. **There are few routine accounts.** The final test attacks only 13, and their administrator role is not confirmed.
8. **Days 42–69 are no longer independent.** Any changes based on their results need a new test on later days.
9. **The extra checks use validation data only.** They suggest ideas but are not independent tests.
10. **The days 18–27 comparison is not independent.** It shows the effect of the `new_foreign` fix.

### v3

11. **v3 is only slightly better than Rule 2.** It also creates more real alerts when both use their validation alert limits.
12. **v3 has blind spots.** It misses most slow attacks, attacks using one new computer, and attacks that use familiar computers at night. In the final test, it catches 8%, 3% and 1% of these attacks.
13. **Likely owners are estimates.** They are based on earlier logins, not ownership records. Many new computers have an unknown owner.
14. **Attacks may be in the training data or user history.** Reviewed decisions can help remove confirmed attacks, but some may still be missed. No decisions have been recorded.
15. **This is not a live system.** It scores complete days from prepared data and is not connected to account, computer, change or security records.

## 10. How to reproduce the work

### 10.1 Requirements

The recorded environment uses macOS, **Python 3.14.0** and 16 GB of memory. Allow at least 3.5 GB of disk space for all data files, plus space for Python packages. The full LANL download needs another 2.3 GB. The sequence model uses the Apple GPU when available and otherwise uses the CPU.

Place `lanl-auth-dataset-1-00.bz2` in `data/raw/`. It can be requested from the [LANL dataset page](https://csr.lanl.gov/data/auth/). Then run these commands **from the project folder**:

```zsh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

[requirements.txt](../requirements.txt) lists the main package versions. `kagglehub` is needed only for the separate Kaggle loader.

### 10.2 Run the project

> **These scripts overwrite most existing outputs.** Back up any results and models you want to keep. Existing evaluation settings, final test results and case logs are protected, as explained below.

**Exploration and investigations:**

```zsh
.venv/bin/python src/load_lanl.py
.venv/bin/python src/analyze_lanl.py
.venv/bin/python src/eda_features.py
.venv/bin/python src/deepdive_users.py U4075 U5204 U4258 U8060
```

**Prepare the evaluation data.** The [data guide](../data/README.md) explains how to get the later days.

```zsh
.venv/bin/python src/prepare_evaluation_data.py
```

**Run the tests, compare v1–v3 before and after the fix, and create alerts:**

```zsh
.venv/bin/python -m unittest discover -s tests
.venv/bin/python src/ml_anomaly.py
.venv/bin/python src/evaluate_checks.py
.venv/bin/python src/evaluate_extra_alerts.py
.venv/bin/python src/evaluate_gru.py
.venv/bin/python src/score_days.py fit
.venv/bin/python src/score_days.py score --first 42 --last 69
```

**The main evaluation has already been run:**

```zsh
.venv/bin/python src/evaluate_detectors.py select
.venv/bin/python src/evaluate_detectors.py test
```

Both commands stop if their results already exist. `test` also checks that the saved settings and evaluation code are committed and have not changed. To check the results again, use a **separate copy** of the project. This would repeat the test, but **would not be a new independent test**. Repeating `select` can also save different settings if the code or package versions have changed.

**Additional experiments:**

```zsh
.venv/bin/python src/preprocess_lanl.py
.venv/bin/python src/train_affinity.py
.venv/bin/python src/train_sequence.py
.venv/bin/python src/train_ueba.py
```

**Build the report and collect the website files.** This needs the Parquet file from `preprocess_lanl.py`:

```zsh
.venv/bin/python src/build_report.py
.venv/bin/python src/build_site.py
```

`train_sequence.py` takes about 10 minutes and `evaluate_gru.py` takes about 17 minutes on the recorded Apple GPU. Results may vary slightly between devices or package versions, especially for the GRU. Delete `models/evaluation_gru.pt` to train the GRU in `evaluate_gru.py` again.

**Clean environment check (29 November 2026):** all packages in `requirements.txt` installed and loaded. The `.bz2` extraction, data preparation and all three additional experiments ran from the original archive. The extracted text, Parquet file and UEBA's top 20 user-days matched exactly.

## 11. Files and outputs

| Location | Contents |
|---|---|
| `data/raw/`, `data/interim/`, `data/processed/` | Original `.bz2`, extracted `.txt` and prepared `.parquet` data |
| [src/](../src/) | All scripts. File locations are set in [paths.py](../src/paths.py). |
| [lanl_common.py](../src/lanl_common.py) | Shared data loading and ALS code for the additional experiments |
| [results/exploration/](../results/exploration/) | Analysis report, tables and charts |
| [results/investigations/](../results/investigations/) | Account investigations |
| [results/features/](../results/features/) | Feature report, charts and per-user table |
| [results/evaluation/](../results/evaluation/) | **Validation, saved settings, final test and extra checks** |
| [results/alerts/](../results/alerts/) | **Alerts from days 42–69, computers used and open cases** |
| [tests/](../tests/) | Automated tests for features and case records |
| [results/anomaly_detection/](../results/anomaly_detection/) | Days 18–27 results for v1–v3, before and after the `new_foreign` fix |
| [results/reports/index.html](../results/reports/index.html) | Full public report with 18 pages and all 14 figures, built by `src/build_report.py`. Result tables, charts and the main numbers are updated automatically. Other numbers are written by hand in `src/report/content.html`. |
| `models/v3_detector.joblib` | Saved v3 model, settings, alert limit and checksums |
| `models/evaluation_*` | Weekly ALS models and the GRU used in the evaluation |
| `models/affinity_als.npz` | ALS model trained on days 1–21 |
| `models/next_computer_gru.pt` | Sequence model weights and basic settings |
| `models/ueba_detector.joblib` | Second UEBA detector and the data it needs for features, except each pair's first-use day |
| [results/additional_experiments/](../results/additional_experiments/) | Recorded results from the additional experiments, and the second UEBA detector's 20 highest-scoring user-days |

The UEBA detector trains its own ALS model on days 1–14 and does not use `affinity_als.npz`. Only load `.joblib` files from trusted sources, because loading one can run code.

The HTML report was expanded and corrected on 29 November 2026. The figures with known errors have since been corrected. For how the project developed, see [PROCESS.md](PROCESS.md).

## 12. Recommended next steps

1. **Ask analysts to review the open cases.** Start with U8060 on days 11, 22, 45, 46 and 49. Days 11 and 22 need to be added to the case log. Also review the random sample without alerts.
2. **Test with real attack labels.** LANL's [Comprehensive, Multi-Source Cyber-Security Events](https://csr.lanl.gov/data/cyber1/) dataset includes red-team events. LANL's page does not say whether its IDs match this project's data. Use its labels only with **that dataset's own login records**.
3. **Plan a new version.** Consider extra alerts for quiet attacks, at least three new computers, and removing `new_to_network`. Include Rule 2. Choose settings on validation data, then run one new test on data from day 70 onwards.
4. **Collect more data on routine accounts.** Confirm their roles before building a separate detector.
5. **Prepare for live use.** Connect organisational and security records, and complete security, privacy and legal reviews. Then run the system in shadow mode.

## 13. References

1. A. D. Kent, "User-Computer Authentication Associations in Time," Los Alamos National Laboratory, 2014. [doi:10.11578/1160076](https://doi.org/10.11578/1160076)
2. A. Hagberg, N. Lemons, A. Kent and J. Neil, "Connected Components and Credential Hopping in Authentication Graphs," *2014 Tenth International Conference on Signal-Image Technology and Internet-Based Systems (SITIS)*, IEEE, 2014. [doi:10.1109/SITIS.2014.95](https://doi.org/10.1109/SITIS.2014.95). LANL lists this paper under a shorter title.
3. Los Alamos National Laboratory, [dataset page](https://csr.lanl.gov/data/auth/).
4. F. T. Liu, K. M. Ting and Z.-H. Zhou, "Isolation Forest," *2008 Eighth IEEE International Conference on Data Mining (ICDM)*, pp. 413–422. [doi:10.1109/ICDM.2008.17](https://doi.org/10.1109/ICDM.2008.17)
5. Y. Hu, Y. Koren and C. Volinsky, "Collaborative Filtering for Implicit Feedback Datasets," *2008 Eighth IEEE International Conference on Data Mining (ICDM)*, pp. 263–272. [doi:10.1109/ICDM.2008.22](https://doi.org/10.1109/ICDM.2008.22)
6. A. D. Kent, "Comprehensive, Multi-Source Cybersecurity Events," Los Alamos National Laboratory, 2015. [doi:10.17021/1179829](https://doi.org/10.17021/1179829)
