# LANL Login Anomaly Detection

This project finds unusual account activity in **67 million login records** from Los Alamos National Laboratory (LANL). It compares users' daily activity with their own history and ranks unusual days for a security analyst to review. The main focus is **lateral movement**, where an attacker uses an account to move between computers.

The chosen model is **v3 tuned**, an Isolation Forest that does not need attack labels.

> **This is a research prototype.** An alert means activity is unusual, not that it is an attack. The data has no attack labels, so the detection results come from **simulated attacks**. Performance on real attacks is unknown.

## Main results

| Measure | v1 | v2 | **v3 (chosen)** |
|---|---:|---:|---:|
| Ordinary-user attacks caught in top 0.5% (about 34 alerts per day) | 80% | 82% | **93%** |
| Routine-account attacks caught in top 0.5% | **100%** | 87% | 87% |
| Routine-account alerts in the original data (68 highest-scoring user-days) | 11 | **0** | **0** |

**Routine accounts** normally use many computers each day. v3 was chosen using the same test period, so its results are likely optimistic. It also has a **known problem with the `new_foreign` feature** and gives low priority to days with fewer than two new computers. See the [full results and limitations](docs/DOCUMENTATION.md#7-chosen-model-v3-tuned-isolation-forest).

The project also includes experiments with recommendations (ALS), next-computer prediction (GRU) and a second UEBA (User and Entity Behaviour Analytics) detector.

## Documentation

**Start with the [full analysis report](https://amr0salah.github.io/lanl-login-anomaly-detection/).** It has 16 pages covering the main findings, with all the saved figures and a menu on the left. To read it offline, download the repo and open `results/reports/index.html` in a browser.

| Document | Contents |
|---|---|
| [Project overview](docs/PROJECT_OVERVIEW.md) | Isolation Forest background, features, chosen measures and main results |
| [Technical documentation](docs/DOCUMENTATION.md) | Data, methods, settings, full results and limitations |
| [Incident triage guide](docs/INCIDENT_TRIAGE.md) | Proposed process for reviewing alerts and using the results to improve the model |
| [Project process](docs/PROCESS.md) | What was tried, what changed and why |
| [Commit rules](CONTRIBUTING.md) | How changes are committed in this project |
| [Data guide](data/README.md) | How to get and prepare the data |
| [Results guide](results/README.md) | What each saved result contains and how it was created |

## Project structure

```text
.
├── README.md
├── CONTRIBUTING.md              Commit rules
├── requirements.txt              Python packages
├── .gitignore
├── .github/workflows/pages.yml  Publishes the report to GitHub Pages
├── data/                         Data files are not included in Git
│   ├── README.md
│   ├── raw/                      Original .bz2 file
│   ├── interim/                  Extracted .txt file
│   └── processed/                Prepared .parquet file
├── docs/
│   ├── PROJECT_OVERVIEW.md
│   ├── DOCUMENTATION.md
│   ├── INCIDENT_TRIAGE.md
│   └── PROCESS.md
├── models/                       Trained models (not included in Git)
├── results/
│   ├── README.md
│   ├── exploration/              Data analysis
│   ├── features/                 Feature analysis
│   ├── investigations/           Reviews of four accounts
│   ├── anomaly_detection/        v1–v3 results and v3 alerts
│   ├── additional_experiments/   ALS, GRU and second UEBA results
│   └── reports/                  Full HTML analysis report (start with index.html)
└── src/
    ├── paths.py                  File and folder locations
    ├── load_lanl.py              Extract and load the data
    ├── read_header.py            Check the data structure
    ├── preprocess_lanl.py        Add time columns and create the .parquet file
    ├── analyze_lanl.py           Explore the data
    ├── eda_features.py           Analyse features
    ├── deepdive_users.py         Investigate accounts
    ├── ml_anomaly.py             Compare v1–v3 and create v3 alerts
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

> **Running these scripts overwrites saved results and models.** Back up anything you want to keep.

**Main analysis and v1–v3 models:**

```zsh
.venv/bin/python src/load_lanl.py
.venv/bin/python src/analyze_lanl.py
.venv/bin/python src/eda_features.py
.venv/bin/python src/deepdive_users.py U4075 U5204 U4258 U8060
.venv/bin/python src/ml_anomaly.py
```

`ml_anomaly.py` saves the v1–v3 report and v3 alerts, but **does not save the trained models**. It trains them again each time it runs.

**Additional experiments** (run `load_lanl.py` first):

```zsh
.venv/bin/python src/preprocess_lanl.py
.venv/bin/python src/train_affinity.py    # creates models/affinity_als.npz
.venv/bin/python src/train_sequence.py    # creates models/next_computer_gru.pt (about 10 minutes)
.venv/bin/python src/train_ueba.py        # creates models/ueba_detector.joblib and the top 20 list
```

**Report** (needs the saved results and the `.parquet` file):

```zsh
.venv/bin/python src/build_report.py
```

This fills in the figures, most tables and some charts. **Numbers written in `src/report/content.html` need to be updated by hand**, including the ALS, GRU and second UEBA performance results.

When changes to `results/` reach `main`, GitHub Actions publishes the saved report. **It does not rebuild the report**, so run `build_report.py` and commit the updated pages first. To check the website files on your computer, run `.venv/bin/python src/build_site.py`. They are saved in `_site/`, which Git ignores.

The ALS, GRU and second UEBA training scripts print their metrics but do not save them. Earlier metrics are in the [recorded results](results/additional_experiments/run_2026-11-24.md). To keep new metrics, save the script output separately.

Only load `.joblib` files from sources you trust, because loading one can run code.

## Data and licence

The data is *User-Computer Authentication Associations in Time* by A. D. Kent, Los Alamos National Laboratory, 2014 ([doi:10.11578/1160076](https://doi.org/10.11578/1160076)). LANL releases it under CC0 1.0. See the [full references](docs/DOCUMENTATION.md#13-references).

**No licence has been chosen for this project's code.** The dataset's licence does not apply to the code.

### Notes on AI usage
Anthropic Claude was used as a coding agent to support in developing this project.