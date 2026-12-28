"""Run the Phase-1 BESS case with one deliberate claim failure and repair."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cloud.rag_agent import ReActAgent  # noqa: E402
from cloud.tools import AgentTools  # noqa: E402
from common.constants import CLASS_NAME_TO_ID  # noqa: E402
from edge.inference import EdgeInferenceEngine  # noqa: E402


class ControlledRepairAgent(ReActAgent):
    def __init__(self, correct_temperature: float, log_path: Path):
        super().__init__(use_local_llm=False, tools=AgentTools(), experiment_log_path=str(log_path))
        self.correct_temperature = correct_temperature
        self.calls = 0
        self.use_local_llm = True
        self.llm_disabled = False
        self.provider = "controlled-test-provider"
        self.model_name = "fixed-output-v1"

    def _response(self, temperature: float) -> dict:
        return {
            "recommended_action": "Reduce load and inspect the BESS cooling path immediately.",
            "urgency": "immediate", "reasoning_trace": ["The final-window temperature is elevated."],
            "knowledge_sources": [], "confidence": "high",
            "atomic_claims": [{
                "claim_id": "claim-01", "claim_type": "observation",
                "text": f"At step 49, temperature is {temperature} degC.",
                "evidence_ids": ["sensor_window:0001"],
                "quoted_values": [{"evidence_id": "sensor_window:0001", "feature": "temperature", "step_index": 49, "value": temperature, "unit": "degC"}],
            }, {
                "claim_id": "claim-02", "claim_type": "recommendation",
                "text": "Reduce load and inspect the BESS cooling path immediately.",
                "evidence_ids": ["edge_prediction:0001"], "quoted_values": [],
            }],
        }

    def _call_llm(self, prompt: str, timeout=None) -> dict:
        self.calls += 1
        return self._response(999.0 if self.calls == 1 else self.correct_temperature)


def main() -> int:
    processed = ROOT / "data" / "processed"
    x_test = np.load(processed / "X_test.npy")
    y_test = np.load(processed / "y_test.npy")
    metadata = json.loads((processed / "metadata.json").read_text(encoding="utf-8"))
    index = int(np.where(y_test == CLASS_NAME_TO_ID["BESS_ThermalAnomaly"])[0][0])
    start = datetime(2026, 9, 28, tzinfo=timezone.utc)
    rows = []
    for step, values in enumerate(x_test[index]):
        row = dict(zip(metadata["feature_cols"], map(float, values)))
        row.update({"timestamp": (start + timedelta(seconds=step)).isoformat(), "system_id": "bess_xu_phase1", "system_type": "BESS"})
        rows.append(row)

    alert = EdgeInferenceEngine().predict_window(rows)
    out_dir = ROOT / "reports" / "phase1" / "xu_claim_verifier"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "experiment.jsonl"
    if log_path.exists():
        log_path.unlink()
    agent = ControlledRepairAgent(float(rows[-1]["temperature"]), log_path)
    result = agent.process_alert(alert)
    (out_dir / "input_alert.json").write_text(json.dumps(alert, indent=2), encoding="utf-8")
    (out_dir / "final_response.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    summary = {
        "case": "BESS_ThermalAnomaly", "provider_calls": agent.calls,
        "snapshot_hash": result["evidence_snapshot_hash"],
        "first_value": 999.0, "repaired_value": rows[-1]["temperature"],
        "repair_attempted": result["claim_audit"]["repair_attempted"],
        "repair_succeeded": result["claim_audit"]["repair_succeeded"],
        "citation_precision": result["claim_audit"]["citation_precision"],
        "supported_claim_rate": result["claim_audit"]["supported_claim_rate"],
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

