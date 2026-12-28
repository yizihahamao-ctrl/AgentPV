"""Unit tests for stable AgentPV domain contracts."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common.constants import (  # noqa: E402
    BESS_FAULTS,
    CLASS_MAPPING,
    CLASS_NAME_TO_ID,
    FEATURE_COLUMNS,
    PV_FAULTS,
    WINDOW_SIZE,
)
from common.severity import get_severity_from_prediction  # noqa: E402


class CoreContractTests(unittest.TestCase):
    def test_fault_taxonomy_is_consistent(self) -> None:
        self.assertEqual(len(CLASS_MAPPING), 12)
        self.assertEqual(len(CLASS_NAME_TO_ID), 12)
        self.assertEqual(len(PV_FAULTS), 7)
        self.assertEqual(len(BESS_FAULTS), 5)
        self.assertEqual(CLASS_NAME_TO_ID["PV_Soiling"], 2)
        self.assertEqual(CLASS_NAME_TO_ID["BESS_ThermalAnomaly"], 10)

    def test_input_window_contract_is_stable(self) -> None:
        self.assertEqual(WINDOW_SIZE, 50)
        self.assertEqual(
            FEATURE_COLUMNS,
            [
                "irradiance",
                "temperature",
                "voltage",
                "current",
                "power",
                "soc",
                "internal_resistance",
                "capacity",
            ],
        )

    def test_severity_policy(self) -> None:
        self.assertEqual(get_severity_from_prediction(0, 1.0), "monitor")
        self.assertEqual(get_severity_from_prediction(2, 0.9), "warning")
        self.assertEqual(get_severity_from_prediction(10, 0.9), "critical")
        self.assertEqual(get_severity_from_prediction(10, 0.1), "monitor")

    def test_knowledge_base_has_retrievable_documents(self) -> None:
        kb_path = ROOT / "cloud" / "knowledge_base" / "documents.json"
        with open(kb_path, "r", encoding="utf-8") as file:
            documents = json.load(file)["documents"]

        self.assertGreaterEqual(len(documents), 40)
        self.assertTrue(all(doc.get("title") for doc in documents))
        self.assertTrue(all(doc.get("source") for doc in documents))


if __name__ == "__main__":
    unittest.main()
