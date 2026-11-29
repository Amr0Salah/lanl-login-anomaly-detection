# LANL Login Anomaly Detection: Project Overview

This project uses login records to find unusual account behaviour that an analyst should review. Its main focus is **lateral movement**, where an attacker uses an account to move between computers.

**The main model is v3, an Isolation Forest.** In one final test on 28 days that were not used to train it or choose its settings, v3 caught **62.3%** of simulated attacks on average across nine attack types. A simple rule, Rule 2, caught 61.5% with fewer real alerts. Neither reliably finds quiet attacks. The data has no attack labels, so performance on real attacks is unknown.

For full methods and results, see [DOCUMENTATION.md](DOCUMENTATION.md).

## Data

The exploration uses one part of the Los Alamos National Laboratory (LANL) dataset [*User-Computer Authentication Associations in Time*](https://csr.lanl.gov/data/auth/). Each row is a **successful login** with three fields: `time`, `user` and `computer`.

| Logins | Users | Computers | User-computer pairs | Period |
|---:|---:|---:|---:|---:|
| 67,054,840 | 9,924 | 14,822 | 106,693 | 28 days |

The evaluation adds later days, for a total of **161,171,071 logins over 70 days** (days 0–69). These days come from an undamaged section of a damaged download. All 27,295,559 logins that overlap part 00 match exactly.

Part 00 has no missing values or exact duplicates. User and computer names are anonymised, and the real dates are withheld. The data has no failed logins, source computers or user roles.

## Approach

1. **Explore the data** to understand normal activity.
2. **Investigate four unusual accounts** in detail.
3. **Combine logins into user-days**, where each row describes one user on one active day.
4. **Compare v1–v3** and fix a problem with the `new_foreign` feature.
5. **Write a test plan before analysing later days.** Choose settings for seven detectors using validation data.
6. **Run one final test**, then use the saved v3 model to create alerts for review.
7. **Run extra checks** and explore recommendations and next-computer prediction.

The evaluation uses days 0–6 to build history, 7–27 for training, 28–41 for validation and **42–69 for one final test**. Days 70–232 are kept for future tests.

## Background: Isolation Forest

Isolation Forest is an **unsupervised anomaly detection** algorithm introduced by Liu, Ting and Zhou in 2008. Many methods first model normal data, then look for points that do not fit. Isolation Forest instead measures **how easily each point can be separated from the rest**. It relies on two ideas:

- **Anomalies are few:** they make up a small part of the data.
- **Anomalies are different:** their values stand out from most other points.

Random splits therefore tend to separate anomalies sooner than normal points.

### How it works

1. **Take a random sample** of the training data for each tree.
2. **Choose a feature at random**, then a random split value between its lowest and highest values in that part of the data.
3. **Keep splitting** until points are separated, cannot be split further or reach the tree's depth limit.
4. **Repeat** to build many trees, called a *forest*.
5. **Pass each point through every tree** and find its average **path length**: the number of splits it passes through, plus an adjustment if it ends in a group that was not fully separated.

For example, suppose most users reach 0–2 new computers in a day and one reaches 40. A random split on this feature is likely to fall between 2 and 40, separating that user early. Users with 0–2 are close together, so separating them usually takes more splits.

### How the score is calculated

```text
score(x) = 2 ^ ( -E[h(x)] / c(n) )
```

- `E[h(x)]` is the average path length of point `x` across all trees.
- `n` is the number of rows sampled for each tree.
- `c(n)` is the expected path length for a sample of that size. It puts path lengths on a common scale.

| Average path length | Score | Meaning |
|---|---|---|
| Much shorter than `c(n)` | Closer to 1 | More unusual |
| About the same as `c(n)` | About 0.5 | Not clearly unusual |
| Much longer than `c(n)` | Closer to 0 | More typical |

In this project, `n = 4,096`, so `c(n) ≈ 15.8`. An average path length of 6 gives a score of about **0.77**, while 15.8 gives **0.50**. The score is **not a probability**: 0.77 does not mean a 77% chance of an attack.

scikit-learn's `score_samples` returns the negative of this score, so the project reverses the sign to make **higher scores more unusual**. v3 then subtracts 10 from the score of user-days with fewer than two new computers, so those final scores are negative and do not follow the table above.

### Settings used in v1–v3

| Setting | Value | Purpose |
|---|---|---|
| Trees (`n_estimators`) | 300 | Averaging more trees makes scores more stable |
| Rows sampled per tree (`max_samples`) | 4,096 | Sets how much training data each tree uses |
| Random seed (`random_state`) | 0 | Helps make results repeatable |

Other model settings use scikit-learn's default values. The project **ranks user-days and reviews the highest scores**. It does not use the model's built-in normal/anomaly cutoff.

### Strengths and limitations

| Strengths | Limitations |
|---|---|
| Does not need attack labels | Finds unusual behaviour, not malicious intent |
| Handles large datasets efficiently | Attacks in the training data can be learned as normal |
| Combines several features | Irrelevant or overlapping features can affect the ranking |
| Does not need features on the same scale | Does not know whether high or low values are suspicious |
| Does not assume a particular data distribution | Does not explain its scores by itself, and may miss attacks that look normal |

Isolation Forest suits this project because the data has **no attack labels and tens of thousands of user-days**. The final test also includes Local Outlier Factor (LOF), another anomaly detection algorithm. v3 caught 62.3% of attacks on average and LOF caught 31.7%. This does not show that Isolation Forest is the best choice in every case.

## Generated features

The original data has only **`time`, `user` and `computer`**. A single login such as `1,U1,C1` says little about behaviour, so logins are combined into **one row per user per active day**. The features are then calculated in three steps:

```text
Logins → daily measurements → comparison with the user's own history → 12 model features
```

The day and hour come directly from `time`. User and computer IDs are used to group and match logins, **not as model features**. The real clock time is unknown, so hours are counted from the start of the data.

### Step 1: Measure daily access

These six measurements are used to create model features 5–12 below:

| Measurement | What it counts | Why it may help |
|---|---|---|
| `computers` | Different computers used | Broad access can be a sign of lateral movement |
| `new_computers` | Computers the user had not used on an earlier day (not counted on day 0) | Attackers may reach computers the account does not normally use |
| `new_single_touch` | New computers with only 1–2 logins that day | Brief access to many computers may suggest someone exploring the network |
| `new_foreign` | New non-hub computers with another likely owner | May show access to computers mostly used by someone else |
| `new_to_network` | Computers new to the user that also first appear in the file that day | Helps separate newly seen computers from existing ones |
| `new_unmanaged` | New computers that no routine account had used on an earlier day | May show access outside usual IT activity |

- A **hub** had at least 100 users on earlier days.
- A computer's **likely owner** made more than 50% of its earlier logins. It must have at least 10 earlier logins in total. Otherwise, its owner is unknown. This is an estimate.
- A **routine account** used a median of at least 20 computers per active day, with at least 5 earlier active days. Its IT role is not confirmed.
- **"Unmanaged"** does not show whether IT actually manages the computer.

**User history and reference data use only earlier days.** The old `new_foreign` feature did not. Its fix is explained in the [technical documentation](DOCUMENTATION.md#76-the-new_foreign-fix).

### Step 2: Compare with the user's history

Using 20 computers may be normal for one account but unusual for another. Most access features therefore compare today with **the same user's earlier active days**:

| Feature type | Calculation | What it shows |
|---|---|---|
| **Deviation** (`dev_`) | `z = (today - previous mean) / (previous standard deviation + 1)`<br>`dev = sign(z) × log(1 + abs(z))` | How far today is from normal, allowing for usual variation |
| **Ratio** (`_vs_own_avg`) | `today / (previous mean + 1)` | How today compares with the user's average |

A positive deviation is above the user's average, and a negative one is below it. The log reduces the effect of very large changes. Adding 1 avoids division by zero. If there is no history, `z` is today's value, and the ratio uses today's value as the mean.

**Made-up example:** a user normally uses **3 computers** a day, with a standard deviation of 1. Today, they use **13**:

- `z = (13 - 3) / (1 + 1) = 5`, so `dev_computers = log(1 + 5) ≈ 1.79`
- `computers_vs_own_avg = 13 / (3 + 1) = 3.25`

Both values show a clear increase, but **this alone does not prove an attack**.

### Step 3: Create the 12 features in v3

| # | Feature | Group | What it measures |
|---:|---|---|---|
| 1 | `log_events` | Activity | `log(1 + logins)`, which reduces the effect of very large counts |
| 2 | `hours_active` | Activity | Number of different hours with logins |
| 3 | `night_share` | Activity | Share of logins at hours 23 and 0–5 |
| 4 | `hub_share` | Activity | Share of logins to hubs |
| 5 | `dev_computers` | Deviation | Change in `computers` |
| 6 | `dev_new_computers` | Deviation | Change in `new_computers` |
| 7 | `dev_new_single_touch` | Deviation | Change in `new_single_touch` |
| 8 | `dev_new_foreign` | Deviation | Change in `new_foreign` |
| 9 | `dev_new_to_network` | Deviation | Change in `new_to_network` |
| 10 | `dev_new_unmanaged` | Deviation | Change in `new_unmanaged` |
| 11 | `computers_vs_own_avg` | Ratio | `computers` compared with the user's average |
| 12 | `new_vs_own_avg` | Ratio | `new_computers` compared with the user's average |

**Features should be reviewed together.** Several overlap, so they are not separate pieces of evidence. For example, one new computer can affect features 5–12. In validation, removing the likely-owner feature lowered v3's average recall by 4.8 percentage points. This was the largest drop. v3 also uses the original `new_computers` count for its two-computer rule, but **that count is not one of the 12 features**.

### Features in other parts of the project

**Second UEBA detector (original experiment):** this experiment uses a different set of 12 features.

| Group | Features | What they measure |
|---|---|---|
| Activity | `log_events`, `n_computers` | Number of logins (log scale) and different computers |
| New or rare access | `n_new_computers`, `rare_computers` | Computers new to the user, and computers with 0 or 1 users in days 1–14 |
| Peer patterns | `affinity_min`, `affinity_mean`, `new_low_affinity` | Lowest and average affinity, and new computers with affinity below 0.05. **Affinity** shows how well a computer fits patterns learned from users' logins. |
| Time | `frac_off_hours`, `is_weekend` | Share of logins before 07:00 or from 19:00, and whether it is a weekend. Both use an assumed start date. |
| User's normal | `z_events`, `z_computers`, `z_new` | Changes in `log_events`, `n_computers` and `n_new_computers` from the user's activity on days 8–14 |

This experiment numbers days from 1 to 28, so its day 8 is day 7 elsewhere. The final test uses an updated version. Its user history and reference data use only earlier days, with an affinity limit of 0.10.

**Added time columns:** `timestamp`, `hour` and `day_of_week` are added to each login in the Parquet file used by the additional experiments. They use a made-up start date of 2024-01-01. Only the original second UEBA experiment uses `hour` and `day_of_week` to calculate features. **v3 does not use any of these columns.**

**Exploratory features:** 13 features per user, such as `active_days`, `top_computer_share` and `burstiness`, were used to understand the data. **They are not used to train any model.** They are described in the [feature analysis](../results/features/features_report.md).

## Chosen model

The plan compared three Isolation Forest versions:

| Version | Approach | Validation | Final test |
|---|---|---:|---:|
| v1 | Mainly uses access counts that are not adjusted for each user's history | 58.0% | 58.7% |
| v2 | Mainly compares access with each user's own history | 58.0% | 59.6% |
| **v3** | Builds on v2, adds a feature, and gives low priority to days with fewer than two new computers | **61.7%** | **62.3%** |

These are average recalls across nine attack types, using the 0.5% validation alert limits. The ownership features are different too: v1 and v2 use owner strength, and v3 uses `new_foreign`.

v3 was chosen using rules written before seeing the validation results. **It did not get an advantage for being the original choice.**

## Chosen measures

No single measure shows whether a detector is useful, so the project uses several.

### Detection and alerts

| Measure | What it means | Why it was chosen |
|---|---|---|
| **Average recall at the 0.5% alert limit** (main measure) | Percentage of attacks caught for each of nine types, then averaged. Each detector uses a fixed limit from its highest-scoring 0.5% of real user-days in validation. | It combines different attack types and considers how many alerts analysts can review |
| **Recall by attack type** | Recall for each attack size or scenario, and for ordinary or routine accounts | An overall result can hide weak areas |
| **95% confidence interval** | A range that shows uncertainty, based on resampling accounts with all their attacks | Allows for repeated attacks on the same accounts |
| **Real alerts per day** | Average and highest number of alerts on real data without simulated attacks | Shows the review workload |
| **ROC-AUC** | Chance that a random simulated attack scores above a random unchanged user-day (ties count as half): 0.5 is random and 1 is perfect | Compares rankings across all limits. It can look very high even when small alert limits miss attacks. |
| **Alert variety and focus** | Number of users flagged, repeated alerts, routine-account alerts, and alerts with little new access | Shows whether a few accounts fill the list. This is not a false-positive rate. |
| **Comparison with simple rules and LOF** | Results on the same attacks for Rule 1 (count new computers), Rule 2 (count new low-affinity computers) and LOF | Shows whether the model adds value over other methods |

In the recommendation experiment, ROC-AUC instead compares actual new user-computer pairs with simulated ones.

**Why not accuracy for attack detection?** Attacks are expected to be rare, so a model that flags nothing could still have high accuracy. **Precision, F1 and the false-positive rate** for real attacks need reliable labels, which this data does not have. Precision on simulated attacks would also depend on how many were added.

### Recommendations and next-login prediction

| Measure | What it means | Why it was chosen |
|---|---|---|
| **Recall@10** | For each user, the share of new test-period computers found in the top 10 suggestions, averaged across users | Measures how useful a short list of suggestions is |
| **Top-1 accuracy** | How often the first prediction is correct | Measures exact predictions |
| **Top-10 accuracy** | How often the correct computer is in the top 10 predictions | Several next computers may be reasonable |
| **Perplexity** | How uncertain the model is about the correct next computer (lower is better) | Measures prediction quality beyond the first guess |

## Main results

### Final test

Each detector uses its 0.5% validation alert limit. The results are averaged across nine types of simulated attack on days 42–69:

| Detector | Average recall | 95% confidence interval | Validation | Real alerts per day |
|---|---:|---:|---:|---:|
| **v3 (main model)** | **62.3%** | 61.8–62.7% | 61.7% | 23.6 |
| Rule 2: count new low-affinity computers | 61.5% | 61.1–61.9% | 62.2% | 20.5 |
| v2 | 59.6% | 59.0–60.2% | 58.0% | 19.9 |
| v1 | 58.7% | 58.2–59.1% | 58.0% | 21.2 |
| UEBA | 54.3% | 53.8–54.8% | 55.2% | 18.9 |
| Rule 1: count new computers | 49.1% | 48.7–49.5% | 49.8% | 20.9 |
| LOF | 31.7% | 28.8–33.9% | 30.4% | 26.9 |

- **v3 and Rule 2 are close.** The 95% confidence interval for v3's lead is **0.3–1.3 percentage points**, but v3 creates more real alerts. Rule 2 is also easier to understand.
- **Larger attacks are usually caught.** v3 catches 98% of attacks using three new computers, and nearly all attacks using at least five.
- **Quiet attacks are usually missed.** No detector catches more than 14% of slow attacks, attacks using one new computer, or attacks that use familiar computers at night.

### Effect of the `new_foreign` fix

The fixed feature works in the same way during training and testing. On days 18–27, across five sets of attacks at the 0.5% limit, average recall for ordinary users rises from 82.8% to 88.2% for v1, 81.2% to 88.2% for v2 and **91.4% to 93.6% for v3**. This is not an independent test.

### Account findings

**U8060 is the highest priority for review.** It reached 71 new computers on day 11 and 44 on day 22. In the final test period, v3 flagged it on days 45, 46 and 49. On day 45, **90 of its 103 computers were new to it**. This does not prove an attack. The other three accounts (U5204, U4258 and U4075) could be doing IT work or running scheduled jobs, but this is not confirmed.

The saved v3 model creates **661 alerts from 579 users** on days 42–69. Each alert has an open case, with login times and the computers used. The case log also includes 50 random user-days without alerts. **No cases have been reviewed.**

### Extra checks and additional experiments

| Experiment | Result | What it means |
|---|---|---|
| **Extra alerts for quiet attacks** | In validation, adding a separate forest to v3 raised average recall from 61.7% to 70.0%, but doubled the number of alerts. v3 with a 1% limit caught 67.3%, with about the same number of alerts. | Promising, but needs an independent test |
| **GRU surprise score** | In validation, it caught 16.2% on average (v3: 61.7%, Rule 2: 62.2%). Adding 0.5% extra alerts to v3 raised the average to 68.2%, and doubled the number of alerts. | Useful for slow attacks, but the separate forest does better on average |
| **Separate routine-account detectors** | No detector was clearly better than v3. Only 12 accounts were tested. | There are too few accounts to be sure |
| **Recommendations (ALS)** | Recall@10 was 0.342, compared with 0.269 for popularity | Better recommendations, but mixed results for separating real and simulated access |
| **Next-computer prediction (GRU)** | Top-1 accuracy was 70.8%, compared with 62.8% for the best simple method. Top-10 accuracy was 96.2%, compared with 95.4%. | Better first predictions than simple methods |
| **Second UEBA detector (original test)** | It did not consistently beat simple rules | Use the final test to compare UEBA with other detectors |

ALS (alternating least squares) learns which computers suit each user. The GRU (gated recurrent unit) is a neural network that learns from sequences.

## Limitations

- **All detection scores come from simulated attacks.** Performance on real attacks is unknown.
- **The average depends on the nine chosen attack types.** A different mix could change which detector does best.
- **v3 is only slightly better than Rule 2** and creates more real alerts.
- **v3 has blind spots.** It usually misses slow attacks, attacks using one new computer, and attacks that use familiar computers at night.
- **Only 13 routine accounts were attacked in the final test.** Their roles are not confirmed.
- **Likely owners are estimates.** They are not based on ownership records.
- **Days 42–69 are no longer independent.** Any changes based on their results need a new test on data from day 70 onwards.
- **The data covers one network.** Real dates, weekdays and clock times are unknown.

## Conclusion and next steps

The project has a fixed feature, a fair comparison and one independent test using simulated attacks. v3 is slightly better than a simple rule, but **it is a research prototype, not a proven attack detector**. An alert should start an investigation, not be treated as proof of an attack.

The priorities are to:

1. Ask analysts to review the open cases, starting with U8060.
2. Test with real attack labels and matching login records.
3. Plan a new version that can find quieter attacks, then test it once on data from day 70 onwards.
4. Keep comparing it with Rule 2 on the same attacks.
5. Complete the remaining work before live use.

## Where to find more

- [INCIDENT_TRIAGE.md](INCIDENT_TRIAGE.md): how the model could support incident triage
- [DOCUMENTATION.md](DOCUMENTATION.md): full process, feature definitions, settings and instructions for reproducing the work
- [Test plan](EVALUATION_PLAN.md) and [evaluation results](../results/evaluation/)
- [Alerts and open cases](../results/alerts/) for days 42–69
- [Fix comparison](../results/anomaly_detection/ml_report.md): v1–v3 before and after the `new_foreign` fix
- [Data analysis](../results/exploration/report.md) and [feature analysis](../results/features/features_report.md)

## References

- **Data:** A. D. Kent, "User-Computer Authentication Associations in Time," Los Alamos National Laboratory, 2014. [doi:10.11578/1160076](https://doi.org/10.11578/1160076)
- **Isolation Forest:** F. T. Liu, K. M. Ting and Z.-H. Zhou, "Isolation Forest," *2008 Eighth IEEE International Conference on Data Mining (ICDM)*, pp. 413–422. [doi:10.1109/ICDM.2008.17](https://doi.org/10.1109/ICDM.2008.17)
