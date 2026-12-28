"""Train the compact 1D CNN edge classifier and export evaluation artifacts."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.utils.class_weight import compute_class_weight
from torch.utils.data import DataLoader, TensorDataset

sys.path.append(str(Path(__file__).parent.parent))
from edge.model import FaultClassifier1DCNN


def train_model():
    project_root = Path(__file__).parent.parent
    data_dir = project_root / "data" / "processed"
    reports_dir = project_root / "reports"
    models_dir = project_root / "models"
    reports_dir.mkdir(parents=True, exist_ok=True)
    models_dir.mkdir(parents=True, exist_ok=True)

    x_train = np.load(data_dir / "X_train.npy")
    y_train = np.load(data_dir / "y_train.npy")
    x_val = np.load(data_dir / "X_val.npy")
    y_val = np.load(data_dir / "y_val.npy")

    with open(data_dir / "metadata.json", "r", encoding="utf-8") as f:
        metadata = json.load(f)

    class_names = [
        metadata["class_mapping"][str(i)]
        for i in range(metadata["n_classes"])
    ]
    n_classes = len(class_names)

    x_train_t = torch.FloatTensor(x_train).permute(0, 2, 1)
    x_val_t = torch.FloatTensor(x_val).permute(0, 2, 1)
    y_train_t = torch.LongTensor(y_train)
    y_val_t = torch.LongTensor(y_val)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    class_weights = compute_class_weight(
        "balanced",
        classes=np.unique(y_train),
        y=y_train,
    )
    class_weights = torch.FloatTensor(class_weights).to(device)
    print("Class weights:", class_weights.cpu().numpy())

    train_loader = DataLoader(
        TensorDataset(x_train_t, y_train_t),
        batch_size=64,
        shuffle=True,
    )
    val_loader = DataLoader(
        TensorDataset(x_val_t, y_val_t),
        batch_size=128,
        shuffle=False,
    )

    model = FaultClassifier1DCNN(
        input_channels=8,
        num_classes=n_classes,
        sequence_length=50,
    ).to(device)

    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = optim.Adam(model.parameters(), lr=0.0005, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(
        optimizer,
        patience=5,
        factor=0.5,
    )

    epochs = 40
    best_val_f1 = 0.0
    patience = 12
    early_stop_counter = 0
    best_model_path = models_dir / "best_model.pth"

    train_losses = []
    val_losses = []
    val_f1s = []

    print("Starting training...")
    for epoch in range(epochs):
        model.train()
        train_loss = 0.0

        for batch_x, batch_y in train_loader:
            batch_x = batch_x.to(device)
            batch_y = batch_y.to(device)

            noise = torch.randn_like(batch_x) * 0.01
            scale = torch.empty(batch_x.size(0), 1, 1).uniform_(0.95, 1.05).to(device)
            batch_x = (batch_x + noise) * scale

            optimizer.zero_grad()
            outputs = model(batch_x)
            loss = criterion(outputs, batch_y)
            loss.backward()
            optimizer.step()
            train_loss += loss.item()

        avg_train_loss = train_loss / len(train_loader)

        model.eval()
        val_loss = 0.0
        all_preds = []
        all_labels = []
        with torch.no_grad():
            for batch_x, batch_y in val_loader:
                batch_x = batch_x.to(device)
                batch_y = batch_y.to(device)
                outputs = model(batch_x)
                loss = criterion(outputs, batch_y)
                val_loss += loss.item()
                _, predicted = torch.max(outputs, 1)
                all_preds.extend(predicted.cpu().numpy())
                all_labels.extend(batch_y.cpu().numpy())

        avg_val_loss = val_loss / len(val_loader)
        val_f1 = f1_score(all_labels, all_preds, average="macro")
        train_losses.append(avg_train_loss)
        val_losses.append(avg_val_loss)
        val_f1s.append(val_f1)

        print(
            f"Epoch {epoch + 1:3d}/{epochs} | "
            f"Train Loss: {avg_train_loss:.4f} | "
            f"Val Loss: {avg_val_loss:.4f} | "
            f"Macro F1: {val_f1:.4f}"
        )

        scheduler.step(avg_val_loss)

        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            early_stop_counter = 0
            torch.save(model.state_dict(), best_model_path)
            print(f"Saved new best model to {best_model_path} (F1={val_f1:.4f})")
        else:
            early_stop_counter += 1
            if early_stop_counter >= patience:
                print(f"Early stopping at epoch {epoch + 1}; best F1={best_val_f1:.4f}")
                break

    print(f"\nTraining finished. Best validation macro F1: {best_val_f1:.4f}")

    model.load_state_dict(torch.load(best_model_path, map_location="cpu"))
    model.eval()
    all_preds = []
    all_labels = []
    with torch.no_grad():
        for batch_x, batch_y in val_loader:
            outputs = model(batch_x.to(device))
            _, predicted = torch.max(outputs, 1)
            all_preds.extend(predicted.cpu().numpy())
            all_labels.extend(batch_y.numpy())

    report_text = classification_report(
        all_labels,
        all_preds,
        target_names=class_names,
        digits=4,
    )
    report_dict = classification_report(
        all_labels,
        all_preds,
        target_names=class_names,
        digits=4,
        output_dict=True,
    )
    print("\nValidation classification report")
    print(report_text)

    with open(reports_dir / "model_evaluation.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "split": "validation",
                "best_val_macro_f1": float(best_val_f1),
                "classification_report": report_dict,
                "class_names": class_names,
                "train_samples": int(len(x_train)),
                "val_samples": int(len(x_val)),
            },
            f,
            indent=2,
        )

    cm = confusion_matrix(all_labels, all_preds)
    plt.figure(figsize=(12, 10))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=class_names,
        yticklabels=class_names,
    )
    plt.title("Confusion Matrix on Validation Set")
    plt.xlabel("Predicted")
    plt.ylabel("True")
    plt.tight_layout()
    cm_path = reports_dir / "confusion_matrix.png"
    plt.savefig(cm_path)
    plt.close()
    print(f"Saved confusion matrix to {cm_path}")

    plt.figure(figsize=(10, 5))
    plt.subplot(1, 2, 1)
    plt.plot(train_losses, label="Train Loss")
    plt.plot(val_losses, label="Val Loss")
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.legend()
    plt.title("Loss Curves")

    plt.subplot(1, 2, 2)
    plt.plot(val_f1s, label="Val Macro F1")
    plt.xlabel("Epoch")
    plt.ylabel("F1 Score")
    plt.legend()
    plt.title("Validation F1")
    plt.tight_layout()
    curve_path = reports_dir / "training_curves.png"
    plt.savefig(curve_path)
    plt.close()
    print(f"Saved training curves to {curve_path}")

    return model, best_val_f1


if __name__ == "__main__":
    train_model()
