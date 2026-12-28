"""Tests for dashboard view-model helpers."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dashboard.view_models import (  # noqa: E402
    alert_history_counts,
    build_incident_report,
    select_latest_alert,
    sensor_cards,
)


class DashboardViewModelTests(unittest.TestCase):
    def test_select_latest_alert_prefers_active_session_alert(self) -> None:
        history_alert = {"fault_class": "PV_Normal"}
        session_alert = {"alert": {"fault_class": "PV_Soiling"}}

        selected = select_latest_alert(session_alert, [history_alert])

        self.assertEqual(selected["fault_class"], "PV_Soiling")

    def test_select_latest_alert_falls_back_to_history(self) -> None:
        selected = select_latest_alert(None, [{"fault_class": "PV_Normal"}])

        self.assertEqual(selected["fault_class"], "PV_Normal")

    def test_sensor_cards_formats_pv_snapshot(self) -> None:
        alert = {
            "system_type": "PV",
            "sensor_snapshot": {
                "irradiance": 366.7,
                "temperature": 39.1,
                "voltage": 404.7,
                "power": 470.7,
            },
        }

        cards = sensor_cards(alert)

        self.assertIn(("Irradiance", "366.70 W/m2"), cards)
        self.assertIn(("Power", "470.70 W"), cards)

    def test_sensor_cards_formats_bess_snapshot(self) -> None:
        alert = {
            "system_type": "BESS",
            "sensor_snapshot": {
                "temperature": 58.0,
                "soc": 65.0,
                "internal_resistance": 0.1,
                "capacity": 90.0,
            },
        }

        cards = sensor_cards(alert)

        self.assertIn(("SOC", "65.00 %"), cards)
        self.assertIn(("Internal Resistance", "0.10 ohm"), cards)

    def test_alert_history_counts_are_sorted(self) -> None:
        alerts = [
            {"fault_class": "PV_Soiling"},
            {"fault_class": "PV_Normal"},
            {"fault_class": "PV_Soiling"},
        ]

        self.assertEqual(alert_history_counts(alerts), [("PV_Soiling", 2), ("PV_Normal", 1)])

    def test_incident_report_keeps_operator_evidence(self) -> None:
        alert = {"system_id": "pv_system_001", "fault_class": "PV_Soiling"}
        recommendation = {
            "recommended_action": "Inspect array.",
            "urgency": "scheduled",
            "confidence": "medium",
            "llm_backend": "deepseek:deepseek-chat",
            "reasoning_trace": ["Used sensor evidence."],
            "source_details": [{"document_title": "PV diagnostic reference"}],
        }

        report = build_incident_report(alert, recommendation, generated_at="2026-06-30T00:00:00")

        self.assertEqual(report["generated_at"], "2026-06-30T00:00:00")
        self.assertEqual(report["alert"], alert)
        self.assertEqual(report["recommendation"]["llm_backend"], "deepseek:deepseek-chat")
        self.assertEqual(report["reasoning_trace"], ["Used sensor evidence."])
        self.assertEqual(report["knowledge_sources"][0]["document_title"], "PV diagnostic reference")


if __name__ == "__main__":
    unittest.main()
