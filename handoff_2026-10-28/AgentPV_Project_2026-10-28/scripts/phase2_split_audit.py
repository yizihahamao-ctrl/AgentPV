"""Audit Phase-2 group isolation and frozen hashes."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data" / "phase2_candidates"


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def audit() -> dict:
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    devices = {split: set() for split in ("train", "val", "test")}
    episodes = {split: set() for split in devices}
    hashes = {split: set() for split in devices}
    hash_failures = []
    for record in manifest["episodes"]:
        split = record["split"]
        devices[split].add(record["device_id"])
        episodes[split].add(record["episode_id"])
        hashes[split].add(record["episode_hash"])
        path = DATA / split / f"{record['episode_id']}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        stored_hash = payload.pop("episode_hash")
        actual_hash = hashlib.sha256(canonical(payload)).hexdigest()
        if actual_hash != stored_hash:
            hash_failures.append(record["episode_id"])
    pairs = [("train", "val"), ("train", "test"), ("val", "test")]
    overlaps = {
        f"{a}_{b}": {
            "device_ids": sorted(devices[a] & devices[b]),
            "episode_ids": sorted(episodes[a] & episodes[b]),
            "episode_hashes": sorted(hashes[a] & hashes[b]),
        } for a, b in pairs
    }
    passed = not hash_failures and all(not values for pair in overlaps.values() for values in pair.values())
    report = {
        "passed": passed, "dataset_version": manifest["dataset_version"],
        "manifest_hash": manifest["manifest_hash"], "episode_counts": {k: len(v) for k, v in episodes.items()},
        "hash_failures": hash_failures, "cross_split_overlaps": overlaps,
        "note": "This audit establishes group isolation for the Phase-2 candidate set; the candidates are not formally frozen pending professor confirmation.",
    }
    output = ROOT / "reports" / "phase2" / "split_audit.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    result = audit()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)

