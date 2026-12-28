"""Export the trained PyTorch checkpoint to TorchScript for fallback inference."""
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.append(str(Path(__file__).parent.parent))
from edge.model import FaultClassifier1DCNN


def export_torchscript(model_pth_path=None, output_pt_path=None):
    project_root = Path(__file__).parent.parent

    if model_pth_path is None:
        model_pth_path = project_root / "models" / "best_model.pth"
    if output_pt_path is None:
        output_pt_path = project_root / "models" / "model.pt"

    model_pth_path = Path(model_pth_path)
    output_pt_path = Path(output_pt_path)
    output_pt_path.parent.mkdir(parents=True, exist_ok=True)

    if not model_pth_path.exists():
        raise FileNotFoundError(f"Model checkpoint not found: {model_pth_path}")

    print(f"Loading PyTorch checkpoint: {model_pth_path}")
    model = FaultClassifier1DCNN(input_channels=8, num_classes=12, sequence_length=50)
    model.load_state_dict(torch.load(model_pth_path, map_location="cpu"))
    model.eval()

    dummy_input = torch.randn(1, 8, 50)
    print("Exporting TorchScript model...")
    with torch.no_grad():
        traced_model = torch.jit.trace(model, dummy_input)

    traced_model.save(str(output_pt_path))
    size_mb = output_pt_path.stat().st_size / (1024 * 1024)
    print(f"Saved TorchScript model to {output_pt_path}")
    print(f"Model size: {size_mb:.2f} MB")

    with torch.no_grad():
        for _ in range(10):
            traced_model(dummy_input)

        latencies = []
        for _ in range(1000):
            start = time.perf_counter()
            traced_model(dummy_input)
            end = time.perf_counter()
            latencies.append((end - start) * 1000)

    latencies = np.array(latencies)
    print(
        "TorchScript inference latency: "
        f"mean={np.mean(latencies):.2f} ms, "
        f"p95={np.percentile(latencies, 95):.2f} ms"
    )

    return traced_model


if __name__ == "__main__":
    export_torchscript()
