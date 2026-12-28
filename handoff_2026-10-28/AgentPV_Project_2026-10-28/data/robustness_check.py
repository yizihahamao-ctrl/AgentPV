"""Evaluate classifier robustness under simple synthetic sensor noise."""
import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort

sys.path.append(str(Path(__file__).parent.parent))

BATCH_SIZE = 256
NOISE_SCALES = [0.02, 0.05, 0.10]


def softmax(logits):
    logits = logits - np.max(logits, axis=1, keepdims=True)
    exp_logits = np.exp(logits)
    return exp_logits / np.sum(exp_logits, axis=1, keepdims=True)


def evaluate_accuracy(session, x_data, y_data, batch_size=BATCH_SIZE):
    predictions = []
    confidences = []
    for start in range(0, len(x_data), batch_size):
        batch = x_data[start:start + batch_size].astype(np.float32)
        batch = np.transpose(batch, (0, 2, 1))
        logits = session.run(["output"], {"input": batch})[0]
        probs = softmax(logits)
        predictions.append(np.argmax(probs, axis=1))
        confidences.append(np.max(probs, axis=1))

    pred = np.concatenate(predictions)
    conf = np.concatenate(confidences)
    return {
        "accuracy": round(float(np.mean(pred == y_data)), 4),
        "mean_confidence": round(float(np.mean(conf)), 4),
    }


def add_relative_noise(x_data, noise_scale, seed=42):
    rng = np.random.default_rng(seed)
    feature_std = np.std(x_data, axis=(0, 1), keepdims=True)
    noise = rng.normal(loc=0.0, scale=noise_scale, size=x_data.shape) * feature_std
    return (x_data + noise).astype(np.float32)


def main():
    root = Path(__file__).parent.parent
    processed_dir = root / "data" / "processed"
    model_path = root / "models" / "model.onnx"
    output_path = root / "reports" / "dataset_robustness.json"

    x_test = np.load(processed_dir / "X_test.npy")
    y_test = np.load(processed_dir / "y_test.npy")
    session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])

    report = {
        "description": "Noise stress test for the synthetic held-out test split.",
        "baseline": evaluate_accuracy(session, x_test, y_test),
        "noise_tests": {},
        "interpretation": (
            "This is not a substitute for real field validation. It documents that the "
            "reported test accuracy comes from a controlled synthetic benchmark and that "
            "performance should be rechecked under noise and domain shift."
        ),
    }

    for noise_scale in NOISE_SCALES:
        noisy_x = add_relative_noise(x_test, noise_scale=noise_scale)
        report["noise_tests"][f"relative_noise_{noise_scale:.2f}"] = evaluate_accuracy(
            session,
            noisy_x,
            y_test,
        )

    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(json.dumps(report, indent=2))
    print(f"Saved robustness report to {output_path}")


if __name__ == "__main__":
    main()
