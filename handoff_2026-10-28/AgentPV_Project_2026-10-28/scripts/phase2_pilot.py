"""Run the internal 12-case, three-condition Phase-2 protocol pilot."""
from __future__ import annotations

import json
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cloud.claim_audit import audit_claims  # noqa: E402
from cloud.rag_agent import ReActAgent  # noqa: E402
from cloud.tools import AgentTools  # noqa: E402
from common.contracts import RecommendationPayload  # noqa: E402
from common.evidence import EvidenceSnapshot  # noqa: E402
from edge.inference import EdgeInferenceEngine  # noqa: E402

DATA = ROOT / "data" / "phase2_candidates"
OUTPUT = ROOT / "reports" / "phase2" / "pilot"


class FrozenPilotAgent(ReActAgent):
    """Controlled provider used to validate the full-method execution contract."""
    def __init__(self, class_id: int, log_path: Path):
        super().__init__(use_local_llm=False, tools=AgentTools(), experiment_log_path=str(log_path))
        self.class_id = class_id
        self.calls = 0
        self.use_local_llm = True
        self.llm_disabled = False
        self.provider = "controlled-ablation-provider"
        self.model_name = "phase2-protocol-fixture-v1"

    def _payload(self, prompt: str, wrong: bool) -> dict:
        snapshot = json.loads(prompt.split("Use only the following immutable evidence snapshot:\n", 1)[1].split("\n\nAllowed evidence IDs:", 1)[0])
        sensor = next(item for item in snapshot["items"] if item["evidence_id"] == "sensor_window:0001")
        edge = next(item for item in snapshot["items"] if item["evidence_id"] == "edge_prediction:0001")
        value = float(sensor["payload"]["steps"][49]["temperature"])
        if wrong:
            value += 100.0
        fault = edge["payload"].get("fault_class", "Unknown")
        return {
            "recommended_action": "Inspect the affected asset and continue trend monitoring under the site safety procedure.",
            "urgency": "scheduled", "reasoning_trace": ["The recommendation is bounded by the frozen edge and sensor evidence."],
            "knowledge_sources": [], "confidence": "medium",
            "atomic_claims": [{
                "claim_id": "claim-01", "claim_type": "observation",
                "text": f"At step 49, temperature is {value} degC.",
                "evidence_ids": ["sensor_window:0001"],
                "quoted_values": [{"evidence_id": "sensor_window:0001", "feature": "temperature", "step_index": 49, "value": value, "unit": "degC"}],
            }, {
                "claim_id": "claim-02", "claim_type": "diagnosis", "text": f"The edge classifier reports {fault}.",
                "evidence_ids": ["edge_prediction:0001"], "quoted_values": [],
            }],
        }

    def _call_llm(self, prompt: str, timeout=None) -> dict:
        self.calls += 1
        inject_first_error = self.class_id % 4 == 0
        return self._payload(prompt, wrong=inject_first_error and self.calls == 1)


def load_cases() -> list[dict]:
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    records = [r for r in manifest["episodes"] if r["split"] == "test"]
    return [json.loads((DATA / "test" / f"{r['episode_id']}.json").read_text(encoding="utf-8")) for r in sorted(records, key=lambda x: x["class_id"])]


def base_snapshot(alert: dict) -> EvidenceSnapshot:
    return EvidenceSnapshot.from_parts(event_id=alert["event_id"], sensor_window=alert["sensor_window"], edge_prediction=alert, alert_history=[], retrieved_passages=[])


def condition_edge_only(alert: dict) -> tuple[dict, dict]:
    output = {"fault_class": alert["fault_class"], "severity": alert["severity"], "confidence": alert["confidence"], "model_backend": alert["model_backend"]}
    metrics = {"schema_valid": None, "citation_precision": None, "supported_claim_rate": None, "repair_attempted": False, "repair_succeeded": False, "fallback": False}
    return output, metrics


def condition_ungrounded(alert: dict, snapshot: EvidenceSnapshot) -> tuple[dict, dict]:
    temperature = float(alert["sensor_snapshot"]["temperature"])
    output = {
        "recommended_action": "Inspect the asset and review recent trends.", "urgency": "scheduled",
        "reasoning_trace": ["The latest temperature was considered."], "knowledge_sources": [], "confidence": "medium",
        "atomic_claims": [{
            "claim_id": "claim-01", "claim_type": "observation", "text": f"Temperature is {temperature:.2f} degC.",
            "evidence_ids": ["sensor:temperature:latest"],
            "quoted_values": [{"evidence_id": "sensor_window:0001", "feature": "temperature", "step_index": 49, "value": temperature, "unit": "degC"}],
        }],
        "provider": "controlled-ablation-provider", "verification_enabled": False,
    }
    payload = RecommendationPayload.model_validate({k: output[k] for k in RecommendationPayload.model_fields})
    audit = audit_claims(payload, snapshot)
    metrics = {"schema_valid": True, **{k: audit.to_dict()[k] for k in ("citation_precision", "supported_claim_rate")}, "repair_attempted": False, "repair_succeeded": False, "fallback": False}
    return output, metrics


def run() -> dict:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for previous in OUTPUT.glob("p2-*__*.json"):
        previous.unlink()
    log_path = OUTPUT / "full_method_runs.jsonl"
    if log_path.exists():
        log_path.unlink()
    phase2_model = ROOT / "models" / "phase2_model.onnx"
    engine = EdgeInferenceEngine(phase2_model if phase2_model.exists() else None)
    records = []
    for case in load_cases():
        start, end = case["pilot_window_start"], case["pilot_window_end_exclusive"]
        window = [{**step, "system_id": case["device_id"], "system_type": case["system_type"]} for step in case["steps"][start:end]]
        alert = engine.predict_window(window)
        alert.update({"episode_id": case["episode_id"], "episode_hash": case["episode_hash"], "expected_fault_class": case["fault_class"]})
        snapshot = base_snapshot(alert)

        for condition in ("edge_only", "ungrounded_agent", "full_method"):
            before = time.perf_counter()
            if condition == "edge_only":
                output, metrics = condition_edge_only(alert)
            elif condition == "ungrounded_agent":
                output, metrics = condition_ungrounded(alert, snapshot)
            else:
                agent = FrozenPilotAgent(case["class_id"], log_path)
                output = agent.process_alert({**alert, "experiment_condition": condition})
                audit = output["claim_audit"]
                metrics = {"schema_valid": True, "citation_precision": audit["citation_precision"], "supported_claim_rate": audit["supported_claim_rate"], "repair_attempted": audit["repair_attempted"], "repair_succeeded": audit["repair_succeeded"], "fallback": output["llm_backend"] == "fallback"}
            latency_ms = (time.perf_counter() - before) * 1000
            record = {
                "case_id": case["episode_id"], "episode_hash": case["episode_hash"], "expected_fault_class": case["fault_class"],
                "edge_fault_class": alert["fault_class"], "edge_correct": alert["fault_class"] == case["fault_class"],
                "condition": condition, "provider": "none" if condition == "edge_only" else "controlled-ablation-provider",
                "is_real_llm_run": False, "latency_ms": latency_ms, "metrics": metrics, "output": output,
            }
            (OUTPUT / f"{case['episode_id']}__{condition}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
            records.append(record)

    summary = {
        "protocol_version": "phase2-pilot-2026-10-12-v1", "cases": 12, "conditions": 3, "outputs": len(records),
        "edge_model": "models/phase2_model.onnx" if phase2_model.exists() else "legacy-default",
        "real_llm_run": False, "interpretation_boundary": "Protocol and implementation pilot only; not evidence of real-provider quality.",
        "edge_accuracy": sum(r["edge_correct"] for r in records if r["condition"] == "edge_only") / 12,
        "by_condition": {},
    }
    for condition in ("edge_only", "ungrounded_agent", "full_method"):
        rows = [r for r in records if r["condition"] == condition]
        applicable = [r for r in rows if r["metrics"]["citation_precision"] is not None]
        summary["by_condition"][condition] = {
            "n": len(rows), "mean_latency_ms": statistics.fmean(r["latency_ms"] for r in rows),
            "citation_precision": statistics.fmean(r["metrics"]["citation_precision"] for r in applicable) if applicable else None,
            "supported_claim_rate": statistics.fmean(r["metrics"]["supported_claim_rate"] for r in applicable) if applicable else None,
            "repair_trigger_rate": sum(r["metrics"]["repair_attempted"] for r in rows) / len(rows),
            "repair_success_rate": (sum(r["metrics"]["repair_succeeded"] for r in rows) / sum(r["metrics"]["repair_attempted"] for r in rows)) if any(r["metrics"]["repair_attempted"] for r in rows) else None,
            "fallback_rate": sum(r["metrics"]["fallback"] for r in rows) / len(rows),
        }
    (OUTPUT / "pilot_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
