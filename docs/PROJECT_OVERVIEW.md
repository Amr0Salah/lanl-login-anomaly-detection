# LANL Login Anomaly Detection: Project Overview

This project uses login records to find unusual account behaviour that an analyst should review. Its main focus is **lateral movement**, where an attacker uses an account to move between computers.

**The chosen model is v3 tuned, an Isolation Forest.** On simulated attacks against ordinary users, it caught **93% in the top 0.5% of user-days** (about 34 alerts per day). The data has no attack labels, so its performance on real attacks is unknown.

For full methods and results, see [DOCUMENTATION.md](DOCUMENTATION.md).

## Data

The project uses one part of the Los Alamos National Laboratory (LANL) dataset [*User-Computer Authentication Associations in Time*](https://csr.lanl.gov/data/auth/). Each row is a **successful login** with three fields: `time`, `user` and `computer`.

| Logins | Users | Computers | User-computer pairs | Period |
|---:|---:|---:|---:|---:|
| 67,054,840 | 9,924 | 14,822 | 106,693 | 28 days |

There are no missing values or exact duplicates. User and computer names are anonymised, and the real dates are withheld. The data has no failed logins, source computers or user roles.

## Approach

1. **Explore the data** to understand normal activity.
2. **Investigate four unusual accounts** in detail.
3. **Combine logins into user-days**, where each row describes one user on one active day.
4. **Compare three Isolation Forest versions** and choose one.
5. **Test the models on simulated attacks** and check which accounts appear in the real alerts.
6. **Explore other methods:** recommendations, next-login prediction and a second UEBA (User and Entity Behaviour Analytics) detector.

The model comparison uses days 0–6 to build history, days 7–17 to fit the models and days 18–27 to test them.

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

Isolation Forest suits this project because the data has **no attack labels and tens of thousands of user-days**. Other anomaly detection algorithms were not tested, so the project does not show that it is the best choice.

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
| `new_foreign` | New non-hub computers linked to another user or with no known owner* | Intended to show access to other users' computers |
| `new_to_network` | Computers new to the user that also first appear in the file that day | Helps separate newly seen computers from existing ones |
| `new_unmanaged` | New computers that no routine account had used on an earlier day | May show access outside usual IT activity |

- A **hub** has at least 100 users in days 0–17.
- A computer's **owner** is estimated as the user with the most logins to it in days 0–17.
- A **routine account** uses a median of at least 20 computers per active day in days 7–17. There are 15. Their IT role is inferred, not confirmed.
- **"Unmanaged"** does not show whether IT actually manages the computer.

\* `new_foreign` has a known problem, described in [Limitations](#limitations).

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

**Features should be reviewed together.** Several overlap, so they are not separate pieces of evidence. For example, one new computer can affect features 5–12. The effect of each feature was not tested separately. v3 also uses the original `new_computers` count for its two-computer rule, but **that count is not one of the 12 features**.

### Features in other parts of the project

**Second UEBA detector:** this experiment uses a different set of 12 features.

| Group | Features | What they measure |
|---|---|---|
| Activity | `log_events`, `n_computers` | Number of logins (log scale) and different computers |
| New or rare access | `n_new_computers`, `rare_computers` | Computers new to the user, and computers with 0 or 1 users in days 1–14 |
| Peer patterns | `affinity_min`, `affinity_mean`, `new_low_affinity` | Lowest and average affinity, and new computers with affinity below 0.05. **Affinity** shows how well a computer fits patterns learned from users' logins. |
| Time | `frac_off_hours`, `is_weekend` | Share of logins before 07:00 or from 19:00, and whether it is a weekend. Both use an assumed start date. |
| User's normal | `z_events`, `z_computers`, `z_new` | Changes in `log_events`, `n_computers` and `n_new_computers` from the user's activity on days 8–14 |

This experiment numbers days from 1 to 28, so its day 8 is day 7 in the v1–v3 comparison.

**Added time columns:** `timestamp`, `hour` and `day_of_week` are added to each login in the Parquet file used by the additional experiments. They use a made-up start date of 2024-01-01. Only the second UEBA detector uses `hour` and `day_of_week` to calculate features. **v3 does not use any of these columns.**

**Exploratory features:** 13 features per user, such as `active_days`, `top_computer_share` and `burstiness`, were used to understand the data. **They are not used to train any model.** They are described in the [feature analysis](../results/features/features_report.md).

## Chosen model

The project compared three Isolation Forest versions:

| Version | Approach |
|---|---|
| v1 global | Mainly uses access counts that are not adjusted for each user's history |
| v2 personal | Mainly compares access with each user's own history |
| **v3 tuned** | Builds on v2, adds a feature, and gives low priority to days with fewer than two new computers |

v3 was chosen because it caught more simulated attacks on ordinary users and had no routine-account alerts in its top 0.1% of the original data. The trade-off is that v3 caught fewer simulated attacks on these accounts than v1.

## Chosen measures

No single measure shows whether a detector is useful, so the project uses several.

### Detection and alerts

| Measure | What it means | Why it was chosen |
|---|---|---|
| **Recall at an alert limit** (main measure) | Percentage of simulated attacks found in the top 0.1%, 0.5% or 1% of user-days | Analysts can review only a limited number of alerts |
| **Recall by attack type** | Recall for each attack size or scenario, and for ordinary or routine accounts | An overall result can hide weak areas |
| **Alerts per day** | Average number of alerts at each limit: about 7, 34 or 67 for v1–v3 | Shows the review workload |
| **ROC-AUC** | Chance that a random simulated attack scores above a random unchanged user-day (ties count as half): 0.5 is random and 1 is perfect | Compares rankings across all limits. It can look very high even when small alert limits miss attacks. |
| **Alert variety and focus** | Number of users flagged, repeated alerts, routine-account alerts, and alerts with little new access | Shows whether a few accounts fill the list. This is not a false-positive rate. |
| **Simple-rule comparison** (second UEBA detector only) | Results from counting new computers, with or without a low-affinity condition | Shows whether the model adds value over a simpler method |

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

### Model comparison

The detection results use 115 simulated attacks. The last row uses the original data without them.

| Measure | v1 | v2 | **v3** |
|---|---:|---:|---:|
| Ordinary-user attacks caught in top 0.5% | 80% | 82% | **93%** |
| Ordinary-user attacks caught in top 1% | 92% | 92% | **99%** |
| 3-computer attacks caught in top 0.5% | 20% | 28% | **72%** |
| Routine-account attacks caught in top 0.5% | **100%** | 87% | 87% |
| ROC-AUC | 0.998 | 0.998 | **0.999** |
| Routine-account alerts among the 68 highest-scoring user-days (top 0.1%) | 11 | **0** | **0** |

ROC-AUC is almost the same for all three versions, but **recall at small alert limits shows clear differences**. At the strictest limit, the top 0.1%, v3 caught 48% of ordinary-user attacks and none of the 3-computer attacks. That limit allows about 67 alerts for 115 attacks, so even a perfect model could catch only about 58% of all attacks.

### Account findings

**U8060 is the highest priority for review.** On day 11, it reached 71 new computers in 189 minutes and did not use 70 of them again. It reached another 44 on day 22. The other three accounts (U5204, U4258 and U4075) show patterns that could be IT work or scheduled jobs. The data cannot confirm any of these explanations.

v3 flagged U8060 on day 22, which is in the test period. Its higher-scoring day 11 is in the training period, so that result is not an independent test.

### Additional experiments

| Experiment | Result | Conclusion |
|---|---|---|
| **Recommendation (ALS)** | Recall@10 of 0.342, vs 0.269 for popularity | Better recommendations, but mixed results for separating actual and simulated access |
| **Next login (GRU)** | Top-1 accuracy of 70.8%, vs 62.8% for the best simple method. Top-10: 96.2% vs 95.4%. GRU perplexity: 3.4. | Better first prediction. Not tested for attack detection. |
| **Second UEBA detector** | Caught 97.7% of lateral-movement attacks and 21.0% of stealthy takeovers in the top 1% | Did not consistently beat simple rules, whose best results were 100% and 23.0% |

ALS (alternating least squares) learns which computers suit each user. The GRU (gated recurrent unit) is a neural network that learns from sequences. **The second UEBA scores cannot be compared directly with v3**, because the tests use different attacks and time periods.

## Limitations

- **The detection scores come from simulated attacks.** The results do not show how well the models detect real attacks.
- **The results are likely optimistic.** v3 was chosen using the test period, and the second UEBA detector was changed after its test results were seen. Neither final version has been tested on untouched data.
- **One v3 feature needs fixing.** In the test period, `new_foreign` counts every new non-hub computer as belonging to someone else, even when its owner is unknown. The effect on v3's results has not been measured.
- **v3 has blind spots.** It gives low priority to attacks that reach fewer than two new computers, and is weaker than v1 on routine accounts.
- **v1–v3 were not compared with simple rules.**
- **Clock times and weekdays are assumed**, because the real dates are withheld.

## Conclusion and next steps

The project produced a working way to rank unusual user-days, and v3 best fits its goals among v1–v3. **It is a research prototype, not a proven attack detector.** An alert should start an investigation, not be treated as proof of an attack.

The priorities are to:

1. Fix `new_foreign` and retrain v3.
2. Choose settings on separate validation data, then test once on untouched data.
3. Compare every detector and simple rule on the same attacks.
4. Test on data with real attack labels and matching logins.
5. Improve detection for routine and privileged accounts.

## Where to find more

- [INCIDENT_TRIAGE.md](INCIDENT_TRIAGE.md): how the model could support incident triage
- [DOCUMENTATION.md](DOCUMENTATION.md): full process, feature definitions, settings and instructions for reproducing the work
- [Model report](../results/anomaly_detection/ml_report.md): detailed v1–v3 results
- [v3 alerts](../results/anomaly_detection/alerts_top0.1pct.csv): all 68 user-days flagged in the top 0.1%
- [Data analysis](../results/exploration/report.md) and [feature analysis](../results/features/features_report.md)

## References

- **Data:** A. D. Kent, "User-Computer Authentication Associations in Time," Los Alamos National Laboratory, 2014. [doi:10.11578/1160076](https://doi.org/10.11578/1160076)
- **Isolation Forest:** F. T. Liu, K. M. Ting and Z.-H. Zhou, "Isolation Forest," *IEEE International Conference on Data Mining (ICDM)*, 2008.
