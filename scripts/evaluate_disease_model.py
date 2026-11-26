"""Evaluate a disease model on the held-out test split and write a report.

Usage:
    python scripts/evaluate_disease_model.py
    python scripts/evaluate_disease_model.py --tag candidate --data dataset/disease_clean/test

Outputs (in reports/):
    disease_metrics.json            accuracy, macro / weighted F1, per-class precision, recall, F1
    disease_classification_report.txt
    disease_confusion_matrix.png
    disease_calibration.json        accuracy by confidence band, used to tune the app thresholds
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from torch.utils.data import DataLoader
from torchvision import datasets, transforms
from torchvision.models import mobilenet_v3_small

BASE_DIR = Path(__file__).resolve().parent.parent

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--tag", default="finetuned", help="model tag to evaluate (default: finetuned, the one the app uses)")
parser.add_argument("--data", default=str(BASE_DIR / "dataset" / "disease_clean" / "test"), help="test folder in ImageFolder layout")
parser.add_argument("--batch-size", type=int, default=32)
args = parser.parse_args()

model_path = BASE_DIR / "models" / f"disease_mobilenetv3_{args.tag}.pth"
classes_path = BASE_DIR / "models" / f"disease_classes_{args.tag}.json"
reports = BASE_DIR / "reports"
reports.mkdir(exist_ok=True)

class_names = json.loads(classes_path.read_text(encoding="utf-8"))
tfm = transforms.Compose([
    transforms.Resize((224, 224)), transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])
dataset = datasets.ImageFolder(args.data, transform=tfm)
if dataset.classes != class_names:
    raise SystemExit(f"Class mismatch.\n  model:   {class_names}\n  dataset: {dataset.classes}")
loader = DataLoader(dataset, batch_size=args.batch_size, shuffle=False)

model = mobilenet_v3_small(weights=None)
model.classifier[3] = nn.Linear(model.classifier[3].in_features, len(class_names))
model.load_state_dict(torch.load(model_path, map_location="cpu", weights_only=True))
model.eval()

y_true, y_pred, y_conf = [], [], []
with torch.no_grad():
    for images, labels in loader:
        probs = torch.softmax(model(images), dim=1)
        conf, pred = probs.max(dim=1)
        y_true += labels.tolist(); y_pred += pred.tolist(); y_conf += conf.tolist()

y_true, y_pred, y_conf = map(np.array, (y_true, y_pred, y_conf))
accuracy = float((y_true == y_pred).mean())
macro_f1 = float(f1_score(y_true, y_pred, average="macro"))
weighted_f1 = float(f1_score(y_true, y_pred, average="weighted"))
report = classification_report(y_true, y_pred, target_names=class_names, output_dict=True, zero_division=0)

# Calibration: how often is the model right at each confidence level?
bands = [(0.0, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]
calibration = []
for lo, hi in bands:
    mask = (y_conf >= lo) & (y_conf < hi)
    calibration.append({
        "confidence_range": f"{lo:.1f}-{min(hi, 1.0):.1f}",
        "images": int(mask.sum()),
        "accuracy": round(float((y_true[mask] == y_pred[mask]).mean()), 4) if mask.any() else None,
    })

(reports / "disease_metrics.json").write_text(json.dumps({
    "model_tag": args.tag, "test_images": int(len(y_true)), "accuracy": round(accuracy, 4),
    "macro_f1": round(macro_f1, 4), "weighted_f1": round(weighted_f1, 4),
    "per_class": {c: {k: round(v, 4) for k, v in report[c].items() if k != "support"} | {"support": int(report[c]["support"])}
                  for c in class_names},
}, indent=2), encoding="utf-8")
(reports / "disease_classification_report.txt").write_text(
    classification_report(y_true, y_pred, target_names=class_names, zero_division=0), encoding="utf-8")
(reports / "disease_calibration.json").write_text(json.dumps(calibration, indent=2), encoding="utf-8")

cm = confusion_matrix(y_true, y_pred)
cm_norm = cm / cm.sum(axis=1, keepdims=True).clip(min=1)
fig, ax = plt.subplots(figsize=(9, 8))
im = ax.imshow(cm_norm, cmap="Greens", vmin=0, vmax=1)
ax.set_xticks(range(len(class_names)), class_names, rotation=45, ha="right")
ax.set_yticks(range(len(class_names)), class_names)
for i in range(len(class_names)):
    for j in range(len(class_names)):
        ax.text(j, i, cm[i, j], ha="center", va="center", color="white" if cm_norm[i, j] > 0.55 else "black", fontsize=8)
ax.set_xlabel("Predicted"); ax.set_ylabel("Actual"); ax.set_title(f"Confusion matrix ({args.tag})")
fig.colorbar(im, label="Share of actual class")
fig.tight_layout(); fig.savefig(reports / "disease_confusion_matrix.png", dpi=160)

print(f"Test images : {len(y_true)}")
print(f"Accuracy    : {accuracy:.3f}")
print(f"Macro F1    : {macro_f1:.3f}")
print(f"Weighted F1 : {weighted_f1:.3f}")
print("Calibration :"); [print("  ", c) for c in calibration]
print(f"Reports written to {reports}")
