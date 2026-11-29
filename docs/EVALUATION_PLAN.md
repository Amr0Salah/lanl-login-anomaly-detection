# Evaluation Plan

**Written on 29 November 2026, before analysing any behaviour after day 27.**

This plan sets out how the detectors will be compared, how choices will be made and how the final test will be run. Only the IDs, times, size and file integrity of the later data were checked before this plan was written.

After the plan is committed, any change must be added to the [change log](#9-change-log) with its date, reason and whether any results had already been seen. **The final test will run once.**

Days are numbered from **0** (`time // 86400`).

## 1. Data

Days 0–27 come from LANL's part 00. Later days come from a full download of the same dataset.

**The full download is damaged.** `bzip2` found 2 damaged blocks out of 14,633. Some sections are also missing, because the times jump between undamaged sections. One continuous section covers days 16–232, and each of its blocks passes its built-in error check.

The preparation script uses only this section for days 28–69. It stops unless every login in the overlap with part 00 matches, the times are in order and every day is present.

| Days | Use |
|---|---|
| 0–6 | Build user history |
| 7–27 | Train the models |
| 28–41 | **Validation:** choose features, settings and alert limits |
| 42–69 | **Final test:** run once after all choices are fixed |
| 70–232 | Not used, and kept for future tests |

Days 18–27 were used to choose the original v3. They can be used for training and for explaining changes, but **not as independent test data**.

## 2. Rules to prevent data leakage

1. **Use only earlier days.** Features for a day can use that day's activity and any earlier days. Computer owners, hubs, routine accounts and first-use dates can use **only earlier days**.
2. **Keep simulated attacks separate.** They do not change reference data or the scores of real user-days. Each attack affects only its own user's activity.
3. **Train on days 7–27 only.** The models are not trained again before the final test. User history and reference data are updated each day.
4. **Set alert limits using real activity in the validation period.** Use the same limits in the final test.
5. **Do not use simulated attacks to train the anomaly detectors.** They are used only for validation and testing. No days are removed from training just because they look unusual.

Days 7–27 may contain real attacks, because the data has no attack labels.

## 3. Detectors

| Detector | Description |
|---|---|
| **v1, v2 and v3** | The three Isolation Forests, with the ownership fix |
| **UEBA** | The second detector, with its reference data limited to earlier days |
| **Rule 1** | Number of new computers |
| **Rule 2** | Number of new computers with low affinity |
| **Local Outlier Factor (LOF)** | A different algorithm, using v3's features without its two-computer rule |

- **LOF** uses `novelty=True`, standardised features and at most 20,000 randomly chosen training user-days. The number of neighbours (20, 50 or 100) is chosen on validation data.
- **One-Class SVM is not included** because its usual kernel version becomes slow with this many rows.
- **Equal scores** are separated by a small random amount. For each detector, the same seed is used in every run.

## 4. Choices to make using validation data

### Ownership

A computer's likely owner on a given day is the user with the most logins to it on earlier days. There must also be enough evidence:

- **At least 10 earlier logins** to the computer, across all users
- **More than 50%** of those logins made by that user

If either rule is not met, including when users are tied, the owner is **unknown**. A computer is a **hub** if it had at least 100 users on earlier days. Hubs are not included in the ownership features.

These limits are set before any validation results are seen. They will also be tested with 5 and 20 logins, and with 80% of logins. **Those tests will not change the limits.**

Four options will be compared for each of v1, v2 and v3:

| Option | Ownership features |
|---|---|
| **A: none** | No ownership features |
| **B: foreign** | `new_foreign`: new computers with another likely owner |
| **C: both** | `new_foreign` and `new_unknown_owner` |
| **D: strength** | Total share of earlier logins made by the likely owner, added across new computers with another likely owner |

### Other settings

- **v3's minimum number of new computers:** 0, 1 or 2
- **UEBA and Rule 2's affinity limit:** 0.02, 0.05 or 0.10
- **LOF's number of neighbours:** 20, 50 or 100

All other model settings stay the same as in the original scripts.

## 5. Simulated attacks

Each scenario uses up to **50 attacks for each random seed**. An account is used at most once per scenario and seed. Unless stated otherwise, attacks are on assumed weekdays (`day % 7` is 0–4).

**Ordinary users** are not routine accounts on the attack day, use at most 19 computers that day and have at least 5 earlier active days.

| Scenario | What is added |
|---|---|
| **Burst 3, 5, 10 and 20** | 3, 5, 10 or 20 new computers in one hour, with 1–2 logins each, on an ordinary account. Each size is a separate scenario. |
| **Routine account** | 10 new computers in one hour, with 1–2 logins each, on a routine account. Each seed uses all eligible accounts, up to 50. |
| **Popular computers** | 3 new computers at hours 9–16, with 1–3 logins each, on an ordinary account. More popular computers are more likely to be chosen. |
| **One new computer** | 1 new computer, with 1–2 logins at hours 9–16, on an ordinary account |
| **Slow** | 1 new computer on each of up to 5 active weekdays within 7 days, with 1–2 logins each, on an ordinary account. The account must be active on at least 3 of these days. The attack is caught if any of these days creates an alert. |
| **Familiar computers at night** | 20 logins to up to 3 computers the user has used before, at hours 23 and 0–5. The user must be an ordinary user who makes less than 5% of their earlier logins at these hours. |

For the burst, routine account, one new computer and slow scenarios, targets are computers with 1–9 users on earlier days. For the popular computers scenario, they are chosen from all computers used on earlier days. "New" means that the user has not used the computer on any earlier day **or on the attack day**. The slow scenario also does not reuse a target. Bursts start at a random hour from 9 to 15.

A **routine account** uses a median of at least 20 computers per active day on earlier days, with at least 5 earlier active days.

**These attacks do not represent every real attack, and some match the features closely.** The results measure performance on these simulations, not on real attacks.

| Period | Random seeds |
|---|---|
| Validation | 10 seeds: 100–109 |
| Final test | 20 seeds: 1000–1019 |

The Isolation Forest seed stays at 0, as in the original scripts. A separate test on validation data will use model seeds 0–4.

## 6. Measures

### Main measure

**Average recall at the 0.5% alert limit:** the average percentage of attacks caught in the **nine scenarios**. Each scenario counts equally: four burst scenarios, routine account, popular computers, one new computer, slow and familiar computers at night.

The alert limit is the 99.5th percentile of scores from **real user-days in validation**. A user-day creates an alert if its score is **above** the limit.

### Other measures

- Recall for each scenario at the 0.1%, 0.5% and 1% limits
- ROC-AUC for each scenario, comparing attacked and real user-days. For slow attacks, use the highest score from the attacked days. This can make the slow scenario's ROC-AUC look better than that of a one-day attack.
- Average and highest number of real alerts per day, and the percentage of real user-days that create alerts
- Number of different users, the most alerts from one user, the percentage of alerts from users with at least 3 alert days, and the percentage from routine accounts
- In the final test, recall when the alert limit is set using the **test period's** real activity. This helps show the effect of changes over time and is not used to choose a detector.

Precision, F1 and the false-positive rate for real attacks will not be reported, because the data has no attack labels.

## 7. How choices will be made

1. **Choose the settings for each detector** using the highest average recall at the 0.5% limit on validation data.
2. **If options are within 1 percentage point of the best result**, choose the one with the fewest features. If still tied, choose the one with fewer alerts from users with at least 3 alert days. If still tied, choose the option listed first in section 4.
3. **Choose the main model** by applying rules 1 and 2 to the final versions of v1, v2 and v3. If all the rules tie, choose the lower version number. **v3 does not get an advantage for being the original choice.**
4. **Compare the main model with both rules, UEBA and LOF.** If a simple rule does better overall, clearly report it.
5. **Save all choices and alert limits in a file, then commit it before the final test.** The test must use the saved settings.

## 8. Final test and uncertainty

- Run the final test once on days 42–69, using all seven detectors. **Report every result, including those that are worse.** If a technical error stops the test before any results are shown, fix only the error and record what happened.
- If a problem is found after results are shown, report it. Do not change the choices and run the test on these days again.
- Report **95% confidence intervals** using 2,000 bootstrap samples. Resample **user accounts**, including all their attacks across scenarios and seeds. This takes into account that some users are attacked more than once. Attacks from different accounts may still be related.
- Use the same resampled accounts when comparing detectors. The main comparisons are the chosen main model against each simple rule. Other comparisons are for exploration only.
- If a 95% interval for a difference includes zero, report that **the test did not find a clear difference**. This does not mean the detectors perform the same.
- Routine account results may be uncertain because there are few of these accounts. Report how many different accounts are attacked.
- **After the final test, days 42–69 are no longer independent test data.** A new independent test would need later days, starting from day 70.

Before the final test, use validation data to:

- Remove one feature group at a time and measure the effect
- Test different model seeds, ownership limits and minimum numbers of new computers
- Compare feature values in the training and validation periods

These checks explain the results. **They cannot change the choices made using section 7.**

Two other experiments may be tested on validation data only: a separate detector for routine accounts, and the GRU's surprise score. They will not be included in this final test.

## 9. Change log

| Date | Change | Reason | Results already seen? |
|---|---|---|---|
| 29 November 2026 | First version | — | No behaviour after day 27 had been analysed |
