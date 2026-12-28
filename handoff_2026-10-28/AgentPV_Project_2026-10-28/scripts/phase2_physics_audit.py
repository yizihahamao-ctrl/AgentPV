"""Run deterministic sanity checks on the Phase-2 synthetic episodes."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data" / "phase2_candidates"


def run() -> dict:
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    failures, warnings = [], []
    for item in manifest["episodes"]:
        episode = json.loads((DATA / item["split"] / f"{item['episode_id']}.json").read_text(encoding="utf-8"))
        rows = episode["steps"]
        for index, row in enumerate(rows):
            values = np.asarray([row[k] for k in manifest["feature_order"]], dtype=float)
            if not np.isfinite(values).all(): failures.append(f"{item['episode_id']}: nonfinite step {index}")
            if abs(row["power"] - row["voltage"] * row["current"]) > max(1.0, abs(row["power"]) * 1e-6):
                failures.append(f"{item['episode_id']}: power mismatch step {index}")
        late = rows[-20:]; early = rows[20:40]; name = item["fault_class"]
        if name == "BESS_ThermalAnomaly" and np.mean([r["temperature"] for r in late]) <= np.mean([r["temperature"] for r in early]) + 15:
            failures.append(f"{item['episode_id']}: thermal progression too weak")
        if name == "BESS_ResistanceIncrease" and np.mean([r["internal_resistance"] for r in late]) <= np.mean([r["internal_resistance"] for r in early]) * 1.8:
            failures.append(f"{item['episode_id']}: resistance progression too weak")
        if name == "BESS_CapacityFade" and np.mean([r["capacity"] for r in late]) >= np.mean([r["capacity"] for r in early]) * 0.8:
            failures.append(f"{item['episode_id']}: capacity fade too weak")
        if episode["system_type"] == "PV" and min(r["irradiance"] for r in rows) < -35:
            warnings.append(f"{item['episode_id']}: small negative irradiance noise")
    report = {"passed": not failures, "episodes_checked": len(manifest["episodes"]), "failures": failures, "warnings": warnings,
              "scope": "Algebraic and directional sanity checks only; domain-expert review is still required."}
    out = ROOT / "reports" / "phase2" / "physics_audit.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    result = run(); print(json.dumps(result, indent=2)); raise SystemExit(0 if result["passed"] else 1)

