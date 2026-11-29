# LANL Login Anomaly Detection: Technical Documentation

This document describes the data, preparation, features, models, tests, results and limitations of the project. For a short summary, see [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md).

## Contents

1. [Goal and scope](#1-goal-and-scope)
2. [Process summary](#2-process-summary)
3. [Data](#3-data)
4. [Data preparation](#4-data-preparation)
5. [Exploratory analysis](#5-exploratory-analysis)
6. [Account investigations](#6-account-investigations)
7. [Chosen model: v3 tuned Isolation Forest](#7-chosen-model-v3-tuned-isolation-forest)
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
| 5 | Compared three Isolation Forest versions and chose **v3 tuned** | [ml_anomaly.py](../src/ml_anomaly.py) |
| 6 | Added timestamp, hour and weekday columns for the additional experiments | [preprocess_lanl.py](../src/preprocess_lanl.py) |
| 7 | Tested collaborative filtering, a sequence model and a second UEBA detector | [train_affinity.py](../src/train_affinity.py), [train_sequence.py](../src/train_sequence.py), [train_ueba.py](../src/train_ueba.py) |

Steps 3–5 read the extracted text file directly. Only step 7 uses the output of step 6.

A separate Kaggle web-traffic dataset (282 rows, 16 columns) can be loaded with [import_DB.py](../src/import_DB.py). **It is not used in any analysis or model described here.**

### Day numbering

The scripts number days in two ways:

| Convention | Used in | Calculation |
|---|---|---|
| **Days 0–27** | Sections 5–7: exploration, investigations, v1–v3 | `time // 86400` |
| **Days 1–28** | Section 8: additional experiments | `(time - 1) // 86400 + 1` |

Add 1 to a day in the first convention to get the second: v3 day 22 is UEBA day 23. Their boundaries differ by one second, so daily totals can differ slightly. In the first convention, the final second falls on "day 28". The exploratory scripts keep its 25 events, so some accounts show 29 active days. `ml_anomaly.py` removes them.

## 3. Data

### 3.1 Source

The data comes from Los Alamos National Laboratory (LANL): *User-Computer Authentication Associations in Time*. According to the [official dataset page](https://csr.lanl.gov/data/auth/):

- The full dataset has 708,304,516 **successful** logins by 11,362 users to 22,284 computers over nine months.
- User and computer names are anonymised. The collection dates are withheld.
- Some central computers (Active Directory servers) and their login events were removed.
- The data is released under CC0 1.0.

This project uses one of the nine parts, `lanl-auth-dataset-1-00.bz2`. LANL describes each part as covering 30 days, but the timestamps in this file cover **28 days**. All project results use that measured range.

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
- After the first week, a median of about 2,150 new pairs appear each day. **New access alone is therefore common.**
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

## 7. Chosen model: v3 tuned Isolation Forest

`ml_anomaly.py` records **v3 tuned** as the chosen model (`CHOSEN = "v3 tuned"`). This section uses days **0–27**.

### 7.1 Why Isolation Forest?

- **It needs no attack labels**, and this file has none.
- **It can combine several behaviour signals** without a hand-written rule for each combination.
- **It handles tens of thousands of user-days** without calculating the distance between every pair.

An Isolation Forest splits the data at random. Unusual rows tend to be separated in fewer splits, so they receive higher anomaly scores here. **The score is not the probability of an attack.** The model also does not know whether a high or low value is suspicious: either can be unusual.

Other unsupervised algorithms, such as One-Class SVM and Local Outlier Factor, were not tested. The results support v3 over v1 and v2 for this project's goals, not Isolation Forest over every alternative.

### 7.2 Unit of analysis and time split

Each row describes **one user on one active day**. A daily view gives more context than a single login, but can hide short bursts and delays the result until the end of the day.

| Period | Purpose | User-days |
|---|---|---:|
| Days 0–6 | Warm-up: build access history | Not used to fit the model |
| Days 7–17 | Fit the model | 81,249 |
| Days 18–27 | Score and compare the models | 67,210 |

Splitting by time keeps test rows out of model fitting. However, all three versions were compared on the same test period, and there was no separate validation period. Real attacks may also be present in the training period.

Hubs and computer owners are identified from days 0–17. Routine accounts are identified from days 7–17. A user's own history is updated with each earlier active day, including earlier test days.

### 7.3 Base measurements

| Measurement | Definition |
|---|---|
| `computers` | Different computers used that day |
| `new_computers` | Computers the user had not used on an earlier day. Day 0 is excluded. |
| `new_single_touch` | New computers with 1–2 logins by the user that day |
| `new_foreign` | New non-hub computers whose reference owner is not this user, **including computers with no known owner** |
| `new_to_network` | Computers new to the user that also first appear anywhere in the file that day |
| `new_unmanaged` | New computers that no routine account had used on an earlier day |

- A **hub** has at least 100 users in days 0–17.
- A computer's **owner** is the user with the most logins to it in days 0–17. This is an estimate, not an ownership record.
- A **routine account** uses a median of at least 20 computers per active day in days 7–17. There are 15. Their administrator role is inferred, not confirmed.
- **"Unmanaged"** only means no earlier routine-account login was seen. It does not show how the computer is managed.

### 7.4 The 12 features in v3

| # | Feature | What it measures |
|---:|---|---|
| 1 | `log_events` | `log(1 + logins)`, which reduces the effect of very large counts |
| 2 | `hours_active` | Number of different hours with activity |
| 3 | `night_share` | Share of logins at hours 23 and 0–5 |
| 4 | `hub_share` | Share of logins to hubs |
| 5 | `dev_computers` | Change in computers used |
| 6 | `dev_new_computers` | Change in new computers |
| 7 | `dev_new_single_touch` | Change in new computers with 1–2 logins |
| 8 | `dev_new_foreign` | Change in `new_foreign` |
| 9 | `dev_new_to_network` | Change in `new_to_network` |
| 10 | `dev_new_unmanaged` | Change in `new_unmanaged` |
| 11 | `computers_vs_own_avg` | Computers used compared with the user's average |
| 12 | `new_vs_own_avg` | New computers compared with the user's average |

Features 5–12 compare the day with **the same user's earlier active days**. The `dev_` features are calculated as follows:

```text
z   = (today - previous mean) / (previous standard deviation + 1)
dev = sign(z) × log(1 + |z|)
```

Adding 1 avoids division by zero and reduces extreme values for users with very steady behaviour. The log also limits extreme values while keeping the direction of the change. If there is no history, `z` is replaced by today's value.

Features 11–12 are calculated as `today / (previous mean + 1)`. If there is no history, today's value is used as the mean. Days with no activity are not included in any user's history.

**Example:** a user normally uses 3 computers with a standard deviation of 1, then uses 13. Here, `z = (13 - 3) / (1 + 1) = 5` and `dev = log(6) ≈ 1.79`. For `computers_vs_own_avg`, the value is `13 / (3 + 1) = 3.25`.

Several features describe related parts of the same behaviour. They should not be treated as independent pieces of evidence.

### 7.5 Model versions and settings

| Version | Features | Main idea |
|---|---:|---|
| **v1 global** | 11 | Uses the log of access counts, plus the two comparisons with the user's average |
| **v2 personal** | 11 | Replaces the five log access counts with changes from the user's own history |
| **v3 tuned** | 12 | Adds `dev_new_unmanaged` and requires at least two new computers for priority |

All versions use 300 trees, `max_samples=4096`, random seed 0 and scikit-learn's default values for other model settings.

In v3, user-days with **fewer than two new computers** have 10 subtracted from their score, which puts them below all other user-days. This removes alerts with little new access, but also means **v3 is not designed to detect attacks that reach zero or one new computer**.

The "why" text in the alert file lists the three features with the highest percentiles compared with the training data. It helps with review, but does not explain how the Isolation Forest calculated the score.

### 7.6 Test method

Because there are no real labels, **115 simulated lateral-movement attacks** were added to the test period:

| Target accounts | New computers per attack | Attacks |
|---|---|---:|
| Ordinary users | 3, 5, 10 or 20 | 25 of each size (100 total) |
| Routine accounts | 10 | 15 |

- Each attack adds 1–2 logins per computer within one hour. Start times are between hours 9 and 15, on assumed weekdays.
- Target computers have at most 9 users in days 0–17 and were never used by the victim anywhere in the file.
- Each victim is attacked once. Victims in the ordinary group used at most 19 computers that day.

An attack counts as caught if its user-day falls within the alert limit. The measures are defined in the [project overview](PROJECT_OVERVIEW.md#chosen-measures).

### 7.7 Detection results

This table shows the percentage of simulated attacks caught (recall):

| Attack group | Alert limit | v1 | v2 | **v3** |
|---|---:|---:|---:|---:|
| 3 new computers | Top 0.5% | 20% | 28% | **72%** |
| 3 new computers | Top 1% | 68% | 68% | **96%** |
| 5 new computers | Top 0.1% | 0% | 4% | **8%** |
| 5 new computers | Top 0.5% | 100% | 100% | 100% |
| 10 new computers | Top 0.1% | 76% | 76% | **84%** |
| 20 new computers | Top 0.1% | 96% | 96% | **100%** |
| All ordinary users | Top 0.1% | 43% | 44% | **48%** |
| All ordinary users | Top 0.5% | 80% | 82% | **93%** |
| All ordinary users | Top 1% | 92% | 92% | **99%** |
| Routine accounts | Top 0.1% | **67%** | 20% | 27% |
| Routine accounts | Top 0.5% | **100%** | 87% | 87% |
| Routine accounts | Top 1% | **100%** | 87% | 93% |

The overall ROC-AUC is **0.998 for v1, 0.998 for v2 and 0.999 for v3**. These nearly equal values hide clear differences at small alert limits.

The top 0.1%, 0.5% and 1% are about **7, 34 and 67 alerts per day**. The top 0.1% allows about 67 alerts across the test period, but there are 115 attacks. **Even a perfect model could catch only about 58% overall at that limit.**

No version caught any of the 3-computer attacks in the top 0.1%. Each ordinary attack size has only 25 examples, and the routine group has 15. One attack changes these results by 4 and about 7 percentage points, respectively.

![Detection by model at the top 0.5%](../results/anomaly_detection/detection_by_model.png)

### 7.8 Alert quality on the original data

These results use the top 0.1% without simulated attacks. Each version produces 68 alerts.

| Measure | v1 | v2 | **v3** |
|---|---:|---:|---:|
| Different users | 47 | 63 | **66** |
| Alerts from U4075 | 8 | 0 | **0** |
| Most alerts from one user | 8 | 2 | **2** |
| Alerts from users with at least 3 alert days | 16 | 0 | **0** |
| Alerts from routine accounts | 11 | 0 | **0** |
| Alerts with fewer than 2 new computers | 0 | 19 | **0 (required by the v3 rule)** |

These figures describe **how varied and focused the alerts are, not how many are false**. Without labels, a routine-account alert cannot be assumed to be false.

![Users with the most alerts](../results/anomaly_detection/alert_concentration.png)

### 7.9 Why v3 was chosen

v3 was the best fit for the project's goals:

- It caught more simulated attacks on ordinary users at all three alert limits.
- Its gain on 3-computer attacks was large: 72% at the top 0.5%, compared with 20% for v1 and 28% for v2.
- It produced no routine-account alerts in the original data, compared with 11 for v1.

**The trade-off is weaker detection on routine accounts.** At the top 0.5%, v3 caught 87% of those attacks and v1 caught 100%. Privileged accounts can be valuable targets, so they may need a separate detector. Because v3 was compared on the test data, the choice needs to be confirmed on new data.

### 7.10 Findings in the original data

v3 produced 68 alerts for 66 users in days 18–27. The highest-scoring user-days were U1444 (day 24), U8824 (day 25) and U8693 (day 23). U8060 was also flagged on day 22. The full list is in [alerts_top0.1pct.csv](../results/anomaly_detection/alerts_top0.1pct.csv).

When days 7–27 are ranked together, U8060 on day 11 and U5204 on day 15 have the highest scores. **Both days are in the training period**, so these rankings are useful for review but are not independent test results.

## 8. Additional experiments

These experiments were done after v3 and do not replace it. This section uses days **1–28**. Their results come from runs on 24 November 2026. The scripts print their metrics but do not save them, so they are recorded in [run_2026-11-24.md](../results/additional_experiments/run_2026-11-24.md).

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

**This tests prediction, not attack detection.** The model's "surprise" at an unlikely login could be used as an anomaly score, but this has not been tested or added to a detector.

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

In the original data, U4075 takes up 6 of the UEBA model's [20 highest-scoring user-days](../results/additional_experiments/top_alerts_test_week.csv), but has no v3 alerts. The lists use different periods and alert limits, so this is not a controlled comparison. It does suggest that the UEBA model ranks this repeated behaviour highly.

**Do not compare v3's detection scores directly with these UEBA scores.** They use different simulated attacks, victims, features, time periods and numbers of attacks.

## 9. Limitations

### Data

1. **There are no attack labels.** Real-world precision, recall and false-positive rates are unknown.
2. **The data is incomplete.** It has only successful logins, and some Active Directory servers were removed. It also has no source computer or user role.
3. **History is short.** "New" means new in this 28-day file, not necessarily new in real life.
4. **Calendar information is assumed.** This affects features based on clock hours or weekdays.
5. **The analysis covers one network and one 28-day file.** The results may not apply elsewhere.

### Evaluation

6. **The simulated attacks are simplified.** Several features directly measure changes added by the simulations, such as new computers. This can make detection look easier.
7. **The final choices were not tested on untouched data.** v1–v3 were compared on the same test period, and the UEBA model was changed after its test results were seen.
8. **Some test groups are small.** No confidence intervals or repeated runs are reported.
9. **The alert limits use scores from the whole test period.** A live system would need a limit set in advance.
10. **v1–v3 were not compared with simple rules** on their simulated attacks, and no other anomaly detection algorithms were tested.

### v3

11. **`new_foreign` behaves differently in training and testing.** Owners are identified from days 0–17, which include the training period but not the test period. A check of new, non-hub pairs in the original data found:

    | Period | Counted as foreign | No known owner | User is the owner |
    |---|---:|---:|---:|
    | Training, days 7–17 | 74.9% | 0.0% | 25.1% |
    | Testing, days 18–27 | **100.0%** | **31.4%** | 0.0% |

    In the test period, the feature counts **every** new non-hub computer, so it cannot separate the user's own new computer from someone else's. Alert text saying a computer "belongs to someone else" can be wrong. The effect on v3's results has not been measured. Other features that depend on earlier activity may also change over time.
12. **v3 can miss limited new access.** It gives low priority to activity on familiar computers and attacks that reach fewer than two new computers.
13. **Routine accounts are harder to protect with v3.** Comparing them with their own broad access can hide misuse.
14. **The trained v3 model is not saved.** Running `ml_anomaly.py` fits it again.

## 10. How to reproduce the work

### 10.1 Requirements

The recorded environment uses macOS, **Python 3.14.0** and 16 GB of memory. Allow at least 2 GB of disk space for the data files, plus space for Python packages. The sequence model uses the Apple GPU when available and otherwise uses the CPU.

Place `lanl-auth-dataset-1-00.bz2` in `data/raw/`. It can be requested from the [LANL dataset page](https://csr.lanl.gov/data/auth/). Then run these commands **from the project folder**:

```zsh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

[requirements.txt](../requirements.txt) lists the main package versions. `kagglehub` is needed only for the separate Kaggle loader.

### 10.2 Run the project

> **These scripts overwrite existing outputs.** Back up any results you want to keep.

Exploration, investigations and the chosen model:

```zsh
.venv/bin/python src/load_lanl.py
.venv/bin/python src/analyze_lanl.py
.venv/bin/python src/deepdive_users.py U4075 U5204 U4258 U8060
.venv/bin/python src/eda_features.py
.venv/bin/python src/ml_anomaly.py
```

Additional experiments:

```zsh
.venv/bin/python src/preprocess_lanl.py
.venv/bin/python src/train_affinity.py
.venv/bin/python src/train_sequence.py
.venv/bin/python src/train_ueba.py
```

`train_sequence.py` took about 10 minutes in the recorded run. `train_affinity.py` and `train_ueba.py` each took 20 seconds or less. The scripts set random seeds, but results may vary slightly between devices or package versions, especially for the sequence model.

## 11. Files and outputs

| Location | Contents |
|---|---|
| `data/raw/`, `data/interim/`, `data/processed/` | Original `.bz2`, extracted `.txt` and prepared `.parquet` data |
| [src/](../src/) | All scripts. File locations are set in [paths.py](../src/paths.py). |
| [lanl_common.py](../src/lanl_common.py) | Shared data loading and ALS code for the additional experiments |
| [results/exploration/](../results/exploration/) | Analysis report, tables and charts |
| [results/investigations/](../results/investigations/) | Account investigations |
| [results/features/](../results/features/) | Feature report, charts and per-user table |
| [results/anomaly_detection/](../results/anomaly_detection/) | **v1–v3 results, v3 alerts and top users** |
| [results/reports/index.html](../results/reports/index.html) | Full public report with 16 pages and all 14 figures, built by `src/build_report.py`. Some numbers are written by hand in `src/report/content.html`. |
| `models/affinity_als.npz` | ALS model trained on days 1–21 |
| `models/next_computer_gru.pt` | Sequence model weights and basic settings |
| `models/ueba_detector.joblib` | Second UEBA detector and the data it needs for features, except each pair's first-use day |
| [results/additional_experiments/](../results/additional_experiments/) | Recorded results from the additional experiments, and the second UEBA detector's 20 highest-scoring user-days |

The UEBA detector trains its own ALS model on days 1–14 and does not use `affinity_als.npz`. Only load `.joblib` files from trusted sources, because loading one can run code.

The HTML report was expanded and corrected on 29 November 2026. Its captions explain known problems with some saved figures. For how the project developed, see [PROCESS.md](PROCESS.md).

## 12. Recommended next steps

1. **Fix `new_foreign`.** Use only earlier activity to identify owners, and handle computers with no known owner separately. Then retrain v3.
2. **Create a fair final test.** Use separate training, validation and test periods. Choose features and limits on validation data, then test once on untouched data. Other parts of the LANL dataset could provide it, after checking that IDs and times match across files.
3. **Compare all detectors on the same attacks.** Include v1–v3, the second UEBA model, simple rules and at least one other anomaly detection algorithm.
4. **Measure uncertainty.** Repeat the simulations with different random seeds, report confidence intervals, and remove one feature at a time to measure its effect.
5. **Test a separate detector for routine or privileged accounts.**
6. **Test the sequence model's surprise score** as an anomaly signal.
7. **Use a dataset with attack labels and matching logins.** LANL's separate *Comprehensive, Multi-Source Cyber-Security Events* dataset includes red-team events. Its labels should not be applied to this file.
8. **Ask an analyst to review the alerts** and record the results, so precision can be measured.

## 13. References

1. A. D. Kent, "User-Computer Authentication Associations in Time," Los Alamos National Laboratory, 2014. [doi:10.11578/1160076](https://doi.org/10.11578/1160076)
2. A. Hagberg, A. Kent, N. Lemons and J. Neil, "Credential hopping in authentication graphs," *2014 International Conference on Signal-Image Technology Internet-Based Systems (SITIS)*, IEEE Computer Society, November 2014.
3. Los Alamos National Laboratory, [dataset page](https://csr.lanl.gov/data/auth/).
4. F. T. Liu, K. M. Ting and Z.-H. Zhou, "Isolation Forest," *IEEE International Conference on Data Mining (ICDM)*, 2008.
5. Y. Hu, Y. Koren and C. Volinsky, "Collaborative Filtering for Implicit Feedback Datasets," *IEEE International Conference on Data Mining (ICDM)*, 2008.
