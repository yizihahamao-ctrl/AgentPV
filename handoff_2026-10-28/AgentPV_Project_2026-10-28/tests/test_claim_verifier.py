"""Contract tests for snapshot-bound claims and one controlled repair."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from cloud.claim_audit import audit_claims
from cloud.rag_agent import ReActAgent
from common.contracts import RecommendationPayload
from common.evidence import EvidenceSnapshot


UNITS = {"temperature": "degC", "soc": "%", "internal_resistance": "ohm", "capacity": "Ah"}


def make_window():
    return [{
        "timestamp": f"2026-09-28T00:00:{i:02d}+00:00",
        "irradiance": 0.0, "temperature": 53.1 + i / 10, "voltage": 48.0,
        "current": 20.0, "power": 960.0, "soc": 70.0 - i / 10,
        "internal_resistance": 0.082, "capacity": 92.0,
    } for i in range(50)]


def make_alert():
    window = make_window()
    return {
        "event_id": "xu-controlled-repair-001", "timestamp": window[-1]["timestamp"],
        "system_id": "bess-01", "system_type": "BESS",
        "fault_class": "BESS_ThermalAnomaly", "severity": "critical", "confidence": 0.91,
        "sensor_window": window, "sensor_snapshot": {k: window[-1][k] for k in window[-1] if k != "timestamp"},
        "sensor_units": {"irradiance": "W/m2", "temperature": "degC", "voltage": "V", "current": "A", "power": "W", **UNITS},
    }


def response(value=58.0, evidence_id="sensor_window:0001"):
    return {
        "recommended_action": "Reduce load and inspect the cooling system immediately.",
        "urgency": "immediate", "reasoning_trace": ["Temperature is elevated."],
        "knowledge_sources": [], "confidence": "high",
        "atomic_claims": [{
            "claim_id": "claim-01", "claim_type": "observation",
            "text": f"The final temperature is {value} degC.",
            "evidence_ids": [evidence_id],
            "quoted_values": [{"evidence_id": "sensor_window:0001", "feature": "temperature", "step_index": 49, "value": value, "unit": "degC"}],
        }],
    }


class FakeTools:
    def record_alert(self, alert): return True
    def retrieve_knowledge(self, query, top_k=3, **kwargs): return []
    def get_system_history(self, system_id, window_hours=24): return []
    def estimate_rul(self, system_id, fault_class): return {}
    def escalate(self, system_id, reason): return {"status": "logged"}


class SequencedAgent(ReActAgent):
    def __init__(self, responses, log_path):
        super().__init__(use_local_llm=False, tools=FakeTools(), experiment_log_path=str(log_path))
        self.responses = list(responses)
        self.calls = 0
        self.use_local_llm = True
        self.llm_disabled = False
        self.provider = "controlled-test"
        self.model_name = "fixed-output-v1"

    def _call_llm(self, prompt, timeout=None):
        self.calls += 1
        return self.responses.pop(0)


class ClaimVerifierTests(unittest.TestCase):
    def test_wrong_value_and_unknown_id_are_rejected(self):
        alert = make_alert()
        snapshot = EvidenceSnapshot.from_parts(event_id=alert["event_id"], sensor_window=alert["sensor_window"], edge_prediction=alert, alert_history=[], retrieved_passages=[])
        result = audit_claims(RecommendationPayload.model_validate(response(85.0, "invented:9999")), snapshot)
        codes = {v.code for v in result.violations}
        self.assertIn("invalid_evidence_id", codes)
        self.assertIn("quoted_value_mismatch", codes)

    def test_one_repair_is_logged_and_metrics_are_computed(self):
        with tempfile.TemporaryDirectory() as directory:
            log_path = Path(directory) / "runs.jsonl"
            agent = SequencedAgent([response(85.0), response(58.0)], log_path)
            result = agent.process_alert(make_alert())
            self.assertEqual(agent.calls, 2)
            self.assertTrue(result["claim_audit"]["valid"])
            self.assertTrue(result["claim_audit"]["repair_succeeded"])
            self.assertEqual(result["claim_audit"]["citation_precision"], 1.0)
            self.assertEqual(result["claim_audit"]["supported_claim_rate"], 1.0)
            self.assertTrue(result["claim_audit"]["missing_evidence_refusal"])
            record = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertEqual(record["initial_raw"]["atomic_claims"][0]["quoted_values"][0]["value"], 85.0)
            self.assertEqual(record["repaired_raw"]["atomic_claims"][0]["quoted_values"][0]["value"], 58.0)

    def test_failed_repair_never_triggers_a_third_provider_call(self):
        with tempfile.TemporaryDirectory() as directory:
            invalid = response(85.0)
            agent = SequencedAgent([invalid, invalid], Path(directory) / "runs.jsonl")
            result = agent.process_alert(make_alert())
            self.assertEqual(agent.calls, 2)
            self.assertEqual(result["llm_backend"], "fallback")
            self.assertTrue(result["claim_audit"]["repair_attempted"])
            self.assertFalse(result["claim_audit"]["repair_succeeded"])


if __name__ == "__main__":
    unittest.main()
