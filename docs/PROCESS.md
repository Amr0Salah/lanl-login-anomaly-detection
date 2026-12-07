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

## 2. Exploring the data and investigating accounts

**19–21 November 2026**

**Goal:** understand normal activity and find accounts to review.

This section is based on the saved scripts, results and file dates. **There is no record of every decision or earlier version.**

**What was done**

1. `analyze_lanl.py` explored activity by time, user, computer and user-computer pair. It also ran first checks for unusual activity.
2. `deepdive_users.py` created detailed reports for U4075, U4258, U5204 and U8060. All four are among the five accounts that used the most computers. U12 is also in the top five, but has no saved report. There is no record of why.
3. `eda_features.py` studied the original columns and created 13 features for each user. These features were used for exploration, **not to train v1–v3**.

**What was learned**

- **New access is common.** After the first week, a median of about 2,150 new user-computer pairs appear each day. New access alone is not enough to identify an attack.
- **Broad access can be routine.** U4075 used 626 computers, and 93.8% of its logins were at hour 15. This could be a scheduled job, but that is not confirmed.
- **U8060 is the highest priority for review.** It reached 71 new computers on day 11 and 44 on day 22. The data does not show why.

These findings fit the later models' comparison of users with their own history. They also fit the use of days 0–6 to build that history before training.

**Problems found later**

A review on 29 November found the following problems. **The saved figures have not been changed.** The public report explains them.

- The line marking the end of days 0–6 is one day late in the U8060 and U4258 charts. Days with no activity are missing from those charts.
- The new-pairs chart in `f4_pairs.png` leaves out day 27.
- The last bar in the logins-per-second chart in `f1_time.png` combines two values.
- Some results count the final second as a separate "day 28".

## 3. Comparing v1, v2 and v3

**21 November 2026**

**Goal:** rank unusual user-days for review without using attack labels.

This section is based on the saved script and results. They compare the three versions, but **there is no record of every test or change made during development**.

**How the versions changed**

| Version | What changed | Result at the top 0.1% on the original data |
|---|---|---|
| **v1 global** | Mainly used access counts that were not adjusted for each user's history | 11 of 68 alerts were from routine accounts, including 8 from U4075 |
| **v2 personal** | Compared access with each user's own history | No routine-account alerts, but 19 alerts had fewer than two new computers |
| **v3 tuned** | Added `dev_new_unmanaged` and put days with fewer than two new computers below all other days | No routine-account alerts. All 68 alerts had at least two new computers, as required by the rule. |

Routine accounts normally use many computers. Their alerts cannot be called false, because the data has no labels.

**How the models were tested**

The data has no attack labels, so 115 simulated lateral-movement attacks were added to days 18–27. All three versions were compared on these days.

**Why v3 was chosen**

At the top 0.5%, v3 caught **93%** of simulated attacks on ordinary users, compared with 80% for v1 and 82% for v2. The trade-off was weaker detection on routine accounts: v2 and v3 caught **87%**, and v1 caught **100%**.

v3 was chosen using the test period, and the simulated attacks add activity that the features measure directly. **Its results are likely optimistic, and performance on real attacks is unknown.**

**Problem found later: `new_foreign`**

While preparing the documentation on 29 November, a possible problem was found in `new_foreign`. A check of new non-hub pairs confirmed that training and testing work differently:

| Period | Counted as foreign | No known owner |
|---|---:|---:|
| Training, days 7–17 | 74.9% | 0.0% |
| Testing, days 18–27 | **100.0%** | **31.4%** |

Computer owners are estimated using days 0–17, which include the training period but not the test period. In the test period, the feature counts every new non-hub computer as foreign, even when its owner is unknown. **This has not been fixed, and its effect on the results has not been measured.** The current results include the problem, and any fix will be a separate change.

## 4. Additional experiments

**24 November 2026. Days are numbered 1–28 in this section.**

**Goal:** test recommendations, next-computer prediction and another way to detect unusual activity.

### 4.1 Adding timestamps

`preprocess_lanl.py` adds `timestamp`, `hour` and `day_of_week`, using a **made-up start date** of 2024-01-01. Activity is usually lower on the assumed weekends, but this does not confirm the real dates. A deprecated pandas name, `dayofweek`, was replaced with `day_of_week`.

A data check found that 17% of week-4 user-computer pairs had not appeared in weeks 1–3. Days 1–21 were used to train the ALS and GRU models, and days 22–28 were used to test them.

### 4.2 Recommendations

ALS learned which computers fit each user's login patterns. Its recall@10 was **0.342**, compared with 0.269 for popularity.

Its results for separating real and simulated access were mixed. Popularity did better on random computers (ROC-AUC 0.798, compared with 0.762 for ALS). ALS did better when the simulated computers were chosen by popularity (0.685, compared with 0.482), but that test put the popularity method at a disadvantage.

### 4.3 Next-computer prediction

Back-to-back logins to the same computer were combined, so the GRU had to predict the next **different** computer. Training and testing took about 10 minutes, longer than expected. The GRU's first prediction was correct **70.8%** of the time, compared with 62.8% for the best simple method. **It has not been tested for attack detection.**

Behavioural cloning in a simulator was not possible because the data only contains login records. Predicting the next computer was used as a limited alternative.

### 4.4 Second UEBA detector

1. **The first run stopped with an error.** A feature was named `z_n_computers` instead of `z_computers`. The name was fixed before any results were produced.
2. **The first results showed a weakness.** The detector caught 91.3% of lateral-movement attacks but only **6.7%** of stealthy takeovers in the top 1%. Its ROC-AUC on stealthy takeovers was also lower than for a rule that counted new computers (0.875 compared with 0.959).
3. **Two features were added:** `new_low_affinity` and `z_new`. The 0.05 affinity limit was chosen after comparing real new access on days 15–21 with similar simulated access. The days used for each user's normal activity also changed from 1–14 to 8–14, to avoid the first days, when almost all access looks new. The comparison was expanded to include a second simple rule and the percentage of attacks each rule caught.
4. **The final version caught 97.7% and 21.0%.** The best simple rules caught **100%** and **23.0%**. The detector **did not consistently beat these rules**.

The changes were made together, so their separate effects are unknown. The final test used the same week and victim user-days as the first test, although the simulated logins were generated again. **The final results are likely optimistic.**

**Correction:** the first summary of these results did not include every rule result. It also said that adding the ALS score caused the improvement, but the first version already used ALS scores. A review on 29 November corrected both problems.

## 5. Documenting the project and planning triage

**29 November 2026**

**Goal:** explain the project clearly, check its claims and plan how alerts could be reviewed.

**What was done**

1. The data, models, features, measures, results and limitations were documented.
2. The dataset description was checked against LANL's website. It confirmed that the records are **successful logins** and that some Active Directory servers were removed. It says each data file covers 30 days, but the timestamps in this file cover 28.
3. v3 was documented as the main model because `ml_anomaly.py` marks it as the chosen version. The second UEBA detector was documented separately, because the two detectors use different tests and their detection scores cannot be compared directly.
4. Claims in the earlier HTML report were checked against the data. Unsupported or incorrect claims were corrected. For example, the data does not show that C137 was the source of U8060's logins or that no IT account managed the computers it reached.

**How the triage plan developed**

The Isolation Forest could learn attacks in its training data as normal. One idea was to remove unusual activity before training. However, **unusual activity is not always malicious**, and using the model's own scores as labels would be circular.

This led to a proposed process in which **the model creates alerts and analysts investigate them**. Analysts mark each alert as **Malicious**, **Harmless** or **Unclear**. Escalation is recorded separately. Confirmed malicious activity would be removed from the training data, user history and reference data. Missed attacks could still remain, so a random sample without alerts should also be reviewed.

**This process has not been implemented.** See the [incident triage guide](INCIDENT_TRIAGE.md).

## 6. Organising the project and building the report

**29 November 2026**

**Goal:** make the project easier to understand, rerun and share.

### 6.1 Project folders

Most project files were in the main folder, and some scripts needed to be run from there. Files were moved into `data`, `docs`, `models`, `results` and `src`. The scripts that use the LANL data now get their file locations from `src/paths.py`. **Model calculations were not changed.**

Nine scripts were run in a temporary copy. The tables, charts and reports they created, including the prepared data file, matched the saved files exactly. The ALS and UEBA metrics also matched the recorded results.

**Not fully tested:** only the syntax of `train_sequence.py` was checked. The `.bz2` extraction and Kaggle loader were not run, and the packages were not installed in a new environment.

### 6.2 Public report

| Problem | What changed |
|---|---|
| The earlier report did not include any of the 14 saved figures. | All 14 were added, with captions and descriptions for screen readers. |
| Some saved figures have known problems. | The report explains them. **The figures themselves have not been fixed.** |
| Some computer-group login totals looked exact but came from rounded values. | They were replaced with exact totals. |
| The first interactive chart colours failed an accessibility check. | New colours passed the colour-blindness check in light and dark mode. Values and tables were kept because two light-mode colours have low contrast. |
| The longer single-page report was hard to navigate. | It was split into **16 pages**. The left menu stays visible, and the current heading is highlighted during scrolling. On phones, the menu opens with a **Contents** button. |
| Keeping 16 separate pages consistent by hand could cause mistakes. | `build_report.py` creates them from shared files. It stops if a required result is missing or a link between sections is invalid. |

A comparison with the single-page report found that its numbers, table rows, list items and figures were all kept. The menu was tested in Chrome on all 16 pages. Its links worked, but **All v3 alerts** may not be highlighted during scrolling because it is close to the end of its page. The report has not been tested on GitHub Pages.

Some numbers in the report still need to be **updated by hand**, including those in the text and the ALS, GRU and second UEBA performance results.

### 6.3 Git history

Git tracking was planned after this work was finished. The history uses **small commits with the final files**, and keeps code and saved results separate. This document is added in stages to explain how the work developed.

Earlier versions were not recreated because the full set was not available. Some earlier report versions also contained claims that were later corrected. Commits are not backdated.

## 7. Publishing the report

**29 November 2026**

**Goal:** make the report available as a website without putting the whole project on the site.

**What was done**

- **Publishing from the repo's main folder was considered.** It is simpler, but could also put unrelated project files on the site. GitHub Actions was used instead, so the files can be selected.
- `build_site.py` collects the report pages and the files they link to. It stops if a file is missing, is outside `results/` or is a type that should not be published. It also adds a home page that opens the report.
- The site has **40 files**: the home page, the 18 report files, and the 21 figures and CSV files that the report uses.
- Relevant pull requests check that the site can be built, but **do not publish it**. The site is published only from `main`.

**Limits**

- GitHub does not have the data needed to run `build_report.py`, so it publishes the saved report pages. After results change, the report must be rebuilt and committed before it is published.
- The site was tested on a local web server, using the same folder path as on GitHub Pages. When this section was written, **the live site had not been published or tested**.

## 8. Live report and test plan

**29 November 2026**

**Goal:** publish the report, then prepare a fair test.

1. The report was published at <https://amr0salah.github.io/lanl-login-anomaly-detection/>. All 16 pages, 14 figures and 104 links worked in Chrome on desktop and mobile. Eight files that should not be on the site returned "not found".
2. Days 18–27 had been used to choose the original v3, so **new data was needed for an independent test**. A full LANL download was available, but `bzip2` found it was damaged.
3. The download was split into blocks. Two of 14,633 were damaged, and some sections were missing. One continuous, undamaged section covered days 16–232. All **27,295,559 logins that overlap part 00 matched exactly**.
4. Before the plan was written, only the later data's IDs, times, size and file integrity were checked. [EVALUATION_PLAN.md](EVALUATION_PLAN.md) was committed **before preparing days 28–69 and analysing any behaviour after day 27**. Days 70–232 were kept for future tests.

## 9. Fixing `new_foreign` and running the final test

**29 November 2026**

**Goal:** fix the feature, choose settings fairly and run one independent test.

**The fix**

- Owners, hubs, routine accounts and first-use dates now use **only earlier days**. Unknown owners are kept separate. Automated tests check these rules.
- On days 7–17 and 18–27, 43.0% and 42.6% of new non-hub pairs had another likely owner. The old values were 74.9% and 100.0%.
- If a computer is new to a user, that user cannot already be its owner. The plan therefore compared four ownership options, including one without ownership features. For v3, `new_foreign` was chosen. The best owner strength option scored slightly higher but was within the 1-point margin, and the tie-breakers were also equal. The plan chose the option listed first.

**The old and fixed methods were compared on the same attacks**

- **The first comparison was not valid.** It matched only 25 of 54 saved recall results, and only 17 of 115 chosen user-days. Its results were not used.
- **Cause:** the original script sorted IDs like text (U1, U10, U100), but the new version sorted them by number. The same random seed therefore chose different attacks.
- **After correcting the order,** all 115 attacks and 1,100 rows of simulated logins matched. The old alert table also matched, as did 52 of the 54 recall results. The other two differ by one attack.
- **Result:** the fix helped v1 and v2 more than v3, so v3's lead became smaller. One of v3's 68 alerts was now from a routine account. The earlier claim that v3 had none was corrected.

**The final test**

- The comparison code was checked on days 18–27, which had already been used. Attacks that added no logins did not change the features of any of the 199 user-days checked.
- Seven detectors were compared using validation days 28–41. The settings were committed before the final test.
- Extra checks showed that some changes might improve v3, such as requiring three new computers. **The settings were not changed after seeing these results.**
- The test ran **once** on days 42–69. v3 caught 62.3% of attacks on average, and Rule 2 caught 61.5%. The 95% confidence interval for v3's lead was 0.3–1.3 points, but v3 created more real alerts. No detector caught more than 14% of any of the three quiet attack types.

## 10. Correcting results and checking that they can be reproduced

**29 November 2026**

**Goal:** correct earlier results and check that they can be reproduced.

- **The known chart errors from section 2 were fixed.** The extra "day 28" was also removed, so active days no longer go above 28. One of the first checks then found a third unusual increase: U12 on day 1. The median number of new pairs per day changed from 2,149 to 2,144.
- **Claims that the data could not support were removed.** These included account and computer types, and an example about domain controllers.
- **Results are saved automatically.** The ALS, GRU and UEBA scripts now save their results and settings as JSON.
- **The additional experiments were repeated in a clean environment.** All required packages installed. The archive was extracted, the data was prepared, and all three experiments ran. Their recorded results matched after rounding. The GRU's model weights were different, so its results can be repeated after rounding, but its exact model cannot.
- **Three paper references were checked with Crossref.** One had a shorter title on LANL's website and was corrected.

## 11. Alert review and quiet attacks

**29–30 November 2026**

**Goal:** prepare alerts for review and look for ways to find attacks v3 misses.

- **The saved v3 model creates the same 661 alerts as the final test.** Each alert includes the computers used and their first and last login times. The first attempt stopped before saving alerts because a safety check compared alerts in different orders. It now matches them by case ID.
- **U8060 was flagged again** on days 45, 46 and 49. On day 45, 90 of the 103 computers it used were new to it. The cause is unknown.
- **Review decisions can be used safely.** Malicious decisions need a second reviewer. Confirmed malicious and Unclear activity is left out of cleaned training data. Harmless and Open cases are kept, even if their scores are high. Models trained on cleaned data are saved separately and need a new limit and an independent test. **No cases have been reviewed yet.**
- **A random sample was added.** It has 50 user-days without alerts, to help find missed attacks.
- **Extra alerts for quiet attacks were tested on validation data.** Adding a separate forest raised v3's average recall from 61.7% to 70.0%, but doubled the number of alerts. v3 with a 1% limit caught 67.3%, with about the same number of alerts. This method needs a new independent test.
- **The GRU's surprise score was also tested on validation data.** Alone, it caught 16.2% of attacks on average, despite a ROC-AUC of 0.956. It caught more slow attacks than v3 (34.6% compared with 9.2%). Adding 0.5% extra alerts to v3 raised the average to 68.2%. The separate forest reached 70.0% with the same number of alerts.
- **LANL's labelled attack dataset was not downloaded.** Its download form asks for an email address and how the data will be used. LANL's page does not say whether its IDs match this project's data. Its labels must be used only with its own login records.

## 12. Planning MLOps on GitHub

**30 November 2026**

**Goal:** plan automated tests and manual evaluation and training on GitHub, without deployment. **This phase only added the plan and rules. No workflows were built and no candidates were tested.**

- **v3 only needs `pair_days.parquet` (16 MB)** for training and evaluation. On a Mac, preparing the data, ALS and attacks took about 48 seconds. Training and evaluating v3 took less than two seconds in total. This has not been timed on GitHub.
- **Training v3 again without any changes gave exactly the same scores.** Training should therefore run only after an approved change.
- **Small gains can be due to chance.** Across five model seeds, v3's validation recall varied by 1.2 points. A new model must therefore be at least 1 point better and pass the other promotion rules.
- **A few routine accounts could affect the result too much.** Only 12 can be attacked on days 56–69, and one could change the main score by up to 0.93 points. A rule was added so that the average for the other eight attack types cannot fall. This check only counted accounts and did not train or score a model.
- **MLflow's saved file links broke after its data was moved.** They used full folder paths, which could also reveal a username. A temporary MLflow server fixed this in a local test. After the move, an old file could be opened, and a new run could be added. This has not been tested on GitHub.
- **The final review found gaps in the plan.** It now explains how to add the first champion, reuse a saved candidate, rebuild one if its artifact has expired, and count repeated comparisons. GitHub workflows will use Ubuntu 24.04, because Python 3.14.0 was not listed for 26.04.
- **The rules and first three candidates were approved before any candidate was tested.** The comparison will use days 42–69, which were already analysed, so it is **not a new independent test**. Days 70–232 remain unused.
- **The MIT License was chosen** for the code and trained models. LANL's data stays under CC0.

## 13. Building CI

**30 November 2026**

**Goal:** check code changes automatically on GitHub (phase 1 of the MLOps plan). **No candidate was trained or tested on the real data.**

- **The first GitHub run passed in 59 seconds** on Ubuntu 24.04 and Python 3.14.0. All 64 tests passed: the 26 existing tests and 38 new ones. All the locked packages needed on Linux installed, including MLflow. MLflow itself has not been used on GitHub yet.
- **A gap in the file protection was fixed.** The plan compared frozen files with checksums in `frozen_settings.json`. One pull request could have changed both and still passed. The checks now also protect that file and the final test results. The promotion rules did not change.
- **The checks caught all 11 problems added on purpose** in temporary copies on a Mac. These included changed evaluation files, broken code, blocked days, overlapping periods, a promotion rule that was easier to pass, and an incorrect champion checksum. These failures were not repeated on GitHub.
- **The example uses made-up data.** It trains two small models, simulates all nine attack types and makes a promotion decision. Its confidence interval is made up, because phase 3 will add the code that calculates it. The example does not measure the real model's performance.
- **There is no champion yet.** CI allows this until phase 2. It checks the champion's checksum without loading the model.
- **Ruff only looks for likely errors.** It found no serious errors in the existing code. One rule is ignored because it only found five harmless f-strings in older scripts.

## 14. Preparing the champion and data

**6 December 2026**

**Goal:** save the published v3 as champion 1 and prepare the data release for CE and CT (phase 2 of the MLOps plan). **No candidate was trained or tested.**

- **Champion 1 is the published v3, saved again with compression.** The file is 4.7 MB instead of 15.3 MB. The model was not retrained. It keeps its published 0.5% alert limit, which was set on days 28–41.
- **On a Mac, the compressed copy gave exactly the same scores as the published v3.** It scored 162,463 user-days on days 42–69, and every score matched. It created the same 661 alerts as `results/alerts/alerts.csv`. `model.json` saves checksums of the scores and alerts, so later runs can be compared without saving every score.
- **Saving the same model twice gave files with different checksums, but identical scores.** The first copy was made before its code was committed, so it was created again. This supports the plan's rule that a rebuilt candidate is checked using a checksum of its scores, not of its file.
- **The Linux comparison runs on GitHub,** after the champion is merged and the data is published. It is a manual CI job on `main`, because pull request checks must never load a model.
- **Different platforms might change the last digits of some scores.** The check therefore also compares scores rounded to 10 decimal places. It passes if every score is identical, or if the rounded scores and every alert match. It says which of the two happened. Any other difference fails.
- **The data release was prepared but not published.** The data has only numbers for users and computers, which LANL had already used in place of names. Publishing it needs approval just before it happens. The download step checks the file size and checksum, and never replaces a different local file.

**Update, later on 6 December 2026:** after approval, `mlops-data-v1` was published, and CI was started by hand on `main` to run the Linux check.

- **A fresh download of the release matched** the approved size and checksum, on a Mac and on GitHub.
- **The Linux check passed, but not every score was identical.** On Ubuntu 24.04 (x86_64), the champion scored the same 162,463 user-days. Scores matched to 10 decimal places, and all 661 alerts matched `results/alerts/alerts.csv`. Some scores differed only in their last digits from those on the Mac (arm64). **It passed because of the rounded comparison**, which was added before this run for this reason.
- **Exact score checksums should only be compared between runs on the same platform.** CT trains and scores on GitHub's Linux runner, so the plan's rule for a rebuilt candidate can still require an exact match there. Scores from a Mac should not be compared with GitHub's using the exact checksum.
- **Phase 2 is finished.** No candidate has been trained or tested.

## 15. Building CE

**6 December 2026**

**Goal:** evaluate the champion on GitHub without changing it (phase 3 of the MLOps plan). **No candidate was trained or tested.**

- **CE needs its own data setup.** The frozen final test code puts attacks across the whole test period and has fixed training days. CE instead sets temporary alert limits on days 42–55, using real activity only, and simulates attacks only on days 56–69. It reuses the frozen feature, attack and measure functions without changing them.
- **CE reports more than the promotion rules need.** It includes the champion's alerts with its saved limit, a paired confidence interval that resamples accounts, whether Rule 2 scored higher, and changes in feature averages since training. Feature changes are only warnings. They are shown when the standardised difference is at least 0.2, a common guide for a small difference. This level is not a promotion rule.
- **Five-seed results are left to CT.** The saved champion always uses seed 0, and CE never trains a model.
- **CE was not run on the real data while it was built.** The maintainer starts every CE run, and a local run on the real data was blocked for this reason. The code was tested on made-up data instead. 89 tests pass.
- **The made-up example now uses the real confidence interval.** On that data the candidate's gain could be zero, so it is not promoted.

**Update, 7 December 2026:** the first two CE runs passed, and the champion did not change. **Their results checksums were different**, so phase 3 was not finished.

- **Only the feature-change warnings differed,** in the last digit of four values. Every recall, alert count, alert limit, ROC-AUC and confidence interval matched. The champion scored 63.9% average recall and Rule 2 scored 62.6%, both with simulated attacks.
- **The likely cause is different GitHub machines.** The runs took 139 and 216 seconds. numpy's sums can add values in a different order on different processors, which can change the last digit. On a Mac, moving the same values in memory did not change numpy's average, so this cause is not confirmed.
- **The averages now use exact sums,** which give the same result in any order. A new test reverses the rows and requires identical results. The old method failed this test on made-up data.
- **The model scores themselves could also differ on other machines.** They matched in both runs, and the Linux check passed at 10 decimal places. CT's rule that a rebuilt candidate must have exactly the same score checksum could fail for this reason. This should be checked when CT is built.
