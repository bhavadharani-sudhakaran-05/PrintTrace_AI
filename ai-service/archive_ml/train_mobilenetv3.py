"""
PrintTrace AI — MobileNetV3 Transfer Learning Training & Evaluation Pipeline
Six-class textile printing defect classifier:
  cracking, bleeding, fading, pinholes, uneven_coverage, normal

Pre-flight guard:
  Runs dataset validation + exact/near-duplicate detection + batch-aware splitting
  before any training occurs. Aborts cleanly if genuine labelled images are missing.
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import accuracy_score, confusion_matrix
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms

AI_ROOT = Path(__file__).resolve().parent
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from scripts.validate_and_split import VALID_CLASSES, create_leakage_safe_splits, validate_dataset


CLASS_TO_DISPLAY = {
    "cracking": "Cracking",
    "bleeding": "Bleeding",
    "fading": "Fading",
    "pinholes": "Pinholes",
    "uneven_coverage": "Uneven Coverage",
    "normal": "No Defect",
}


def preprocess_fabric_opencv(image_path: str) -> Image.Image:
    """OpenCV preprocessing: BGR->LAB CLAHE illumination normalization -> RGB PIL."""
    bgr = cv2.imread(image_path, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f"Failed to read image via OpenCV: {image_path}")
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_eq = clahe.apply(l_ch)
    merged = cv2.merge((l_eq, a_ch, b_ch))
    rgb = cv2.cvtColor(merged, cv2.COLOR_LAB2RGB)
    return Image.fromarray(rgb)


class ManifestTextileDataset(Dataset):
    def __init__(self, manifest_csv: Path, class_to_idx: Dict[str, int], transform=None):
        self.samples: List[Tuple[str, int]] = []
        self.transform = transform
        with manifest_csv.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                cls = row["defect_class"].strip().lower()
                if cls in class_to_idx:
                    self.samples.append((row["path"], class_to_idx[cls]))

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, index: int):
        img_path, label = self.samples[index]
        img = preprocess_fabric_opencv(img_path)
        if self.transform:
            img = self.transform(img)
        return img, label


def build_mobilenetv3(arch: str = "large", num_classes: int = 6, pretrained: bool = True) -> nn.Module:
    if arch == "small":
        weights = models.MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None
        model = models.mobilenet_v3_small(weights=weights)
    else:
        weights = models.MobileNet_V3_Large_Weights.IMAGENET1K_V1 if pretrained else None
        model = models.mobilenet_v3_large(weights=weights)

    in_features = model.classifier[0].in_features
    hidden_dim = model.classifier[0].out_features
    model.classifier = nn.Sequential(
        nn.Linear(in_features, hidden_dim),
        nn.Hardswish(inplace=True),
        nn.Dropout(p=0.3, inplace=True),
        nn.Linear(hidden_dim, num_classes),
    )
    return model


def compute_classification_metrics(
    y_true: List[int],
    y_pred: List[int],
    class_names: Tuple[str, ...],
) -> Tuple[float, List[List[int]], Dict[str, Any]]:
    labels = list(range(len(class_names)))
    cm_arr = confusion_matrix(y_true, y_pred, labels=labels)
    tp = np.diag(cm_arr).astype(np.float64)
    fp = cm_arr.sum(axis=0).astype(np.float64) - tp
    fn = cm_arr.sum(axis=1).astype(np.float64) - tp
    support = cm_arr.sum(axis=1).astype(int)

    precision = np.divide(tp, tp + fp, out=np.zeros_like(tp), where=(tp + fp) > 0)
    recall = np.divide(tp, tp + fn, out=np.zeros_like(tp), where=(tp + fn) > 0)
    f1 = np.divide(
        2.0 * precision * recall,
        precision + recall,
        out=np.zeros_like(tp),
        where=(precision + recall) > 0,
    )

    macro_f1 = float(np.mean(f1))
    total_support = int(support.sum())
    acc = float(accuracy_score(y_true, y_pred)) if y_true else 0.0

    report: Dict[str, Any] = {}
    for idx, name in enumerate(class_names):
        report[name] = {
            "precision": round(float(precision[idx]), 4),
            "recall": round(float(recall[idx]), 4),
            "f1-score": round(float(f1[idx]), 4),
            "support": int(support[idx]),
        }
    report["accuracy"] = round(acc, 4)
    report["macro avg"] = {
        "precision": round(float(np.mean(precision)), 4),
        "recall": round(float(np.mean(recall)), 4),
        "f1-score": round(macro_f1, 4),
        "support": total_support,
    }
    weights = support / max(1, total_support)
    report["weighted avg"] = {
        "precision": round(float(np.sum(precision * weights)), 4),
        "recall": round(float(np.sum(recall * weights)), 4),
        "f1-score": round(float(np.sum(f1 * weights)), 4),
        "support": total_support,
    }
    return macro_f1, cm_arr.tolist(), report


def run_epoch(model, loader, criterion, optimizer, device, train: bool = True):
    model.train() if train else model.eval()
    total_loss = 0.0
    preds_all: List[int] = []
    targets_all: List[int] = []

    with torch.set_grad_enabled(train):
        for images, targets in loader:
            images = images.to(device)
            targets = targets.to(device)

            if train:
                assert optimizer is not None
                optimizer.zero_grad()

            outputs = model(images)
            loss = criterion(outputs, targets)

            if train:
                loss.backward()
                optimizer.step()

            total_loss += float(loss.item()) * images.size(0)
            preds = outputs.argmax(dim=1).cpu().tolist()
            preds_all.extend(preds)
            targets_all.extend(targets.cpu().tolist())

    avg_loss = total_loss / max(1, len(targets_all))
    acc = float(accuracy_score(targets_all, preds_all)) if targets_all else 0.0
    macro_f1, _, _ = (
        compute_classification_metrics(targets_all, preds_all, VALID_CLASSES)
        if targets_all
        else (0.0, [], {})
    )
    return avg_loss, acc, macro_f1, targets_all, preds_all


def train_pipeline(args: argparse.Namespace) -> int:
    ai_root = Path(__file__).resolve().parent
    dataset_root = Path(args.dataset_dir) if args.dataset_dir else ai_root / "datasets" / "textile_defects"
    annotations_csv = ai_root / "datasets" / "annotations.csv"
    splits_dir = ai_root / "datasets" / "splits"
    models_dir = ai_root / "models"

    print("[Preflight] Running dataset validation & duplicate/leakage check...")
    report = validate_dataset(
        dataset_root,
        annotations_csv,
        min_per_class=args.min_per_class,
        require_complete_annotations=True,
    )
    if not report["valid"]:
        print("[ABORTED] Dataset is not ready for MobileNetV3 training:")
        for err in report["errors"]:
            print(f"  - {err}")
        print(f"  Class counts: {report['class_counts']}")
        return 2

    if args.check_only:
        print("[CHECK-ONLY] Dataset passed validation:")
        print(json.dumps({k: v for k, v in report.items() if k != "valid_records"}, indent=2))
        return 0

    split_summary = create_leakage_safe_splits(report["valid_records"], splits_dir, seed=args.seed)
    print(f"[Splits] Created leakage-safe manifests: {split_summary}")

    class_to_idx = {c: idx for idx, c in enumerate(VALID_CLASSES)}
    idx_to_class = {idx: c for c, idx in class_to_idx.items()}

    train_tfms = transforms.Compose([
        transforms.Resize((256, 256)),
        transforms.RandomResizedCrop(224, scale=(0.8, 1.0)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomVerticalFlip(p=0.5),
        transforms.RandomRotation(degrees=15),
        transforms.ColorJitter(brightness=0.12, contrast=0.12),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    eval_tfms = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])

    train_ds = ManifestTextileDataset(splits_dir / "train_manifest.csv", class_to_idx, train_tfms)
    val_ds = ManifestTextileDataset(splits_dir / "val_manifest.csv", class_to_idx, eval_tfms)
    test_ds = ManifestTextileDataset(splits_dir / "test_manifest.csv", class_to_idx, eval_tfms)

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=args.batch_size, shuffle=False, num_workers=0)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[Device] Training MobileNetV3-{args.arch} on {device}")

    model = build_mobilenetv3(arch=args.arch, num_classes=len(VALID_CLASSES), pretrained=True).to(device)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)

    # Stage 1: Train classifier head only
    for param in model.features.parameters():
        param.requires_grad = False

    optimizer = torch.optim.AdamW(model.classifier.parameters(), lr=1e-3, weight_decay=1e-4)
    best_val_f1 = -1.0
    models_dir.mkdir(parents=True, exist_ok=True)
    weights_path = models_dir / "mobilenetv3_printtrace.pth"

    history = []
    for epoch in range(1, args.head_epochs + 1):
        tr_loss, tr_acc, tr_f1, _, _ = run_epoch(model, train_loader, criterion, optimizer, device, train=True)
        va_loss, va_acc, va_f1, _, _ = run_epoch(model, val_loader, criterion, None, device, train=False)
        history.append({"stage": "head", "epoch": epoch, "train_acc": tr_acc, "val_acc": va_acc, "val_f1": va_f1})
        print(f"[Stage 1 | Epoch {epoch}/{args.head_epochs}] train_acc={tr_acc:.4f} val_acc={va_acc:.4f} val_f1={va_f1:.4f}")
        if va_f1 > best_val_f1:
            best_val_f1 = va_f1
            torch.save({"arch": args.arch, "state_dict": model.state_dict(), "class_to_idx": class_to_idx}, weights_path)

    # Stage 2: Fine-tune top backbone blocks + classifier
    for layer in list(model.features.children())[-4:]:
        for param in layer.parameters():
            param.requires_grad = True

    optimizer = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=2e-4, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, args.finetune_epochs))

    for epoch in range(1, args.finetune_epochs + 1):
        tr_loss, tr_acc, tr_f1, _, _ = run_epoch(model, train_loader, criterion, optimizer, device, train=True)
        va_loss, va_acc, va_f1, _, _ = run_epoch(model, val_loader, criterion, None, device, train=False)
        scheduler.step()
        history.append({"stage": "finetune", "epoch": epoch, "train_acc": tr_acc, "val_acc": va_acc, "val_f1": va_f1})
        print(f"[Stage 2 | Epoch {epoch}/{args.finetune_epochs}] train_acc={tr_acc:.4f} val_acc={va_acc:.4f} val_f1={va_f1:.4f}")
        if va_f1 > best_val_f1:
            best_val_f1 = va_f1
            torch.save({"arch": args.arch, "state_dict": model.state_dict(), "class_to_idx": class_to_idx}, weights_path)

    # Final held-out test evaluation using best checkpoint
    ckpt = torch.load(weights_path, map_location=device, weights_only=True)
    model.load_state_dict(ckpt["state_dict"])
    test_loss, test_acc, test_f1, y_true, y_pred = run_epoch(model, test_loader, criterion, None, device, train=False)

    _, cm, cls_report = compute_classification_metrics(y_true, y_pred, VALID_CLASSES)

    eval_report = {
        "architecture": f"mobilenet_v3_{args.arch}",
        "device": str(device),
        "split_summary": split_summary,
        "best_val_macro_f1": round(best_val_f1, 4),
        "test_loss": round(test_loss, 4),
        "test_accuracy": round(test_acc, 4),
        "test_macro_f1": round(test_f1, 4),
        "confusion_matrix_labels": list(VALID_CLASSES),
        "confusion_matrix": cm,
        "classification_report": cls_report,
        "history": history,
    }

    with (models_dir / "class_mapping.json").open("w", encoding="utf-8") as f:
        json.dump({"idx_to_class": idx_to_class, "display_names": CLASS_TO_DISPLAY}, f, indent=2)

    with (models_dir / "evaluation_report.json").open("w", encoding="utf-8") as f:
        json.dump(eval_report, f, indent=2)

    print(f"[Complete] Saved weights to {weights_path}")
    print(f"[Metrics] Test Accuracy={test_acc:.4f}, Macro-F1={test_f1:.4f}")
    return 0


def parse_args():
    parser = argparse.ArgumentParser(description="Train MobileNetV3 textile defect classifier")
    parser.add_argument("--dataset-dir", type=str, default=None)
    parser.add_argument("--arch", choices=["small", "large"], default="large")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--head-epochs", type=int, default=5)
    parser.add_argument("--finetune-epochs", type=int, default=15)
    parser.add_argument("--min-per-class", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--check-only", action="store_true", help="Only validate dataset without training")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(train_pipeline(parse_args()))
