"""File and folder locations used by all LANL scripts.

Paths start from the project root, so the scripts work from any folder.
"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Data
DATA_DIR = PROJECT_ROOT / "data"
LANL_BZ2 = DATA_DIR / "raw" / "lanl-auth-dataset-1-00.bz2"              # original download
LANL_TXT = DATA_DIR / "interim" / "lanl-auth-dataset-1-00.txt"          # created by load_lanl.py
LANL_PARQUET = DATA_DIR / "processed" / "lanl-auth-dataset-1-00.parquet"  # created by preprocess_lanl.py
LATER_DAYS_DIR = DATA_DIR / "raw" / "later-days"                          # continuous .bz2 section after day 27
EVALUATION_LOGINS = DATA_DIR / "processed" / "evaluation_logins.parquet"  # created by prepare_evaluation_data.py
PAIR_DAYS = DATA_DIR / "processed" / "pair_days.parquet"                  # created by prepare_evaluation_data.py

# Trained models
MODEL_DIR = PROJECT_ROOT / "models"

# Results
RESULTS_DIR = PROJECT_ROOT / "results"
EXPLORATION_DIR = RESULTS_DIR / "exploration"             # analyze_lanl.py
FEATURES_DIR = RESULTS_DIR / "features"                   # eda_features.py
INVESTIGATIONS_DIR = RESULTS_DIR / "investigations"       # deepdive_users.py
ANOMALY_DIR = RESULTS_DIR / "anomaly_detection"           # ml_anomaly.py (v1–v3)
EXPERIMENTS_DIR = RESULTS_DIR / "additional_experiments"  # train_ueba.py
EVALUATION_DIR = RESULTS_DIR / "evaluation"               # evaluate_detectors.py
ALERTS_DIR = RESULTS_DIR / "alerts"                       # score_days.py
REPORTS_DIR = RESULTS_DIR / "reports"                     # build_report.py
