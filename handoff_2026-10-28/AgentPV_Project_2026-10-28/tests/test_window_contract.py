"""Validate the formal 50-step API contract."""
from datetime import datetime, timedelta, timezone
import unittest

from pydantic import ValidationError
from fastapi.testclient import TestClient

from edge.edge_service import SensorWindowRequest, app


def make_samples(count=50):
    start = datetime(2026, 9, 28, tzinfo=timezone.utc)
    return [
        {
            "timestamp": (start + timedelta(seconds=step)).isoformat(),
            "irradiance": 0.0,
            "temperature": 25.0 + step / 10,
            "voltage": 48.0,
            "current": 4.0,
            "power": 192.0,
            "soc": 80.0 - step / 5,
            "internal_resistance": 0.05,
            "capacity": 100.0,
        }
        for step in range(count)
    ]


class WindowContractTests(unittest.TestCase):
    def test_accepts_exact_ordered_50_step_window(self):
        request = SensorWindowRequest(
            system_id="bess_phase1",
            system_type="BESS",
            samples=make_samples(),
        )
        rows = request.to_engine_rows()
        self.assertEqual(len(rows), 50)
        self.assertEqual(rows[0]["system_id"], "bess_phase1")
        self.assertEqual(rows[0]["system_type"], "BESS")

    def test_rejects_short_window(self):
        with self.assertRaises(ValidationError):
            SensorWindowRequest(
                system_id="bess_phase1",
                system_type="BESS",
                samples=make_samples(49),
            )

    def test_rejects_unordered_timestamps(self):
        samples = make_samples()
        samples[20]["timestamp"] = samples[19]["timestamp"]
        with self.assertRaises(ValidationError):
            SensorWindowRequest(
                system_id="bess_phase1",
                system_type="BESS",
                samples=samples,
            )

    def test_window_endpoint_returns_complete_bess_evidence(self):
        client = TestClient(app)
        response = client.post(
            "/inference/window",
            json={
                "system_id": "bess_api_test",
                "system_type": "BESS",
                "samples": make_samples(),
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        alert = response.json()
        self.assertEqual(alert["window_size"], 50)
        self.assertEqual(
            set(alert["sensor_snapshot"]),
            {
                "irradiance",
                "temperature",
                "voltage",
                "current",
                "power",
                "soc",
                "internal_resistance",
                "capacity",
            },
        )
        self.assertEqual(alert["sensor_units"]["capacity"], "Ah")


if __name__ == "__main__":
    unittest.main()

