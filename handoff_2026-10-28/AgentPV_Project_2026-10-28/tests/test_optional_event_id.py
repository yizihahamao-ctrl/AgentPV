"""The public alert API allows a null event ID and must still build a snapshot."""
import unittest
from types import SimpleNamespace

from cloud.rag_agent import ReActAgent


class OptionalEventIdTests(unittest.TestCase):
    def test_null_event_id_receives_stable_fallback(self):
        tools = SimpleNamespace(
            retrieve_knowledge=lambda *args, **kwargs: [],
            get_system_history=lambda *args, **kwargs: [],
            estimate_rul=lambda *args, **kwargs: {},
            retrieval_score_threshold=0.10,
        )
        agent = ReActAgent(use_local_llm=False, tools=tools)
        alert = {
            "event_id": None,
            "timestamp": "2026-10-19T00:00:00+00:00",
            "system_id": "pv-test",
            "system_type": "PV",
            "fault_class": "PV_Soiling",
            "severity": "warning",
            "confidence": 0.8,
            "sensor_snapshot": {"irradiance": 800.0},
        }
        snapshot = agent._execute_tool_bundle(alert)["evidence_snapshot"]
        self.assertEqual(snapshot.event_id, "event-pv-test-2026-10-19T00:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
