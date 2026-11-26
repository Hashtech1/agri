"""Build knowledge/crop_requirements.json from the crop dataset.

For every crop it stores the typical range (10th to 90th percentile) of each
soil/climate feature. The recommendation engine uses these ranges to explain
why a crop fits and to suggest fertiliser or soil corrections.

Usage:  python scripts/build_crop_requirements.py
"""
import json
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_PATH = BASE_DIR / "dataset" / "Crop_recommendation.csv"
OUT_PATH = BASE_DIR / "knowledge" / "crop_requirements.json"
FEATURES = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]


def main() -> None:
    df = pd.read_csv(CSV_PATH)
    out = {}
    for crop, grp in df.groupby("label"):
        out[crop] = {
            f: {
                "low": round(float(grp[f].quantile(0.10)), 1),
                "high": round(float(grp[f].quantile(0.90)), 1),
                "mean": round(float(grp[f].mean()), 1),
            }
            for f in FEATURES
        }
    OUT_PATH.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {len(out)} crops to {OUT_PATH}")


if __name__ == "__main__":
    main()
