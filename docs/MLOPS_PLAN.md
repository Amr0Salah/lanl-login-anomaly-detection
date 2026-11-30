# MLOps Plan: CI, CE and CT on GitHub

**Approved on 30 November 2026, before any candidate was tested.** This plan covers the rules. The workflows will be built in the phases listed in [section 10](#10-build-steps).

After this plan is merged, any rule change must be added to the [change log](#13-change-log) with its date, reason and whether any results had already been seen.

## 1. Summary

| Part | What it does | How it starts |
|---|---|---|
| **CI: continuous integration** | Tests the code and runs a small training example | **Automatically**, on pull requests and pushes to `main` |
| **CE: continuous evaluation** | Evaluates the current model. **Never changes it.** | **Manually**. CT also uses the same evaluation code. |
| **CT: continuous training** | Trains a new model, compares it with the current one and **replaces it only if it passes the promotion rules** | **Manually** |
| **MLflow** | Records every completed CT and CE run, including rejected models | At the end of each CT or CE run |

**There is no CD.** "Promotion" means replacing the model file in the repo. Nothing is deployed. The existing GitHub Pages workflow only publishes the report and stays separate.

Two terms used in this plan:

- **Champion:** the current model saved in the repo
- **Candidate:** a newly trained model that might replace it

### Main choices

1. **Use v3 for training and promotion.** Report Rule 2 in every evaluation as a simple comparison.
2. **Use `pair_days.parquet` (16 MB), not the full login data.** It has everything v3 and Rule 2 need.
3. **Compare both models on the same days, with the same simulated attacks and the same way of setting alert limits.** Don't compare a new score with an old saved score.
4. **Require a clear improvement**, not just any higher score. Small differences can be random.
5. **Keep the published v3 separate from the new champion**, so the published results don't change.
6. **Use MLflow for history and Git for the current model.** If they disagree, Git is correct.
7. **Start with days 0–69 as a practice setup.** Use later days only after a new test plan is committed.

## 2. What was checked

| Check | Result | What it means |
|---|---|---|
| Data | `pair_days.parquet` is 16 MB and covers days 0–69 | Small enough for GitHub. The raw logins aren't needed. |
| Speed, on a Mac | About 48 s to prepare the data, train ALS and create 10 sets of attacks. v3 took 0.6 s to train and 0.8 s to evaluate. | Should be practical on GitHub, but **hasn't been timed there** |
| Memory, on a Mac | 1.1 GB at its highest | GitHub's standard Linux runner for public repos has 4 CPUs, 16 GB of memory and a 14 GB disk [1] |
| Repeatability | Training v3 again with the same data and settings gave **exactly the same scores** | **Running CT again without a change cannot improve the model** |
| Model size | 15.3 MB now, or **4.8 MB compressed** (`compress=3`) | Well under GitHub's 100 MiB file limit [2]. Each promotion still makes the Git history larger. |
| Routine accounts | Only **12 accounts** can be attacked on days 56–69. If the model goes from missing all attacks on one account to catching them all, the nine-type average rises by 0.93 points. | Check the other eight attack types separately |
| Python | GitHub has Python 3.14.0 for Ubuntu 24.04. It wasn't listed for 26.04. | Use `ubuntu-24.04`, not `ubuntu-latest` |
| GitHub settings | Artifacts are kept for 90 days. Immutable releases are off. | **Keep immutable releases off**, so the MLflow history can be updated |
| Random variation | With five model seeds, v3's validation recall ranged from 61.5% to 62.7% | A 0.1-point gain could be luck. Never choose a seed because it scores higher. |
| MLflow | Version 3.18.0 installs on Python 3.14 with the main packages at this project's versions. Torch wasn't included. | It can be used here. Pin this version. All the pinned packages are also available for Python 3.14 on Linux, but **installing them on GitHub still needs to be tested**. |

The speed and repeatability checks used **validation data only**. The routine-account check only counted accounts and didn't train or score a model. **No candidate was compared using the promotion rules below**, so the rules weren't chosen to favour a particular result. GitHub uses Linux, so **scores must also be compared between macOS and Linux** (phase 2).

## 3. How it fits together

```mermaid
flowchart TD
    CODE["Change code or candidate settings"] --> PR["Pull request"]
    PR --> CI["CI runs automatically"]
    CI -->|"pass, then review and merge"| MAIN["main branch"]

    MAIN --> START["Start CT by hand"]
    DATA(["Versioned data<br/>GitHub Release"]) --> START
    START --> TRAIN["Train the candidate"]
    TRAIN --> CE["Evaluate the champion<br/>and candidate together"]
    CE --> GATE{"Passes every<br/>promotion rule?"}
    GATE -->|Yes| PROMOTE["Commit the new champion<br/>to main"]
    GATE -->|No| KEEP["Keep the current champion"]
    PROMOTE --> LOG["Record the run in MLflow"]
    KEEP --> LOG
    LOG --> STORE(["MLflow history<br/>GitHub Release"])

    MAIN --> CEONLY["Start CE by hand"]
    DATA --> CEONLY
    CEONLY --> REPORT["Evaluate the champion only"]
    REPORT --> LOG
```

### Where everything is stored

| Item | Location | Why |
|---|---|---|
| Code, settings and promotion rules | Git | Changes can be reviewed |
| **Current model** | `models/champion/model.joblib` in Git | Makes the current model easy to find. Earlier versions stay in the Git history. |
| **Model details** | `models/champion/model.json` in Git | Records what was trained, how it performed and its checksum |
| Data | A GitHub Release such as `mlops-data-v1` | Keeps data out of the Git history. Never replace a published data version. |
| MLflow history | A GitHub Release called `mlflow-store` | Not deleted by the artifact time limit |
| Files passed between jobs, and candidates with their results | GitHub Actions artifacts | Temporary. Public repos can keep artifacts for **90 days at most** [3]. |

Each file in a release must be smaller than 2 GiB [4]. **Everything in these public releases can be downloaded by anyone.**

### Planned files

```text
.github/workflows/
├── pages.yml                 Already exists, with no changes planned
├── ci.yml                    Automatic tests
├── ce.yml                    Manual evaluation
└── ct.yml                    Manual training, evaluation and promotion
mlops/
├── config/
│   ├── candidate.json        Candidate settings (changed by pull request)
│   ├── benchmark.json        Days and attack seeds used for comparison
│   └── promotion.json        Promotion rules
├── settings.py               Load and check the settings
├── checks.py                 Check the protected files and champion
├── train.py                  Train and save a candidate
├── evaluate.py               Shared by CE and CT
├── promote.py                Apply the rules and prepare the new champion
├── track.py                  Record results in MLflow
└── view_mlflow.sh            Open the saved MLflow history locally
models/champion/
├── model.joblib
└── model.json
tests/
├── made_up_data.py           Create small made-up data for CI
└── test_mlops_*.py
requirements-mlops.in         Main packages, including MLflow but not torch
requirements-mlops.txt        All packages, with exact versions and checksums
ruff.toml                     Ruff settings
```

The new files are outside `results/`, so **model promotion won't republish the report**.

All workflows must use `ubuntu-24.04` and Python 3.14.0. Don't use `ubuntu-latest`, because it could later move to a version without Python 3.14.0.

`detection_features.py`, `attack_simulation.py`, `evaluate_detectors.py`, `lanl_common.py` and `EVALUATION_PLAN.md` **must not change**, because their checksums protect the final test. New scripts can use their functions. `evaluate_detectors.py` has fixed training days, so the new code needs its own data setup. New features must go in a new file.

## 4. CI: automatic code checks

**File:** `ci.yml`. **Starts:** on pull requests to `main` and pushes to `main`. It can also be started manually.

| Step | Check |
|---|---|
| 1 | Install the pinned packages and run `pip check` |
| 2 | Check the code for common errors with Ruff |
| 3 | Run the 26 existing tests and the new MLOps tests |
| 4 | Check that the frozen files, their saved checksums and the final test results have not changed |
| 5 | Check that the settings files are valid, with no overlapping periods or blocked days |
| 6 | Train, evaluate and make promotion decisions using **small, made-up data** |
| 7 | Check the champion's checksum against `model.json`, without loading the model |

**Safety:** CI only needs read access and no secrets. It must use `pull_request`, not `pull_request_target`, so code from a fork can't run with write access. **CI must never load a model from a pull request**, because loading a `.joblib` file can run code.

CI doesn't download the real data, train the real model or save anything to the repo.

## 5. CE: model evaluation

**File:** `ce.yml`. **Starts:** manually, using **Actions → CE → Run workflow**.

When started on its own, CE:

1. Checks the checksums of the data and champion.
2. Evaluates the champion and Rule 2 on the approved benchmark.
3. Shows the results on the workflow page and records them in MLflow.

**It never trains or replaces v3.** Rule 2 uses ALS scores, so CE may need to train ALS on earlier weeks only.

### Results to report

| Type | Results |
|---|---|
| **Main result** | Average recall across the nine attack types, with a 0.5% alert limit |
| **Detection** | Recall for each attack type, recall at the 0.1% and 1% limits, and ROC-AUC |
| **Alert volume** | Average and highest number of real alerts per day, repeated alerts and alerts from routine accounts |
| **Reliability** | Paired 95% confidence interval for candidate minus champion, plus results from five model seeds |
| **Data changes** | Feature averages and missing values compared with training |
| **Comparison** | Rule 2 on the same days and attacks |

Precision, F1 and real-attack detection rates **can't be reported**, because the data has no attack labels. Every result must say that **the attacks are simulated**. Data changes are only warnings. They don't start CT or prove that performance has dropped.

## 6. CT: training and promotion

**File:** `ct.yml`. **Starts:** manually only.

### When to start it

Run CT after an approved change to the **training data, training period or model settings**. Change settings through a pull request to `candidate.json`, not by typing them into the workflow. Every result can then be matched to the exact settings in Git.

The workflow form only needs:

| Input | Default | Purpose |
|---|---|---|
| `reason` | Required | Explains why you started the run |
| `dry_run` | `false` | If `true`, trains and evaluates the candidate but never replaces the champion. **Still counts as an attempt.** |

Runs on other branches are **always dry runs**. Only `main` can promote a model. Before training, CT checks the data, settings, code, champion, benchmark and promotion rules. **If they all match an earlier completed attempt, it stops and shows "no change".** Changing only the reason doesn't count as a change.

**Promoting a saved candidate:**

- A candidate can be promoted later if it passed **on `main`** but wasn't promoted. This can happen after a dry run, or if `main` changed before promotion. A candidate from another branch can't be promoted.
- CT saves the model, results, run ID, commit and checksums as an artifact for **90 days**. MLflow also records the results, the checksums and a **checksum of the candidate's scores**.
- Before loading the saved model, CT checks that the run, commit and checksums match MLflow. It then **uses the saved result**, so this doesn't count as a new attempt.
- If the artifact has expired, CT rebuilds the model with the same code, data, settings and packages. Its score checksum must be **exactly the same**. If not, promotion stops, and another evaluation counts as a new attempt.
- If the champion, benchmark or promotion rules have changed, the old result can't be used. The models must be compared again, which counts as a new attempt.

### Jobs

| Job | What it does | Access |
|---|---|---|
| **1. Prepare** | Checks the branch, data, settings and MLflow history, and runs the tests | Read only |
| **2. Train** | Trains the candidate with **seed 0** and creates its checksum | Read only |
| **3. Evaluate** | Uses the CE code to compare both models and applies the promotion rules | Read only |
| **4. Promote** | If the candidate passes on `main` and this isn't a dry run, commits `model.joblib` and `model.json` together | `contents: write`, and `actions: read` to get a saved candidate |
| **5. Record** | Saves the result in MLflow, including rejected models and failed runs where possible | `contents: write` |

Job 5 runs even if an earlier job fails. If the runner stops or the history can't be saved, the run might be missing from MLflow. **The workflow must show this as an error**, and the next CT run must wait until the history is fixed.

### Comparison setup for phase 1

These days have already been analysed, so this is **a practice benchmark, not a new independent test**.

| Days | Use |
|---|---|
| 0–6 | Build user history |
| 7–27 | Train the first champion (the current v3) |
| **7–41** | Train the first candidate, using two more weeks of data |
| **42–55** | Set a new 0.5% alert limit for each model using real activity |
| **56–69** | Compare the models using simulated attacks |

- `candidate.json` sets the training period. **In phase 1, it can't go past day 41.** Otherwise, training would overlap with the days used to set limits.
- For the comparison, both models use the **same real days, attacks and limit-setting method**. Their temporary limits come from days 42–55. The report also shows how many alerts the champion's saved limit creates.
- User history and reference data may only use **earlier days**.
- Use 10 new attack seeds: **2000–2009**. They're separate from validation (100–109) and the final test (1000–1019). Don't change them between attempts.
- New attack seeds **don't make the data new**. Days 42–69 can't be used as an independent test again.

### First candidates

These candidates and their order were chosen **before testing any of them on this benchmark**. All three train on days 7–41:

| Order | Candidate | Change |
|---:|---|---|
| 1 | More training data | Uses the current v3 features and settings |
| 2 | Fewer features | Same as 1, but without `dev_new_to_network` |
| 3 | Stricter new-computer rule | Same as 1, but user-days with fewer than **three** new computers get low priority, instead of fewer than two |

Changes 2 and 3 scored higher in earlier checks on days 28–41. Those days are now used for training, so **the earlier scores don't count as new evidence**. Test all three in this order, even if an earlier candidate is promoted. Always compare with the current champion. **Don't combine the changes based on these results.** Each candidate counts towards the attempt limit. Any other candidate must be added through a reviewed pull request before it's tested.

### Promotion rules

A new model must beat the current one. The other rules stop small random gains, or gains that create many more alerts, from counting as an improvement. **A candidate must pass them all:**

| Rule | Limit | Why |
|---|---|---|
| **Average recall is higher** | At least **1 percentage point** | Seed changes alone moved v3's validation recall over a 1.2-point range |
| **The other eight attack types don't get worse overall** | Their average recall, **without routine accounts**, is no lower than the champion's | Stops gains from a few routine accounts from being enough |
| **The gain is clear** | The lower end of the paired 95% interval is **above 0** | Resamples accounts and compares both models on the same attacks |
| **Not too many more alerts** | Average real alerts per day increase by **no more than 10%** | Higher recall isn't useful if it creates too much work |
| **No large drop for one attack type** | No more than **3 points** lower for any type except routine accounts | An average can hide a serious problem |
| **The files are valid** | All checksums, settings, tests and model loading checks pass | Prevents an unusable model from being promoted |

**If a required result is missing or invalid, the champion stays the same.** Equal scores don't count as an improvement.

Routine accounts still count in the nine-type average, but a drop for this type alone is a **warning and doesn't block promotion**. Only 12 can be attacked on days 56–69, so small changes may not mean much. Five-seed results are also a warning. The saved model always uses seed 0, so the luckiest seed can't be chosen. The 1-point rule doesn't rule out luck, so keep it alongside the confidence interval.

Rule 2 doesn't decide whether v3 is promoted. **If Rule 2 scores higher than the candidate, show this clearly.** Otherwise, a better v3 could hide the fact that a simpler method works better.

### Avoid choosing a model by luck

The more candidates you test on the same days, the more likely one is to pass by luck. For each benchmark:

- Give it a fixed ID and count **every comparison that finishes evaluation**, including dry runs. Testing the same candidate again counts as another attempt. Reusing a valid saved result doesn't.
- Show the attempt number with each result.
- Stop after **10 attempts**, unless a new benchmark is approved. This reduces the problem but doesn't remove it, and the 95% interval doesn't correct for repeated attempts.
- Don't change a benchmark or its rules after seeing a result. A new benchmark needs a new ID, and both models must be evaluated on it.
- Never describe the winning score as an unbiased estimate of future performance.

### Replace the model safely

1. **Run only one CT or CE job at a time.** Both workflows use the same `concurrency` group and don't cancel a run in progress. By default, GitHub cancels an older **waiting** run when another one joins the queue [5], so wait for the current run to finish.
2. **Stop if `main` has changed** since the run started. Don't force-push or try to merge automatically. Start a new run. If the candidate, champion, benchmark and rules haven't changed, use the saved result.
3. **Commit the model and its details together**, so they always match. Before committing, load the approved candidate (from this run or a checked saved candidate) and check that its scores match those from evaluation.
4. **Use `github-actions[bot]`**, with no personal email or AI attribution. For example: `results(mlops): promote v3 champion 2`. The bot may appear in GitHub's contributor list.
5. **Don't use Git LFS for now.** If each model is 4.8 MB, 20 promotions would add about 96 MB. Review storage after 10 promotions.

`model.json` records the model version, model checksum, training days, features, settings, alert limit, data checksum, code commit, package versions, benchmark ID, attempt number, results, promotion decision and GitHub run link.

**Alert limits in phase 1:**

- **Champion 1 keeps the published v3 limit**, which comes from days 28–41.
- **Newly promoted models** use their limit from days **42–55**, never from the comparison days (56–69).
- The temporary limit used to compare champion 1 **doesn't replace its saved limit**.

**A push made with GitHub's built-in `GITHUB_TOKEN` doesn't start CI** [6]. CT must therefore run the required checks **before** it promotes a model.

### Go back to an earlier model

Use a pull request to restore **both** files from an earlier champion commit, and explain why in the commit. CI checks them before the merge. Git remains the source of truth, so MLflow must be updated too. A `sync` option in `ce.yml` will update the MLflow `champion` label to match Git, **without training or evaluating anything**.

## 7. MLflow

### What MLflow adds

GitHub shows whether a workflow passed, but it isn't designed for comparing models. MLflow lets you compare settings and results from different runs, including rejected models. **It doesn't replace GitHub or decide which model is promoted.**

MLflow needs somewhere to keep its history, but a standard GitHub runner is removed after each job. **GitHub can't keep an MLflow website running**, and GitHub Pages only hosts static files.

### Options

| Option | Everything on GitHub? | Good points | Problems |
|---|---|---|---|
| **A. SQLite history in a GitHub Release (chosen)** | **Yes** | Free, keeps full history and supports model versions | You download the history to see the MLflow dashboard |
| B. GitHub Actions artifacts only | Yes | Simple | Deleted after 90 days at most |
| C. MLflow database in Git | Yes | Easy to find | Adds another database file to Git each time, and changes can't be merged easily |
| D. Hosted service, such as DagsHub | **No** | Online dashboard that's always available | Needs another account and secret, and sends data outside GitHub |
| E. JSON or CSV files only | Yes | Very simple | Doesn't include MLflow |

### How option A works

1. The record job downloads the latest `mlflow-store-….tar.gz` from the release and checks its checksum.
2. It starts a **temporary MLflow server** that's only available inside the runner (`127.0.0.1`).
3. It records the run and, after a successful promotion, updates the model labels.
4. It stops the server **before** packing the database and files. Copying the database while it's in use could damage it.
5. It uploads the new package and its checksum under a **new name**, downloads them again to check them, and only then deletes older copies. It keeps the latest **10**.

**Only the first setup can create an empty history.** After that, if the history is missing or damaged, CT and CE must stop. Otherwise, they could lose old runs and reset the attempt count. All jobs that update the history must use the shared queue from section 6, because two runs saving at the same time could overwrite each other's changes.

### What was tested

| Test | Result |
|---|---|
| SQLite without a server, moved to another folder | Run history and model label worked, but **links to saved files broke**. This also happened with a relative folder. |
| **Temporary server with `--serve-artifacts`** | After moving the data, it was possible to **open the old file, add another run and update the `champion` label** |
| Size with one small test run | About 23 KB compressed. It will grow with more runs. |

Without a server, MLflow saves full folder paths, such as `/Users/...`. These stop working on another computer **and could reveal a username in a public release**. With the server, it saves `mlflow-artifacts:/` links instead. This was tested using two folders on a Mac, **not on GitHub**.

SQLite is MLflow's default storage. The older `mlruns/` folder storage is in maintenance mode and will be removed later, so this project won't use it [7].

### What to record

| MLflow item | What is recorded |
|---|---|
| **Experiments** | `v3-training` (CT) and `v3-evaluation` (CE) |
| **Settings** | Training days, features, model settings, seed and benchmark ID |
| **Results** | All CE results, the difference from the champion and the attempt number |
| **Tags** | Git commit, GitHub run link and ID, data, model and score checksums, reason, `dry_run`, decision and failed rules |
| **Files** | Small evaluation and model details files in JSON |
| **Model list** | Promoted versions only, with `champion` and `previous` labels. Version 1 is the starting model. |

**The model itself stays in Git, not MLflow.** MLflow only stores its details, commit and checksum. `models:/v3@champion` therefore **won't load the model**; use `models/champion/model.joblib`. MLflow's version numbers may not match the champion versions, so save the champion version as a tag.

CT updates the MLflow label **after** it commits the model to Git. If the MLflow update fails, the new champion stays in Git, but the workflow shows an error. Use `sync` to fix the label before running CT again. Any missing run must also be restored from its saved JSON. **A label update doesn't replace the missing run record.**

### View the history

`view_mlflow.sh` will download the latest package, check it and open MLflow at `http://127.0.0.1:5000`. Each workflow page will also have a short results table, so **you don't need MLflow to see whether a model was promoted**.

### Privacy

- Turn off MLflow's usage tracking in all workflows and scripts with `MLFLOW_DISABLE_TELEMETRY=true` and `DO_NOT_TRACK=true` [8].
- **Never upload MLflow runs from a personal computer.** They can include a username and folder paths.
- Don't put personal information in `reason`, because it will be public.
- Don't record raw rows, real names, case notes, email addresses, passwords or access tokens.

## 8. Data plan

### Phase 1: practise with days 0–69

Publish the existing `pair_days.parquet` as `mlops-data-v1`, with its SHA-256 checksum, source, days and LANL's CC0 licence. **This makes the prepared data public, so it needs final approval just before publishing.** CT and CE download this exact version, check it and stop if it's different.

The release notes should credit LANL, explain how the data was recovered and link to the [dataset](https://doi.org/10.11578/1160076). Case decisions are **not included**. Analysts haven't reviewed any cases, and the case log is from days 42–69, after the training period.

This phase tests the full process. **It can't provide new independent evidence that the model has improved.** It's also fine if the first candidate isn't promoted. Don't loosen the rules to force a promotion.

### Phase 2: add new days over time

Days 70–232 would make a more realistic example because new data could arrive in batches. **Don't extract, analyse or publish them until a new test plan is reviewed and committed.** This is one possible split:

| Days | Possible use |
|---|---|
| 70–195 | Nine batches of 14 days, released one at a time |
| 196–204 | Gap, not used for evaluation |
| **205–232** | Final independent test, run once and **kept out of CT and CE** |

For each new batch, training stops before the **previous** batch. The previous batch sets the limits, and the new batch compares the models. Later, an evaluated batch can be used for training.

For the first new batch, **days 56–69 set the limits, days 70–83 compare the models and training ends by day 55**. Days 42–69 have already been analysed, but days 70–83 would be new until their first use.

Create the split before looking at activity, and **don't publish the final test days early**. This phase needs a new preparation script, because the current one stops at day 69. It also needs checks for new users and computers, because some current ALS settings use fixed array sizes.

## 9. Security and project rules

| Area | Plan |
|---|---|
| **Access** | Workflows are read-only by default. Only the promote and record jobs get `contents: write`. |
| **Actions** | Pin every third-party and GitHub action to a full commit SHA [9] |
| **Inputs** | Treat `reason` as text. Pass it through an environment variable, and never insert it directly into a shell command. |
| **Models** | Load only the champion from `main`, the candidate from the same run, or a saved candidate from `main` that passes the checks in section 6. Check its checksum before loading. A checksum shows that a file hasn't changed, but **doesn't prove it's safe**. |
| **Secrets** | None needed. GitHub's built-in token is enough. |
| **Approval** | Starting CT on `main` allows it to promote a passing model automatically. An approval step can be added later with a GitHub Environment [10]. |
| **Branch protection** | `main` isn't protected today. If you protect it later, the promotion bot may be blocked. Test this first, and don't give the bot more access than it needs. |

These files are updated **before the workflows can run**:

| File | Change |
|---|---|
| `CONTRIBUTING.md` | **Phase 0:** allow only the two champion files. The first champion and any restored version need a reviewed pull request. Passing CT runs can commit a new champion to `main`, and approved CT and CE runs can update the MLflow release. |
| `.gitignore` | **Phase 0:** allow only `models/champion/model.joblib` and `models/champion/model.json` |
| `LICENSE` and README | **Phase 0:** use the MIT License for the code and trained models |
| `INCIDENT_TRIAGE.md` | **Phase 0:** explain that promotion in this mock **doesn't approve a model for real use**. Real use still needs an independent test, shadow mode and human approval. |
| README and documentation | **Later phases:** explain how to run CI, CE and CT, and keep the published v3 separate from the champion |

`score_days.py` and the report will continue to use the published v3. **Its results must not be presented as the new champion's results.**

## 10. Build steps

Use a separate branch for each phase, with small commits. The approval for this build works like this:

- Work branches can be pushed, and pull requests opened, without asking each time.
- **The maintainer reviews each phase before it's merged into `main`.** Merges keep the separate commits.
- **Two steps need approval just before they happen:** publishing the data, and the first run that can replace the champion.
- **The maintainer starts every CE and CT run.**

| Phase | Suggested branch | Work | Finished when |
|---|---|---|---|
| **0. Agree the rules** | `docs/mlops-plan` | Publish the approved plan, update the project rules and add the licence | This phase is reviewed and merged **before any candidate is tested** |
| **1. Build CI** | `feat/mlops-ci` | Pinned packages, made-up data, tests and `ci.yml` | Good changes pass, and broken code or changed frozen files fail |
| **2. Prepare the champion and data** | `feat/mlops-baseline` | Publish the approved data, and save compressed v3 as champion 1 | Its scores match the published v3 on macOS and Linux |
| **3. Build CE** | `feat/mlops-ce` | Evaluation code and `ce.yml`, without MLflow for now | A repeated run gives the same results, and the champion doesn't change |
| **4. Add MLflow** | `feat/mlops-tracking` | Saved history, recovery checks, `sync` and the local viewer | History works on a new runner and can be opened locally |
| **5. Build CT** | `feat/mlops-ct` | Training, promotion rules, safe commits and recovery | All the tests below pass, then one real dry run works |
| **6. Run the full example** | — | Start CT on `main`, then record what happened | The result is recorded, **whether or not the candidate is promoted**. The other listed candidates can then be tested in order. |
| **7. Add new days (optional)** | `feat/mlops-new-days` | New test plan, data batches and final test | The new plan is approved and committed before anyone looks at the days |

**GitHub only shows the manual Run workflow button after the workflow file is on the default branch (`main`)** [11]. CE and CT therefore need to be merged before their first manual GitHub run. At first, CT should **always do a dry run**. Turn on promotion in a separate reviewed change after that run works. In phase 2, use the manual CI option to run the macOS/Linux comparison with trusted files on `main`. Normal pull request checks must still not load models.

### Tests before promotion is turned on

Use **made-up results and temporary test repositories or stores**. These tests must not change the real champion or MLflow history.

- [ ] A candidate that passes every rule replaces both champion files together
- [ ] A worse or equal candidate, or one with an unclear gain, changes nothing
- [ ] A candidate that creates too many alerts or misses many more attacks of one type changes nothing
- [ ] Missing results, invalid numbers, or incorrect checksums stop the run
- [ ] A dry run, another branch or a pull request can't replace the champion
- [ ] A gain only for routine accounts can't cause a promotion if the other eight types get worse overall
- [ ] An unchanged candidate isn't trained or counted again, but a saved candidate that passed on `main` can be promoted using its saved result
- [ ] A saved candidate from another branch, or one with the wrong run, commit or checksum, is rejected before loading
- [ ] If a saved candidate's artifact has expired, promotion needs the rebuilt model to have the same score checksum
- [ ] Champion 1 keeps its published alert limit, and newly promoted models use days 42–55
- [ ] The run stops if `main` has changed
- [ ] The attempt limit works, and missing MLflow history doesn't reset the count
- [ ] Failed uploads don't delete the last good MLflow history
- [ ] If the MLflow update fails after promotion, the error is shown and can be fixed
- [ ] An earlier champion can be restored, and `sync` updates MLflow
- [ ] Days after 69, the published v3, and its results can't be used or changed by mistake

## 11. Limits

- **This is an MLOps example, not a live system.** It doesn't have live data, live monitoring or deployment.
- The promotion score measures performance on **simulated attacks**. A better score may not mean better detection of real attacks.
- Phase 1 reuses days that have already been analysed. **Even a clear gain doesn't count as a new independent test.**
- Manual starts mean CE and CT aren't fully "continuous". The process is automated **after you press Run workflow**.
- Git and the MLflow release can't be updated in one step, so one update could fail. Clear errors, `sync` and saved run files help with recovery.
- GitHub limits and MLflow features can change. Check them again before building each phase.

## 12. Approved decisions

The maintainer approved these decisions on 30 November 2026, **before any candidate was tested**:

| # | Topic | Decision |
|---:|---|---|
| 1 | Model | CT trains **v3**. Rule 2 is included for comparison. |
| 2 | Promotion | At least **1 point** higher, and all the other rules in section 6 must pass |
| 3 | Updating `main` | CT updates `main` automatically **if every rule passes** |
| 4 | Champion model | Public in Git, compressed and without Git LFS |
| 5 | Data | `pair_days.parquet` will be published in a versioned GitHub Release, with credit to LANL, **after final approval** |
| 6 | MLflow history | Saved in a GitHub Release and viewed locally |
| 7 | Attempt limit | **10 completed comparisons** for each benchmark |
| 8 | Days 70–232 | Not used until a new test plan is reviewed and committed |
| 9 | Routine accounts | The average for the other eight attack types **can't go down** |
| 10 | First candidates | The three in section 6, in the order listed |
| 11 | Alert limits | Champion 1 keeps its published limit. Newly promoted models use days 42–55. |
| 12 | Build approvals | Branches and pull requests don't need separate approval. **Merges, publishing data and the first run that can replace the champion do.** |
| 13 | Licence | **MIT** for the code and trained models. LANL's data stays under CC0. |

## 13. Change log

| Date | Change | Reason | Candidate results already seen? |
|---|---|---|---|
| 30 November 2026 | First approved version | — | No |
| 30 November 2026 | CI also protects `frozen_settings.json` and the final test results | Otherwise, one pull request could change a frozen file and its saved checksum together and still pass CI. This does not change the promotion rules. | No |

## Sources

Checked on 30 November 2026, using the linked pages or official search results:

1. GitHub: [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
2. GitHub: [large files](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)
3. GitHub: [how long artifacts and logs are kept](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization). This page is for organisations, but it lists the public repo limit. Check this repo's setting before building.
4. GitHub: [releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
5. GitHub: [workflow concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
6. GitHub: [`GITHUB_TOKEN`](https://docs.github.com/en/actions/concepts/security/github_token). Its exceptions include manual workflow starts.
7. MLflow: [where run history is stored](https://mlflow.org/docs/latest/self-hosting/architecture/backend-store/)
8. MLflow: [usage tracking](https://mlflow.org/docs/latest/community/usage-tracking/)
9. GitHub: [secure use of Actions](https://docs.github.com/en/actions/reference/security/secure-use)
10. GitHub: [environments and required reviewers](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)
11. GitHub: [events that start workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
