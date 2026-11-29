# Results

These are the project's saved results. **Running a script again usually overwrites the files it creates**, so back up any results you want to keep. Existing evaluation settings, final test results and case logs are not overwritten.

| Folder | Contents | Created by | Day numbers |
|---|---|---|---|
| [exploration/](exploration/) | [Data analysis report](exploration/report.md), tables and charts | `src/analyze_lanl.py` | 0–27 |
| [features/](features/) | [Feature report](features/features_report.md), charts and per-user features | `src/eda_features.py` | 0–27 |
| [investigations/](investigations/) | Reports and charts for U4075, U4258, U5204 and U8060 | `src/deepdive_users.py` | 0–27 |
| [evaluation/](evaluation/) | [Final test](evaluation/final_test.json), [saved settings](evaluation/frozen_settings.json), [validation options](evaluation/validation_options.csv) and extra checks on validation data | `src/evaluate_detectors.py`, `src/evaluate_checks.py`, `src/evaluate_extra_alerts.py` and `src/evaluate_gru.py` | From 0 |
| [alerts/](alerts/) | [Alerts](alerts/alerts.csv), [computers used](alerts/alert_computers.csv) and [open cases](alerts/case_log.csv) for days 42–69 | `src/score_days.py` | From 0 |
| [anomaly_detection/](anomaly_detection/) | [v1–v3 before and after the feature fix](anomaly_detection/ml_report.md), charts, top users and [v3's 68 alerts](anomaly_detection/alerts_top0.1pct.csv). Not an independent test. | `src/ml_anomaly.py` | 0–27 |
| [additional_experiments/](additional_experiments/) | [ALS](additional_experiments/als.json), [GRU](additional_experiments/gru.json) and [UEBA](additional_experiments/ueba.json) results, plus the [earlier recorded results](additional_experiments/run_2026-11-24.md) and second UEBA detector's [top 20 user-days](additional_experiments/top_alerts_test_week.csv) | `src/train_affinity.py`, `src/train_sequence.py` and `src/train_ueba.py`. The earlier results were recorded by hand. | 1–28 |
| [reports/](reports/) | [Full analysis report](reports/index.html) (HTML), with 18 pages and all 14 saved figures | `src/build_report.py`. Some numbers are written by hand in `src/report/content.html`. | From 0, except the additional experiments (1–28) |

Add 1 to a 0–27 day number to get the matching 1–28 day number. The boundaries differ by one second.

**The attack detection scores come from simulated attacks, not real ones.** Read them with the [limitations](../docs/DOCUMENTATION.md#9-limitations). **The final test is the main independent result.** The other detector results come from earlier days or validation data. The figures with known errors have been corrected.
