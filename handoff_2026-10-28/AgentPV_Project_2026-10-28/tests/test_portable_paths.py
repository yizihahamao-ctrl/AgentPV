"""Tests for portable project-relative experiment artifact paths."""
from pathlib import Path
import hashlib
import json
import shutil
import tempfile
import unittest

from cloud.rag_agent import PROJECT_ROOT, _portable_path, _project_path


class PortablePathTests(unittest.TestCase):
    def test_project_artifact_is_stored_as_relative_posix_path(self):
        artifact = PROJECT_ROOT / "reports" / "phase1" / "evidence_snapshots" / "evt.json"
        self.assertEqual(
            _portable_path(artifact),
            "reports/phase1/evidence_snapshots/evt.json",
        )

    def test_relative_artifact_resolves_under_project_root(self):
        self.assertEqual(
            _project_path("reports/phase1/evidence_snapshots").parent.parent,
            PROJECT_ROOT / "reports",
        )

    def test_external_absolute_artifact_path_is_rejected(self):
        outside = Path(PROJECT_ROOT.anchor) / "outside-agentpv" / "evt.json"
        with self.assertRaises(ValueError):
            _project_path(outside)

    def test_record_and_snapshot_remain_verifiable_after_relocation(self):
        record_path = PROJECT_ROOT / "reports/phase1/xu_claim_verifier/final_response.json"
        record = json.loads(record_path.read_text(encoding="utf-8"))
        relative_snapshot = Path(record["evidence_snapshot_path"])
        self.assertFalse(relative_snapshot.is_absolute())
        self.assertNotIn(":", str(relative_snapshot))
        with tempfile.TemporaryDirectory() as tmp:
            relocated_root = Path(tmp) / "moved-project"
            destination = relocated_root / relative_snapshot
            destination.parent.mkdir(parents=True)
            shutil.copy2(PROJECT_ROOT / relative_snapshot, destination)
            snapshot = json.loads(destination.read_text(encoding="utf-8"))
            payload = {key: snapshot[key] for key in ("schema_version", "event_id", "items")}
            canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            actual_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            self.assertEqual(actual_hash, record["evidence_snapshot_hash"])
            self.assertEqual(actual_hash, snapshot["snapshot_hash"])


if __name__ == "__main__":
    unittest.main()
