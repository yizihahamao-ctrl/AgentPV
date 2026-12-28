"""Phase-2 dataset and pilot artifact contract tests."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

from common.constants import CLASS_MAPPING, FEATURE_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "phase2_candidates"
PILOT = ROOT / "reports" / "phase2" / "pilot"


class Phase2ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))

    def test_has_grouped_60_episode_dataset(self):
        self.assertEqual(
            self.manifest["fixture_status"],
            "candidate_pending_professor_confirmation",
        )
        self.assertEqual(len(self.manifest["episodes"]), 60)
        counts = {split: 0 for split in ("train", "val", "test")}
        for record in self.manifest["episodes"]:
            counts[record["split"]] += 1
        self.assertEqual(counts, {"train": 36, "val": 12, "test": 12})

    def test_split_identifiers_and_hashes_do_not_overlap(self):
        groups = {split: {"device": set(), "episode": set(), "hash": set()} for split in ("train", "val", "test")}
        for item in self.manifest["episodes"]:
            group = groups[item["split"]]
            group["device"].add(item["device_id"]); group["episode"].add(item["episode_id"]); group["hash"].add(item["episode_hash"])
        for left, right in (("train", "val"), ("train", "test"), ("val", "test")):
            for field in groups[left]:
                self.assertFalse(groups[left][field] & groups[right][field])

    def test_each_test_class_has_one_140_step_episode_and_50_step_window(self):
        test_records = [r for r in self.manifest["episodes"] if r["split"] == "test"]
        self.assertEqual({r["class_id"] for r in test_records}, set(CLASS_MAPPING))
        for record in test_records:
            episode = json.loads((DATA / "test" / f"{record['episode_id']}.json").read_text(encoding="utf-8"))
            self.assertEqual(len(episode["steps"]), 140)
            self.assertEqual(episode["pilot_window_end_exclusive"] - episode["pilot_window_start"], 50)
            self.assertEqual(set(FEATURE_COLUMNS), set(episode["steps"][0]) - {"timestamp", "step"})

    def test_pilot_has_36_outputs_and_explicit_non_llm_boundary(self):
        summary = json.loads((PILOT / "pilot_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["outputs"], 36)
        self.assertFalse(summary["real_llm_run"])
        self.assertAlmostEqual(summary["edge_accuracy"], 11 / 12)
        outputs = list(PILOT.glob("p2-*__*.json"))
        self.assertEqual(len(outputs), 36)


if __name__ == "__main__":
    unittest.main()

