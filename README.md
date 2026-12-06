# LANL Login Anomaly Detection

This project finds unusual account activity in **67 million login records** from Los Alamos National Laboratory (LANL). It compares users' daily activity with their own history and ranks unusual days for a security analyst to review. The main focus is **lateral movement**, where an attacker uses an account to move between computers.

The main model is **v3**, an Isolation Forest that does not need attack labels. It was compared with six other detectors, including two simple rules, using a plan written before seeing the test results.

> **This is a research prototype.** An alert means activity is unusual, not that it is an attack. The data has no attack labels, so the detection results come from **simulated attacks**. Performance on real attacks is unknown.

## Main results

The final test ran once on **28 days that were not used to train the models or choose their settings**. These results are averages across nine types of simulated attack:

| Detector | Average recall | 95% confidence interval | Real alerts per day |
|---|---:|---:|---:|
| **v3 (main model)** | **62.3%** | 61.8–62.7% | 23.6 |
| **Rule 2:** new computers that do not fit the user's usual pattern | 61.5% | 61.1–61.9% | 20.5 |
| v2 | 59.6% | 59.0–60.2% | 19.9 |
| v1 | 58.7% | 58.2–59.1% | 21.2 |
| UEBA | 54.3% | 53.8–54.8% | 18.9 |
| Rule 1: new computers | 49.1% | 48.7–49.5% | 20.9 |
| LOF (Local Outlier Factor) | 31.7% | 28.8–33.9% | 26.9 |

Each detector uses its fixed 0.5% alert limit from validation data. UEBA stands for User and Entity Behaviour Analytics.

- **v3 is only slightly better than Rule 2** (by 0.3–1.3 percentage points). It also creates more real alerts per day.
- **Quiet attacks are usually missed.** No detector catches more than 14% of slow attacks, attacks using one new computer, or attacks that use familiar computers at night.
- **The `new_foreign` problem is fixed.** Owners and other reference data now use only earlier days.
- **U8060 is the highest priority for review.** It reached many new computers on days 11, 22 and 45. The cause is unknown, and no cases have been reviewed.

See the [full results and limitations](docs/DOCUMENTATION.md#7-main-model-v3). The project also includes experiments with recommendations (ALS) and next-computer prediction (GRU).

## Documentation

**Start with the [full analysis report](https://amr0salah.github.io/lanl-login-anomaly-detection/).** It has 18 pages covering the main findings, with all the saved figures and a menu on the left. To read it offline, download the repo and open `results/reports/index.html` in a browser.

| Document | Contents |
|---|---|
| [Project overview](docs/PROJECT_OVERVIEW.md) | Isolation Forest background, features, chosen measures and main results |
| [Technical documentation](docs/DOCUMENTATION.md) | Data, methods, settings, full results and limitations |
| [Test plan](docs/EVALUATION_PLAN.md) | Rules for choosing settings and running the final test, written in advance |
| [Incident triage guide](docs/INCIDENT_TRIAGE.md) | Proposed process for reviewing alerts and using the results to improve the model |
| [MLOps plan](docs/MLOPS_PLAN.md) | Approved plan and rules for CI, CE, CT and MLflow on GitHub. **CI, the champion and CE have been added so far.** |
| [Project process](docs/PROCESS.md) | What was tried, what changed and why |
| [Commit rules](CONTRIBUTING.md) | How changes are committed in this project |
| [Data guide](data/README.md) | How to get and prepare the data |
| [Results guide](results/README.md) | What each saved result contains and how it was created |

## Project structure

```text
.
├── README.md
├── CONTRIBUTING.md              Commit rules
├── LICENSE                       MIT License for the code and trained models
├── requirements.txt              Python packages
├── requirements-mlops.in         Main packages for CI, CE and CT
├── requirements-mlops.txt        All their packages, with exact versions and checksums
├── ruff.toml                     Settings for finding likely code errors
├── .gitignore
├── .github/workflows/
│   ├── ci.yml                    Tests the code automatically
│   ├── ce.yml                    Evaluates the champion, started by hand
│   └── pages.yml                 Publishes the report to GitHub Pages
├── data/                         Data files are not included in Git
│   ├── README.md
│   ├── raw/                      Original .bz2 file
│   ├── interim/                  Extracted .txt file
│   └── processed/                Prepared .parquet file
├── docs/
│   ├── PROJECT_OVERVIEW.md
│   ├── DOCUMENTATION.md
│   ├── EVALUATION_PLAN.md
│   ├── INCIDENT_TRIAGE.md
│   ├── MLOPS_PLAN.md
│   └── PROCESS.md
├── mlops/
│   ├── config/                   Candidate, benchmark and promotion settings
│   ├── settings.py               Load and check the settings
│   ├── checks.py                 Check the protected files and champion
│   ├── data.py                   Download and check the approved data release
│   ├── champion.py               Create champion 1 and check its scores
│   ├── evaluate.py               Evaluate the champion and Rule 2 (CE, also used by CT)
│   ├── data_release_notes.md     Notes published with the data release
│   └── promote.py                Apply the promotion rules (does not change any files)
├── models/                       Trained models (not included in Git)
│   └── champion/                 The current MLOps model and its details (included in Git)
├── results/
│   ├── README.md
│   ├── exploration/              Data analysis
│   ├── features/                 Feature analysis
│   ├── investigations/           Reviews of four accounts
│   ├── anomaly_detection/        v1–v3 before and after the feature fix
│   ├── evaluation/               Validation, final test and extra checks
│   ├── alerts/                   Alerts, computers used and open cases
│   ├── additional_experiments/   ALS, GRU and second UEBA results
│   └── reports/                  Full HTML analysis report (start with index.html)
├── tests/                        Automated tests
└── src/
    ├── paths.py                  File and folder locations
    ├── load_lanl.py              Extract and load the data
    ├── read_header.py            Check the data structure
    ├── preprocess_lanl.py        Add time columns and create the .parquet file
    ├── analyze_lanl.py           Explore the data
    ├── eda_features.py           Analyse features
    ├── deepdive_users.py         Investigate accounts
    ├── prepare_evaluation_data.py  Prepare and check days 0–69
    ├── detection_features.py     Calculate features using only earlier days
    ├── attack_simulation.py      Simulate attacks
    ├── evaluate_detectors.py     Choose settings and run the final test
    ├── evaluate_checks.py        Run extra checks on validation data
    ├── evaluate_extra_alerts.py  Test alerts for quiet attacks
    ├── evaluate_gru.py           Test the GRU's surprise score
    ├── ml_anomaly.py             Compare v1–v3 before and after the fix
    ├── score_days.py             Save v3 and create alerts and open cases
    ├── triage_log.py             Check decisions and clean training data
    ├── experiment_results.py     Save experiment results
    ├── lanl_common.py            Shared code for the additional experiments
    ├── train_affinity.py         ALS recommendations
    ├── train_sequence.py         GRU next-computer prediction
    ├── train_ueba.py             Second UEBA detector
    ├── build_report.py           Build the HTML report
    ├── build_site.py             Collect the files for the website
    ├── report/                   Report text, layout, styles and menu
    └── import_DB.py              Separate Kaggle dataset (not used by the models)
```

## Setup

The project was developed with **Python 3.14.0** on macOS with 16 GB of memory. Run these commands from the project root:

```zsh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Then follow the [data guide](data/README.md) to download the LANL file and put it in `data/raw/`.

## Run the project

> **Most of these scripts overwrite saved results and models.** Back up anything you want to keep. Existing evaluation settings, final test results and case logs are protected.

**Explore the data:**

```zsh
.venv/bin/python src/load_lanl.py
.venv/bin/python src/analyze_lanl.py
.venv/bin/python src/eda_features.py
.venv/bin/python src/deepdive_users.py U4075 U5204 U4258 U8060
```

**Prepare the evaluation data, run the tests and create alerts.** The [data guide](data/README.md) explains how to get the later days.

```zsh
.venv/bin/python src/prepare_evaluation_data.py
.venv/bin/python -m unittest discover -s tests
.venv/bin/python src/ml_anomaly.py
.venv/bin/python src/score_days.py fit
.venv/bin/python src/score_days.py score --first 42 --last 69
```

**The final test has already been run and should not be repeated as a new test.** See the [technical documentation](docs/DOCUMENTATION.md#10-how-to-reproduce-the-work) for the evaluation commands and how to check the results.

**Additional experiments** (run `load_lanl.py` first):

```zsh
.venv/bin/python src/preprocess_lanl.py
.venv/bin/python src/train_affinity.py
.venv/bin/python src/train_sequence.py    # about 10 minutes
.venv/bin/python src/train_ueba.py
```

These three training scripts save their models, results and settings. Only load `.joblib` files from sources you trust, because loading one can run code.

**Report** (needs the saved results and the `.parquet` file):

```zsh
.venv/bin/python src/build_report.py
```

This fills in the figures, result tables, charts and main numbers. **Other numbers in `src/report/content.html` must be updated by hand.**

When changes to `results/` reach `main`, GitHub Actions publishes the saved report. **It does not rebuild the report**, so run `build_report.py` and commit the updated pages first. To check the website files on your computer, run `.venv/bin/python src/build_site.py`. They are saved in `_site/`, which Git ignores.

The ALS, GRU and second UEBA training scripts print their metrics but do not save them. Earlier metrics are in the [recorded results](results/additional_experiments/run_2026-11-24.md). To keep new metrics, save the script output separately.

Only load `.joblib` files from sources you trust, because loading one can run code.

## Automated checks (CI)

[CI](.github/workflows/ci.yml) runs on pull requests to `main` and pushes to `main`. It checks the protected evaluation files, settings and champion, then runs Ruff and all the tests. **The tests use made-up data, and these checks never load a saved model.** They do not test the real model's performance.

Starting CI by hand on `main` (**Actions → CI → Run workflow**) also runs `champion-scores` on Linux. It downloads the approved data, loads the champion and checks that its scores for days 42–69 match the published v3.

To run the same checks on your computer, use a separate environment with Python 3.14:

```zsh
python3.14 -m venv .venv-mlops
.venv-mlops/bin/python -m pip install --require-hashes --only-binary :all: -r requirements-mlops.txt
.venv-mlops/bin/python -m pip check
.venv-mlops/bin/python -m mlops.checks protected
.venv-mlops/bin/ruff check .
.venv-mlops/bin/python -m mlops.checks settings
.venv-mlops/bin/python -m mlops.checks champion
.venv-mlops/bin/python -m unittest discover -s tests
```

To change a package, edit `requirements-mlops.in`. Then use [uv](https://docs.astral.sh/uv/) to rebuild the full list. **Do not edit `requirements-mlops.txt` by hand.**

```zsh
uv pip compile requirements-mlops.in --universal --python-version 3.14 --generate-hashes -o requirements-mlops.txt
```

## Champion evaluation (CE)

[CE](.github/workflows/ce.yml) evaluates the champion and Rule 2 on the approved benchmark. **It never trains or replaces a model.** Start it with **Actions → CE → Run workflow** on `main`, and give a reason. The reason is public, so don't include personal information.

CE uses each model's temporary alert limits from days 42–55, then measures recall on simulated attacks on days 56–69 (seeds 2000–2009). It reports:

- recall for each of the nine attack types, at the 0.1%, 0.5% and 1% limits, and ROC-AUC
- real alerts per day, repeated alerts and alerts from routine accounts, plus the champion's alerts with its saved limit
- a 95% confidence interval that resamples accounts, and whether Rule 2 scored higher
- changes in feature averages and missing values since training (warnings only)

The results are on the run's page and saved as an artifact for 90 days. Each run has a results checksum, so two runs can be compared. **All results use simulated attacks. Days 42–69 were already used for the final test, so this is a practice benchmark, not an independent test.**

## Champion model and data release

`models/champion/` holds the model used by CE and CT. **Champion 1 is the published v3, saved again in a compressed file (4.7 MB instead of 15.3 MB).** The model itself is unchanged: on days 42–69 it gives exactly the same scores and the same 661 alerts. `model.json` records its checksum, settings, alert limit, data version and score checks.

The report and `src/score_days.py` still use the published v3 in `models/v3_detector.joblib`. **A later champion's results must not be presented as the published v3's results.**

CE and CT use `pair_days.parquet` from the `mlops-data-v1` GitHub Release. It has daily login counts for each user and computer on days 0–69. To get it and check it:

```zsh
.venv-mlops/bin/python -m mlops.data download
.venv-mlops/bin/python -m mlops.champion compare
```

`download` never replaces a different local file. The second command loads the champion, so only run it on trusted files from `main`.

## Data and licence

The data is *User-Computer Authentication Associations in Time* by A. D. Kent, Los Alamos National Laboratory, 2014 ([doi:10.11578/1160076](https://doi.org/10.11578/1160076)). LANL releases it under CC0 1.0. See the [full references](docs/DOCUMENTATION.md#13-references).

**This project's code and any trained models it publishes use the [MIT License](LICENSE).** The LANL data stays under CC0 1.0.

### Notes on AI usage
Anthropic Claude was used as a coding agent to support in developing this project.