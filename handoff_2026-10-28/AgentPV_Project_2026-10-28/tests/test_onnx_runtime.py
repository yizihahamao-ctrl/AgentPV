"""Verify the deployment path can run the shipped model without importing torch."""
import sys
import unittest
from pathlib import Path

import numpy as np
import onnxruntime as ort

from edge.inference import EdgeInferenceEngine


class OnnxRuntimeTests(unittest.TestCase):
    def test_full_window_matches_direct_onnx_prediction(self):
        engine = EdgeInferenceEngine()
        self.assertEqual(engine.backend, "onnxruntime")
        matrix = np.random.default_rng(42).normal(size=(50, 8)).astype(np.float32)
        rows = [
            dict(zip(engine.feature_cols, values), system_id="parity_test", system_type="PV", timestamp="2026-09-08T00:00:00Z")
            for values in matrix.tolist()
        ]
        result = engine.predict(rows)
        session = ort.InferenceSession(
            str(Path(__file__).resolve().parents[1] / "models/model.onnx"),
            providers=["CPUExecutionProvider"],
        )
        logits = session.run(["output"], {"input": matrix.T[None, ...]})[0][0]
        probabilities = np.exp(logits - logits.max())
        probabilities /= probabilities.sum()
        expected_id = int(np.argmax(probabilities))
        self.assertEqual(result["fault_class"], engine.class_mapping[expected_id])
        self.assertAlmostEqual(result["confidence"], float(probabilities[expected_id]), places=6)
        self.assertEqual(result["system_id"], "parity_test")
        self.assertNotIn("torch", sys.modules)

    def test_strict_bess_window_preserves_all_eight_features(self):
        engine = EdgeInferenceEngine()
        matrix = np.random.default_rng(7).normal(size=(50, 8)).astype(np.float32)
        rows = [
            dict(
                zip(engine.feature_cols, values),
                system_id="bess_contract_test",
                system_type="BESS",
                timestamp=f"2026-09-28T00:00:{index:02d}+00:00",
            )
            for index, values in enumerate(matrix.tolist())
        ]
        result = engine.predict_window(rows)
        self.assertEqual(result["window_size"], 50)
        self.assertEqual(set(result["sensor_snapshot"]), set(engine.feature_cols))
        self.assertEqual(result["sensor_units"]["capacity"], "Ah")
        self.assertEqual(result["sensor_units"]["soc"], "percent")
        self.assertEqual(len(result["sensor_window"]), 50)

    def test_strict_window_rejects_padding(self):
        engine = EdgeInferenceEngine()
        row = {
            feature: 1.0 for feature in engine.feature_cols
        }
        rows = [
            dict(row, system_id="short", system_type="PV", timestamp=str(i))
            for i in range(49)
        ]
        with self.assertRaises(ValueError):
            engine.predict_window(rows)


if __name__ == "__main__":
    unittest.main()
