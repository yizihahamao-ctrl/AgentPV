"""Run and log one deterministic Phase-1 evidence-locking case."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cloud.rag_agent import ReActAgent  # noqa: E402
from common.constants import CLASS_NAME_TO_ID  # noqa: E402
from edge.inference import EdgeInferenceEngine  # noqa: E402


def main() -> int:
    processed = ROOT / "data" / "processed"
    x_test = np.load(processed / "X_test.npy")
    y_test = np.load(processed / "y_test.npy")
    metadata = json.loads((processed / "metadata.json").read_text(encoding="utf-8"))
    label = CLASS_NAME_TO_ID["BESS_ThermalAnomaly"]
    index = int(np.where(y_test == label)[0][0])
    start = datetime(2026, 9, 28, 0, 0, tzinfo=timezone.utc)
    rows = []
    for step, values in enumerate(x_test[index]):
        row = dict(zip(metadata["feature_cols"], map(float, values)))
        row.update(
            {
                "timestamp": (start + timedelta(seconds=step)).isoformat(),
                "system_id": "bess_phase1_manual",
                "system_type": "BESS",
            }
        )
        rows.append(row)

    engine = EdgeInferenceEngine()
    alert = engine.predict_window(rows)
    agent = ReActAgent(use_local_llm=False)
    recommendation = agent.process_alert(alert)

    output = ROOT / "reports" / "phase1" / "manual_case_bess_thermal.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "case_name": "phase1_bess_thermal_evidence_contract",
        "fixture_source": "first held-out BESS_ThermalAnomaly window",
        "expected_window_size": 50,
        "feature_order": metadata["feature_cols"],
        "alert": alert,
        "recommendation": recommendation,
    }
    output.write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps({
        "output": str(output),
        "event_id": alert["event_id"],
        "predicted_fault": alert["fault_class"],
        "window_size": alert["window_size"],
        "snapshot_features": list(alert["sensor_snapshot"]),
        "evidence_snapshot_hash": recommendation["evidence_snapshot_hash"],
        "allowed_evidence_ids": recommendation["allowed_evidence_ids"],
        "llm_backend": recommendation["llm_backend"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
