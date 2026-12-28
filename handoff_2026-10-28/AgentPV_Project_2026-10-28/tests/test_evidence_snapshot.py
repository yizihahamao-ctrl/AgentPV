"""Tests for immutable, reproducible AgentPV evidence snapshots."""
from dataclasses import FrozenInstanceError
import unittest

from common.evidence import EvidenceSnapshot


class EvidenceSnapshotTests(unittest.TestCase):
    def _parts(self):
        sensor_window = [
            {
                "timestamp": f"2026-09-28T00:00:{step:02d}+00:00",
                "irradiance": 0.0,
                "temperature": 25.0 + step / 10,
                "voltage": 48.0,
                "current": 4.0,
                "power": 192.0,
                "soc": 80.0 - step / 5,
                "internal_resistance": 0.05,
                "capacity": 100.0,
            }
            for step in range(50)
        ]
        edge = {
            "event_id": "evt_test",
            "fault_class": "BESS_ThermalAnomaly",
            "confidence": 0.95,
        }
        history = [{"event_id": "evt_previous", "severity": "warning"}]
        knowledge = [
            {
                "id": "kb-thermal-1",
                "title": "Thermal anomaly guidance",
                "content": "Rising temperature under load requires inspection.",
                "retrieval_score": 0.8,
            }
        ]
        return sensor_window, edge, history, knowledge

    def test_snapshot_hash_is_stable_and_inputs_are_copied(self):
        sensor_window, edge, history, knowledge = self._parts()
        first = EvidenceSnapshot.from_parts(
            event_id="evt_test",
            sensor_window=sensor_window,
            edge_prediction=edge,
            alert_history=history,
            retrieved_passages=knowledge,
            created_at="2026-09-28T00:00:00+00:00",
        )
        second = EvidenceSnapshot.from_parts(
            event_id="evt_test",
            sensor_window=sensor_window,
            edge_prediction=edge,
            alert_history=history,
            retrieved_passages=knowledge,
            created_at="2026-09-29T00:00:00+00:00",
        )
        self.assertEqual(first.snapshot_hash, second.snapshot_hash)
        sensor_window[0]["temperature"] = 999.0
        stored = first.to_dict()["items"][0]["payload"]["steps"][0]
        self.assertNotEqual(stored["temperature"], 999.0)
        with self.assertRaises(FrozenInstanceError):
            first.event_id = "changed"

    def test_missing_retrieval_is_visible_but_not_allowed(self):
        sensor_window, edge, history, _ = self._parts()
        snapshot = EvidenceSnapshot.from_parts(
            event_id="evt_missing",
            sensor_window=sensor_window,
            edge_prediction=edge,
            alert_history=history,
            retrieved_passages=[],
        )
        statuses = {
            item.evidence_id: item.status for item in snapshot.items
        }
        self.assertEqual(statuses["retrieval:missing"], "missing")
        self.assertNotIn("retrieval:missing", snapshot.allowed_evidence_ids)

    def test_distractor_is_labeled_but_not_citable(self):
        sensor_window, edge, history, knowledge = self._parts()
        knowledge[0]["is_distractor"] = True
        snapshot = EvidenceSnapshot.from_parts(
            event_id="evt_distractor",
            sensor_window=sensor_window,
            edge_prediction=edge,
            alert_history=history,
            retrieved_passages=knowledge,
        )
        item = next(item for item in snapshot.items if item.kind == "retrieved_passage")
        self.assertEqual(item.status, "distractor")
        self.assertNotIn(item.evidence_id, snapshot.allowed_evidence_ids)

    def test_frozen_snapshot_loader_rejects_tampering(self):
        sensor_window, edge, history, knowledge = self._parts()
        snapshot = EvidenceSnapshot.from_parts(
            event_id="evt_loader", sensor_window=sensor_window,
            edge_prediction=edge, alert_history=history,
            retrieved_passages=knowledge,
        )
        saved = snapshot.to_dict()
        self.assertEqual(EvidenceSnapshot.from_dict(saved).snapshot_hash, snapshot.snapshot_hash)
        saved["items"][0]["payload"]["steps"][49]["temperature"] = 999.0
        with self.assertRaises(ValueError):
            EvidenceSnapshot.from_dict(saved)


if __name__ == "__main__":
    unittest.main()

