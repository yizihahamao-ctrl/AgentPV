"""Export and benchmark the ONNX model used by the edge inference service."""
import os
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch
import torch.onnx

os.environ["TORCH_ONNX_USE_DYNAMO"] = "0"

sys.path.append(str(Path(__file__).parent.parent))
from edge.model import FaultClassifier1DCNN


def export_to_onnx(model, input_shape=(1, 8, 50), onnx_path=None):
    if onnx_path is None:
        onnx_path = Path(__file__).parent.parent / "models" / "model.onnx"

    onnx_path = Path(onnx_path)
    onnx_path.parent.mkdir(parents=True, exist_ok=True)

    model.eval()
    model.cpu()
    dummy_input = torch.randn(input_shape)

    torch.onnx.export(
        model,
        dummy_input,
        str(onnx_path),
        export_params=True,
        opset_version=11,
        input_names=["input"],
        output_names=["output"],
        dynamic_axes={"input": {0: "batch_size"}, "output": {0: "batch_size"}},
    )
    print(f"Exported ONNX model to {onnx_path}")
    return onnx_path


def benchmark_onnx(onnx_path, num_runs=1000):
    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    test_input = np.random.randn(1, 8, 50).astype(np.float32)

    for _ in range(10):
        session.run(["output"], {"input": test_input})

    latencies = []
    for _ in range(num_runs):
        start = time.perf_counter()
        session.run(["output"], {"input": test_input})
        end = time.perf_counter()
        latencies.append((end - start) * 1000)

    latencies = np.array(latencies)
    print(f"ONNX inference benchmark ({num_runs} runs)")
    print(f"  Mean: {np.mean(latencies):.2f} ms")
    print(f"  P95: {np.percentile(latencies, 95):.2f} ms")
    print(f"  Min: {np.min(latencies):.2f} ms")
    print(f"  Max: {np.max(latencies):.2f} ms")
    return latencies


if __name__ == "__main__":
    model_path = Path(__file__).parent.parent / "models" / "best_model.pth"
    if not model_path.exists():
        print(f"Model checkpoint not found: {model_path}")
        sys.exit(1)

    model = FaultClassifier1DCNN(input_channels=8, num_classes=12, sequence_length=50)
    model.load_state_dict(torch.load(model_path, map_location="cpu"))

    total_params = sum(p.numel() for p in model.parameters())
    print(f"Model parameters: {total_params}")

    onnx_path = export_to_onnx(model)

    import onnx

    onnx_model = onnx.load(str(onnx_path))
    initializer_count = len(onnx_model.graph.initializer)
    print(f"ONNX initializer count: {initializer_count}")
    assert initializer_count > 0, "ONNX export did not include model weights."

    latencies = benchmark_onnx(onnx_path)

    size_mb = onnx_path.stat().st_size / (1024 * 1024)
    print(f"ONNX file size: {size_mb:.2f} MB")
    print("Size check:", "pass" if size_mb < 50 else "fail")
    print("Latency check:", "pass" if np.percentile(latencies, 95) < 100 else "fail")
