# Results

These are the project's saved results. **Running a script again overwrites the files it creates**, so back up any results you want to keep.

| Folder | Contents | Created by | Day numbers |
|---|---|---|---|
| [exploration/](exploration/) | [Data analysis report](exploration/report.md), tables and charts | `src/analyze_lanl.py` | 0–27 |
| [features/](features/) | [Feature report](features/features_report.md), charts and per-user features | `src/eda_features.py` | 0–27 |
| [investigations/](investigations/) | Reports and charts for U4075, U4258, U5204 and U8060 | `src/deepdive_users.py` | 0–27 |
| [anomaly_detection/](anomaly_detection/) | [v1–v3 report](anomaly_detection/ml_report.md), charts, top users and [v3's 68 alerts](anomaly_detection/alerts_top0.1pct.csv) | `src/ml_anomaly.py` | 0–27 |
| [additional_experiments/](additional_experiments/) | [Recorded model results](additional_experiments/run_2026-11-24.md) and the second UEBA detector's [top 20 user-days](additional_experiments/top_alerts_test_week.csv) | Results recorded by hand. The top 20 list is created by `src/train_ueba.py`. | 1–28 |
| [reports/](reports/) | [Full analysis report](reports/index.html) (HTML), with 16 pages and all 14 saved figures | `src/build_report.py`. Some numbers are written by hand in `src/report/content.html`. | 0–27, except the additional experiments (1–28) |

Add 1 to a 0–27 day number to get the matching 1–28 day number. The boundaries differ by one second.

**The attack detection scores come from simulated attacks, not real ones.** Read them with the [limitations](../docs/DOCUMENTATION.md#9-limitations). The full report also explains known problems with some of the saved figures.
