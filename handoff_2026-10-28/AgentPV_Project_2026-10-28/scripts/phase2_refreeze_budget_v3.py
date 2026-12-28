"""Create a new immutable budget/fixture version after the 700-token truncation.

Only the generation budget changes. The source episodes, sensor windows,
retrieval decisions, EvidenceSnapshot bytes and snapshot hashes stay fixed.
The aborted v2 provider records remain untouched for audit.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.phase2_freeze_fixtures import BUDGET, FROZEN, canonical, digest, verify  # noqa: E402

OLD_FROZEN = ROOT / "data" / "phase2_frozen_2026-10-19"
OLD_BUDGET = ROOT / "research" / "phase2_generation_budget_2026-10-19.json"


def main() -> dict:
    if FROZEN.exists() or BUDGET.exists():
        raise FileExistsError("v3 already exists; verify instead of regenerating it")
    old_check = verify(OLD_FROZEN, OLD_BUDGET)
    if not old_check["passed"]:
        raise RuntimeError(f"Prior fixture version does not verify: {old_check['errors']}")
    old_budget = json.loads(OLD_BUDGET.read_text(encoding="utf-8"))
    if old_budget["output_token_cap"] != 700:
        raise RuntimeError("Unexpected prior output cap")
    new_budget = dict(old_budget)
    new_budget["protocol_id"] = "agentpv-p2-pilot-2026-10-19-v3"
    new_budget["protocol_status"] = "fixed_restart_after_aborted_output_cap_shakedown"
    new_budget["output_token_cap"] = 2048
    new_budget["amendment"] = {
        "prior_protocol_id": old_budget["protocol_id"],
        "changed_field": "output_token_cap",
        "prior_value": 700,
        "new_value": 2048,
        "reason": "Initial live DeepSeek responses hit finish_reason=length in both first and repair outputs, leaving incomplete JSON. Seven initial records were preserved and the run was stopped before model comparison.",
        "scope": "Budget-only prospective restart. No retrieval, case, window, EvidenceSnapshot, model tag, temperature, context, timeout, or repair-policy change.",
        "prior_output_directory": "reports/phase2/formal_pilot_2026-10-19/cloud",
    }
    new_budget["provider_availability_at_protocol_lock"] = (
        "DeepSeek /models authenticated and deepseek-flash available; Ollama models pending."
    )
    BUDGET.write_bytes((json.dumps(new_budget, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    budget_bytes = BUDGET.read_bytes()
    old_manifest = json.loads((OLD_FROZEN / "manifest.json").read_text(encoding="utf-8"))
    FROZEN.mkdir(parents=True)
    entries = []
    for old_entry in old_manifest["fixtures"]:
        fixture = json.loads((OLD_FROZEN / old_entry["file"]).read_text(encoding="utf-8"))
        fixture["generation_budget"] = new_budget
        fixture["generation_budget_sha256"] = digest(budget_bytes)
        new_bytes = canonical(fixture)
        path = FROZEN / old_entry["file"]
        path.write_bytes(new_bytes)
        entry = dict(old_entry)
        entry["prior_fixture_sha256"] = old_entry["fixture_sha256"]
        entry["fixture_sha256"] = digest(new_bytes)
        entries.append(entry)
    manifest = {key: value for key, value in old_manifest.items() if key != "manifest_hash"}
    manifest["fixtures"] = entries
    manifest["generation_budget_sha256"] = digest(budget_bytes)
    manifest["frozen_at_utc"] = datetime.now(timezone.utc).isoformat()
    manifest["supersedes_manifest_hash"] = old_manifest["manifest_hash"]
    manifest["amendment"] = "Output-token cap only, 700 to 2048; all EvidenceSnapshot hashes preserved."
    manifest["manifest_hash"] = digest(canonical(manifest))
    (FROZEN / "manifest.json").write_bytes(canonical(manifest))
    result = verify()
    if not result["passed"]:
        raise RuntimeError(result["errors"])
    if any(a["snapshot_sha256"] != b["snapshot_sha256"]
           for a, b in zip(old_manifest["fixtures"], entries)):
        raise RuntimeError("EvidenceSnapshot hash changed during budget refreeze")
    for path in FROZEN.glob("*.json"):
        path.chmod(stat.S_IREAD)
    BUDGET.chmod(stat.S_IREAD)
    return {**result, "prior_manifest_hash": old_manifest["manifest_hash"],
            "snapshot_hashes_unchanged": True}


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
