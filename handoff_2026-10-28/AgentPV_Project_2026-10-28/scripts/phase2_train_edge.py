"""Train and export an episode-isolated Phase-2 edge model."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import random
import sys

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, f1_score
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.constants import FEATURE_COLUMNS  # noqa: E402
from edge.model import FaultClassifier1DCNN  # noqa: E402

DATA = ROOT / "data" / os.getenv("PHASE2_DATA_DIR", "phase2_candidates")
MODEL_STEM = os.getenv("PHASE2_MODEL_STEM", "phase2_model")
SEED = 20261012
WINDOW_STARTS = tuple(range(30, 91, 10))


def load_split(split: str):
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    xs, ys, groups = [], [], []
    for item in manifest["episodes"]:
        if item["split"] != split: continue
        episode = json.loads((DATA / split / f"{item['episode_id']}.json").read_text(encoding="utf-8"))
        for start in WINDOW_STARTS:
            xs.append([[step[f] for f in FEATURE_COLUMNS] for step in episode["steps"][start:start + 50]])
            ys.append(item["class_id"]); groups.append(item["episode_id"])
    return np.asarray(xs, dtype=np.float32), np.asarray(ys, dtype=np.int64), groups


def train() -> dict:
    random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
    x_train, y_train, train_groups = load_split("train")
    x_val, y_val, val_groups = load_split("val")
    mean = x_train.reshape(-1, len(FEATURE_COLUMNS)).mean(axis=0)
    std = x_train.reshape(-1, len(FEATURE_COLUMNS)).std(axis=0)
    std[std < 1e-6] = 1.0
    x_train = (x_train - mean) / std; x_val = (x_val - mean) / std
    train_ds = TensorDataset(torch.from_numpy(x_train).permute(0, 2, 1), torch.from_numpy(y_train))
    val_x = torch.from_numpy(x_val).permute(0, 2, 1); val_y = torch.from_numpy(y_val)
    loader = DataLoader(train_ds, batch_size=32, shuffle=True, generator=torch.Generator().manual_seed(SEED))
    model = FaultClassifier1DCNN(input_channels=8, num_classes=12, sequence_length=50)
    optimizer = torch.optim.Adam(model.parameters(), lr=8e-4, weight_decay=1e-4)
    criterion = nn.CrossEntropyLoss()
    best, best_state, wait = -1.0, None, 0
    history = []
    for epoch in range(1, 81):
        model.train(); total = 0.0
        for xb, yb in loader:
            optimizer.zero_grad(); logits = model(xb); loss = criterion(logits, yb); loss.backward(); optimizer.step(); total += loss.item()
        model.eval()
        with torch.no_grad(): pred = model(val_x).argmax(1).numpy()
        macro = f1_score(y_val, pred, average="macro", zero_division=0)
        history.append({"epoch": epoch, "train_loss": total / len(loader), "val_macro_f1": float(macro)})
        if macro > best + 1e-5:
            best, best_state, wait = macro, copy.deepcopy(model.state_dict()), 0
        else:
            wait += 1
        if wait >= 15: break
    model.load_state_dict(best_state); model.eval()
    models = ROOT / "models"; models.mkdir(exist_ok=True)
    pth = models / f"{MODEL_STEM}.pth"; onnx = models / f"{MODEL_STEM}.onnx"; scaler = models / f"{MODEL_STEM}.scaler.json"
    torch.save(model.state_dict(), pth)
    scaler.write_text(json.dumps({"feature_order": FEATURE_COLUMNS, "mean": mean.tolist(), "std": std.tolist(), "source_split": "train"}, indent=2), encoding="utf-8")
    torch.onnx.export(model, torch.randn(1, 8, 50), str(onnx), opset_version=17, input_names=["input"], output_names=["output"], dynamic_axes={"input": {0: "batch_size"}, "output": {0: "batch_size"}}, dynamo=False)
    with torch.no_grad(): val_pred = model(val_x).argmax(1).numpy()
    report = {
        "seed": SEED, "dataset": DATA.relative_to(ROOT).as_posix(), "model_stem": MODEL_STEM,
        "train_windows": len(x_train), "validation_windows": len(x_val),
        "train_episode_count": len(set(train_groups)), "validation_episode_count": len(set(val_groups)),
        "window_starts": WINDOW_STARTS, "best_validation_macro_f1": float(best),
        "validation_accuracy": float(accuracy_score(y_val, val_pred)), "epochs_run": len(history),
        "model_sha256": hashlib.sha256(onnx.read_bytes()).hexdigest(), "scaler_sha256": hashlib.sha256(scaler.read_bytes()).hexdigest(),
        "history": history,
    }
    out = ROOT / "reports" / "phase2" / f"{MODEL_STEM}_training.json"; out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__": print(json.dumps(train(), indent=2))
