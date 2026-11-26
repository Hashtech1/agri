"""Train and evaluate the crop recommendation model (Random Forest).

Usage:
    python scripts/train_crop_model.py            # evaluate only, writes reports/crop_metrics.json
    python scripts/train_crop_model.py --save     # also write models/crop_recommendation_model.pkl and features.pkl
"""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

BASE_DIR = Path(__file__).resolve().parent.parent
FEATURES = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--save", action="store_true", help="overwrite the models used by the app")
args = parser.parse_args()

df = pd.read_csv(BASE_DIR / "dataset" / "Crop_recommendation.csv")
X, y = df[FEATURES], df["label"]
make = lambda: RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)

X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
model = make().fit(X_tr, y_tr)
pred = model.predict(X_te)
cv = cross_val_score(make(), X, y, cv=StratifiedKFold(5, shuffle=True, random_state=42))

metrics = {
    "algorithm": "RandomForestClassifier(n_estimators=100)",
    "rows": int(len(df)), "crops": int(y.nunique()),
    "holdout_accuracy": round(float(accuracy_score(y_te, pred)), 4),
    "holdout_macro_f1": round(float(f1_score(y_te, pred, average="macro")), 4),
    "cv5_accuracy_mean": round(float(cv.mean()), 4), "cv5_accuracy_std": round(float(cv.std()), 4),
    "feature_importance": {f: round(float(v), 4) for f, v in sorted(zip(FEATURES, model.feature_importances_), key=lambda t: -t[1])},
}
(BASE_DIR / "reports").mkdir(exist_ok=True)
(BASE_DIR / "reports" / "crop_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
print(json.dumps(metrics, indent=2))

if args.save:
    final = make().fit(X, y)  # final model uses all data
    joblib.dump(final, BASE_DIR / "models" / "crop_recommendation_model.pkl")
    joblib.dump(FEATURES, BASE_DIR / "models" / "features.pkl")
    print("Saved models/crop_recommendation_model.pkl")
