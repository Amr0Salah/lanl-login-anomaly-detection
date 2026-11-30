"""MLOps code for CI, CE and CT. See docs/MLOPS_PLAN.md."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = str(ROOT / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)
