"""Save the results and settings of the additional experiments as JSON."""
import json
import platform
from datetime import date
from importlib.metadata import version

from paths import EXPERIMENTS_DIR

PACKAGES = ("numpy", "pandas", "scipy", "scikit-learn", "torch")


def save_results(name, settings, results):
    """Save results/additional_experiments/<name>.json and return its path."""
    EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
    path = EXPERIMENTS_DIR / f"{name}.json"
    output = {
        "run_date": date.today().isoformat(),
        "days": "numbered from 1 to 28",
        "python": platform.python_version(),
        "packages": {p: version(p) for p in PACKAGES},
        "settings": settings,
        "results": results,
    }
    path.write_text(json.dumps(output, indent=1, default=float) + "\n")
    print(f"Saved {path}")
    return path
