"""High-impact checks for frozen-fixture pilot execution and one repair."""
import json
from unittest.mock import patch
import unittest

from scripts import phase2_formal_pilot as pilot


class FormalPilotRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = json.loads((pilot.FROZEN / "manifest.json").read_text(encoding="utf-8"))
        entry = manifest["fixtures"][10]
        cls.fixture = json.loads((pilot.FROZEN / entry["file"]).read_text(encoding="utf-8"))
        cls.fixture_hash = entry["fixture_sha256"]
        cls.budget = json.loads(pilot.BUDGET.read_text(encoding="utf-8"))

    def _payload(self, value):
        return {
            "recommended_action": "Inspect the affected BESS module safely.",
            "urgency": "scheduled", "reasoning_trace": ["Temperature is elevated."],
            "knowledge_sources": [], "confidence": "medium",
            "atomic_claims": [{
                "claim_id": "claim-01", "claim_type": "observation",
                "text": f"Step 49 temperature is {value} degC.",
                "evidence_ids": ["sensor_window:0001"],
                "quoted_values": [{"evidence_id": "sensor_window:0001",
                                   "feature": "temperature", "step_index": 49,
                                   "value": value, "unit": "degC"}],
            }],
        }

    def test_one_repair_uses_frozen_sensor_value_and_keeps_raw_outputs(self):
        true_value = float(self.fixture["sensor_window"][49]["temperature"])
        replies = [
            (json.dumps(self._payload(999.0)), {"response_model": "mock"}, 1.0),
            (json.dumps(self._payload(true_value)), {"response_model": "mock"}, 2.0),
        ]
        with patch.object(pilot, "_call", side_effect=replies) as call:
            result = pilot._run_one(
                self.fixture, self.fixture_hash, "two_mechanism_method",
                {"provider": "ollama", "model_id": "mock"}, self.budget,
            )
        self.assertEqual(call.call_count, 2)
        self.assertTrue(result["repair_attempted"])
        self.assertFalse(result["fallback"])
        self.assertFalse(result["first_pass_claim_valid"])
        self.assertTrue(result["final_audit"]["valid"])
        self.assertIn("999.0", result["raw_first_output"])
        self.assertIn(str(true_value), result["raw_repair_output"])

    def test_no_retrieval_view_cannot_cite_knowledge(self):
        snapshot = pilot._condition_snapshot(self.fixture, "no_retrieval_baseline")
        self.assertFalse(any(value.startswith("knowledge:") for value in snapshot.allowed_evidence_ids))
        self.assertNotEqual(snapshot.snapshot_hash, self.fixture["evidence_snapshot"]["snapshot_hash"])

    def test_budget_restart_preserves_all_evidence_inputs(self):
        old = pilot.ROOT / "data" / "phase2_frozen_2026-10-19"
        old_manifest = json.loads((old / "manifest.json").read_text(encoding="utf-8"))
        new_manifest = json.loads((pilot.FROZEN / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(new_manifest["supersedes_manifest_hash"], old_manifest["manifest_hash"])
        for earlier, current in zip(old_manifest["fixtures"], new_manifest["fixtures"]):
            a = json.loads((old / earlier["file"]).read_text(encoding="utf-8"))
            b = json.loads((pilot.FROZEN / current["file"]).read_text(encoding="utf-8"))
            self.assertEqual(a["evidence_snapshot"], b["evidence_snapshot"])
            self.assertEqual(a["sensor_window"], b["sensor_window"])
            self.assertEqual(a["retrieval_results"], b["retrieval_results"])
            self.assertEqual(current["prior_fixture_sha256"], earlier["fixture_sha256"])
            a.pop("generation_budget"); a.pop("generation_budget_sha256")
            b.pop("generation_budget"); b.pop("generation_budget_sha256")
            self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
