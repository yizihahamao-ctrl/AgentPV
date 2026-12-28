"""Independently check memo-aligned pilot episodes before fixture freezing."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data.generate_phase2_design_v2 import ONSETS, PREEXISTING, NORMAL, RECOVERIES  # noqa: E402

DATA = ROOT / "data" / "phase2_design_v2"
OUT = ROOT / "reports" / "phase2" / "design_v2_audit.json"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def run() -> dict:
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    errors = []
    cases = []
    group_ids = {split: set() for split in ("train", "val", "test")}
    hashes = {split: set() for split in group_ids}
    for entry in manifest["episodes"]:
        name = entry["episode_id"]
        episode = json.loads((DATA / entry["split"] / f"{name}.json").read_text(encoding="utf-8"))
        reported_hash = episode.pop("episode_hash")
        actual_hash = hashlib.sha256(canonical(episode)).hexdigest()
        episode["episode_hash"] = reported_hash
        if actual_hash != reported_hash or actual_hash != entry["episode_hash"]:
            errors.append(f"{name}: episode hash mismatch")
        group_ids[entry["split"]].add(episode["device_id"])
        hashes[entry["split"]].add(reported_hash)
        class_id = entry["class_id"]
        onset = ONSETS.get(class_id)
        expected_start = onset - 10 if onset is not None else 45
        if episode["fault_onset_step"] != onset:
            errors.append(f"{name}: wrong onset")
        if (episode["pilot_window_start"], episode["pilot_window_end_exclusive"]) != (expected_start, expected_start + 50):
            errors.append(f"{name}: wrong pilot window")
        if episode["preexisting_fault"] != (class_id in PREEXISTING):
            errors.append(f"{name}: wrong pre-existing flag")
        if class_id in NORMAL and onset is not None:
            errors.append(f"{name}: normal case has onset")
        if episode["recovery_duration_steps"] != RECOVERIES.get(class_id):
            errors.append(f"{name}: wrong recovery duration")
        if episode["recovery_in_primary_pilot"]:
            errors.append(f"{name}: recovery incorrectly included in primary pilot")
        rows = episode["steps"]
        if len(rows) != 140 or [row["step"] for row in rows] != list(range(140)):
            errors.append(f"{name}: incomplete or unordered steps")
        for t, row in enumerate(rows):
            numeric = np.array([row[feature] for feature in manifest["feature_order"]], dtype=float)
            if not np.isfinite(numeric).all():
                errors.append(f"{name}: nonfinite step {t}")
                break
            expected_power = row["voltage"] * row["current"]
            if class_id != 5 and abs(row["power"] - expected_power) > max(1, abs(expected_power) * 1e-6):
                errors.append(f"{name}: power mismatch step {t}")
                break
            if class_id == 5 and abs(expected_power) > 1:
                ratio = row["power"] / expected_power
                if not 0.27 <= ratio <= 1.000001:
                    errors.append(f"{name}: inverter AC/DC power ratio step {t}")
                    break
        if class_id == 8 and not 72 <= float(np.mean([r["capacity"] for r in rows[45:95]])) <= 85:
            errors.append(f"{name}: pre-existing capacity fade outside design")
        if class_id == 9 and not np.mean([r["internal_resistance"] for r in rows[70:80]]) > 1.6 * np.mean([r["internal_resistance"] for r in rows[10:20]]):
            errors.append(f"{name}: resistance increase too weak")
        if class_id == 10:
            if not np.mean([r["temperature"] for r in rows[60:65]]) > 8 + np.mean([r["temperature"] for r in rows[10:15]]):
                errors.append(f"{name}: thermal rise too weak")
            if not np.mean([r["temperature"] for r in rows[125:130]]) < np.mean([r["temperature"] for r in rows[75:80]]) - 8:
                errors.append(f"{name}: cooling recovery missing")
        if entry["split"] == "test":
            cases.append({"case_id": name, "class_id": class_id, "fault_class": entry["fault_class"],
                          "onset": onset, "window_start": expected_start,
                          "window_end_inclusive": expected_start + 49,
                          "recovery_start": episode["recovery_start_step"],
                          "episode_hash": reported_hash})
    for left, right in (("train", "val"), ("train", "test"), ("val", "test")):
        if group_ids[left] & group_ids[right] or hashes[left] & hashes[right]:
            errors.append(f"{left}/{right}: split overlap")
    report = {"passed": not errors, "episode_count": len(manifest["episodes"]),
              "test_case_count": len(cases), "design_reference": manifest["source_design"],
              "errors": errors, "test_cases": sorted(cases, key=lambda case: case["class_id"]),
              "scope": "Deterministic design, hash, split, and numeric checks; domain-expert review is still needed."}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    result = run()
    print(json.dumps({k: v for k, v in result.items() if k != "test_cases"}, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
