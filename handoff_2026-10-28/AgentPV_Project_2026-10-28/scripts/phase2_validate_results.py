"""Read-only integrity check for the active Phase 2 pilot records."""
from __future__ import annotations

import json
from pathlib import Path

from phase2_formal_pilot import BACKEND_IDS, CONDITIONS, OUT, _condition_snapshot, _prompt
from phase2_freeze_fixtures import FROZEN, digest, verify


def main() -> dict:
    fixture_check = verify()
    errors = list(fixture_check["errors"])
    manifest = json.loads((FROZEN / "manifest.json").read_text(encoding="utf-8"))
    expected = set()
    for entry in manifest["fixtures"]:
        fixture_path = FROZEN / entry["file"]
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        for backend, (provider, model_id) in BACKEND_IDS.items():
            for condition in CONDITIONS:
                path = OUT / backend / f"{entry['case_id']}__{condition}.json"
                expected.add(path)
                if not path.is_file():
                    errors.append(f"missing: {path.relative_to(OUT)}")
                    continue
                record = json.loads(path.read_text(encoding="utf-8"))
                snapshot = _condition_snapshot(fixture, condition)
                checks = {
                    "case_id": entry["case_id"],
                    "condition": condition,
                    "provider": provider,
                    "model_id": model_id,
                    "fixture_sha256": entry["fixture_sha256"],
                    "frozen_snapshot_sha256": fixture["evidence_snapshot"]["snapshot_hash"],
                    "condition_snapshot_sha256": snapshot.snapshot_hash,
                    "generation_budget_sha256": fixture["generation_budget_sha256"],
                    "prompt_sha256": digest(_prompt(snapshot, condition).encode("utf-8")),
                }
                for field, value in checks.items():
                    if record.get(field) != value:
                        errors.append(f"{path.relative_to(OUT)}: {field} mismatch")
                for field in ("raw_first_output", "final_output", "latency_ms", "timeout", "fallback", "run_status"):
                    if record.get(field) is None:
                        errors.append(f"{path.relative_to(OUT)}: missing {field}")
                if record.get("repair_attempted") and record.get("raw_repair_output") is None and not record.get("timeout"):
                    errors.append(f"{path.relative_to(OUT)}: missing repair output")
    actual = set(OUT.glob("*/*__*.json"))
    for path in actual - expected:
        errors.append(f"unexpected: {path.relative_to(OUT)}")
    result = {"passed": not errors, "fixtures": len(manifest["fixtures"]),
              "expected_records": len(expected), "actual_records": len(actual),
              "manifest_hash": manifest["manifest_hash"], "errors": errors}
    return result


if __name__ == "__main__":
    report = main()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)
