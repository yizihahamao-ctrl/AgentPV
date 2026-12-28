import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

sys.path.append(str(Path(__file__).parent.parent))
from common.constants import (
    CLASS_MAPPING,
    DATASET_STEP,
    FEATURE_COLUMNS,
    RANDOM_SEED,
    TARGET_SEQUENCES_PER_CLASS,
    WINDOW_SIZE,
)
from generate_battery_data import BatteryDataGenerator
from generate_pv_data import PVDataGenerator


OPERATING_CONDITIONS = {
    "low_irradiance": "PV irradiance below 400 W/m2 or low-power operating period",
    "high_irradiance": "PV irradiance above 700 W/m2 during strong sun",
    "high_temperature": "PV/BESS temperature above nominal operating baseline",
    "charge_discharge_variation": "BESS current includes charging and discharging cases",
}


def _window_class_dataframe(df, label, window_size, step, target_sequences):
    df = df.sort_values("timestamp").copy()
    for col in FEATURE_COLUMNS:
        if col not in df.columns:
            df[col] = 0.0
    df = df.fillna(0)
    values = df[FEATURE_COLUMNS].to_numpy(dtype=np.float32)

    windows = []
    max_start = len(values) - window_size
    for start in range(0, max_start + 1, step):
        windows.append(values[start:start + window_size])
        if len(windows) >= target_sequences:
            break

    if len(windows) < target_sequences:
        raise ValueError(
            f"Class {CLASS_MAPPING[label]} produced only {len(windows)} windows; "
            f"increase raw samples or reduce step."
        )

    labels = np.full(len(windows), label, dtype=np.int64)
    return np.stack(windows).astype(np.float32), labels


def _generate_pv_class(generator, fault_id, raw_samples):
    method_name = generator.FAULT_CLASSES[fault_id].replace("-", "_")
    method = getattr(generator, f"generate_{method_name}")
    df = method(raw_samples)
    df["fault_class"] = fault_id
    df["system_type"] = "PV"
    return df


def _generate_bess_class(generator, fault_id, raw_samples):
    method_name = generator.FAULT_CLASSES[fault_id].replace("-", "_")
    method = getattr(generator, f"generate_{method_name}")
    df = method(raw_samples)
    df["fault_class"] = fault_id + 7
    df["system_type"] = "BESS"
    return df


def generate_full_dataset(
    target_sequences_per_class=TARGET_SEQUENCES_PER_CLASS,
    window_size=WINDOW_SIZE,
    step=DATASET_STEP,
    seed=RANDOM_SEED,
):
    """Generate a reproducible, balanced dataset with 50k+ windowed samples."""
    np.random.seed(seed)
    raw_samples_per_class = (target_sequences_per_class - 1) * step + window_size

    print("Generating windowed AgentPV dataset")
    print(f"Target windows per class: {target_sequences_per_class}")
    print(f"Raw samples per class: {raw_samples_per_class}")
    print(f"Window size: {window_size}; step: {step}; seed: {seed}")

    pv_gen = PVDataGenerator(seed=seed)
    bess_gen = BatteryDataGenerator(seed=seed)

    all_sequences = []
    all_labels = []

    for fault_id in range(7):
        class_name = CLASS_MAPPING[fault_id]
        print(f"Generating {class_name}...")
        df = _generate_pv_class(pv_gen, fault_id, raw_samples_per_class)
        X, y = _window_class_dataframe(
            df, fault_id, window_size, step, target_sequences_per_class
        )
        all_sequences.append(X)
        all_labels.append(y)

    for fault_id in range(5):
        label = fault_id + 7
        class_name = CLASS_MAPPING[label]
        print(f"Generating {class_name}...")
        df = _generate_bess_class(bess_gen, fault_id, raw_samples_per_class)
        X, y = _window_class_dataframe(
            df, label, window_size, step, target_sequences_per_class
        )
        all_sequences.append(X)
        all_labels.append(y)

    sequences = np.concatenate(all_sequences, axis=0)
    labels = np.concatenate(all_labels, axis=0)

    X_train, X_temp, y_train, y_temp = train_test_split(
        sequences,
        labels,
        test_size=0.3,
        random_state=seed,
        stratify=labels,
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp,
        y_temp,
        test_size=0.5,
        random_state=seed,
        stratify=y_temp,
    )

    output_dir = Path(__file__).parent.parent / "data" / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)
    np.save(output_dir / "X_train.npy", X_train)
    np.save(output_dir / "X_val.npy", X_val)
    np.save(output_dir / "X_test.npy", X_test)
    np.save(output_dir / "y_train.npy", y_train)
    np.save(output_dir / "y_val.npy", y_val)
    np.save(output_dir / "y_test.npy", y_test)

    total_distribution = Counter(labels.tolist())
    train_distribution = Counter(y_train.tolist())
    val_distribution = Counter(y_val.tolist())
    test_distribution = Counter(y_test.tolist())

    metadata = {
        "n_classes": 12,
        "class_mapping": CLASS_MAPPING,
        "feature_cols": FEATURE_COLUMNS,
        "window_size": window_size,
        "step": step,
        "random_seed": seed,
        "raw_samples_per_class": raw_samples_per_class,
        "total_samples": int(len(labels)),
        "train_samples": int(len(X_train)),
        "val_samples": int(len(X_val)),
        "test_samples": int(len(X_test)),
        "operating_conditions": OPERATING_CONDITIONS,
        "class_distribution": {
            CLASS_MAPPING[i]: int(total_distribution[i]) for i in range(12)
        },
        "split_class_distribution": {
            "train": {CLASS_MAPPING[i]: int(train_distribution[i]) for i in range(12)},
            "val": {CLASS_MAPPING[i]: int(val_distribution[i]) for i in range(12)},
            "test": {CLASS_MAPPING[i]: int(test_distribution[i]) for i in range(12)},
        },
    }

    with open(output_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print("Dataset saved successfully.")
    print(f"Total windowed samples: {len(labels)}")
    print(f"Train/Val/Test: {len(X_train)}/{len(X_val)}/{len(X_test)}")
    print("Class distribution:")
    for i in range(12):
        print(f"  {CLASS_MAPPING[i]}: {total_distribution[i]}")


if __name__ == "__main__":
    generate_full_dataset()
