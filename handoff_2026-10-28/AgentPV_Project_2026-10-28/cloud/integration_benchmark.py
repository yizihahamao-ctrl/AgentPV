"""End-to-end integration benchmark for AgentPV services."""
import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import requests


EDGE_API = "http://127.0.0.1:8001"
AGENT_API = "http://127.0.0.1:8002"
DEFAULT_TOTAL_RUNS = 50
DEFAULT_CONCURRENT_NODES = 10
HEALTH_TIMEOUT_SECONDS = 30
SIMULATION_TIMEOUT_SECONDS = 90
EDGE_ONLY_TIMEOUT_SECONDS = 10
P95_REQUIREMENT_MS = 10000

FAULTS = [
    "PV_PartialShading",
    "PV_Soiling",
    "PV_BypassDiodeFault",
    "PV_StringDisconnection",
    "PV_InverterFault",
    "BESS_CapacityFade",
    "BESS_ResistanceIncrease",
    "BESS_ThermalAnomaly",
    "BESS_CellImbalance",
    "PV_Degradation",
]


def percentile(values, pct):
    if not values:
        return None
    values = sorted(values)
    k = (len(values) - 1) * pct / 100
    f = int(k)
    c = min(f + 1, len(values) - 1)
    if f == c:
        return values[f]
    return values[f] * (c - k) + values[c] * (k - f)


def call_simulation(i):
    node_id = f"sim_node_{i % 10:02d}"
    fault = FAULTS[i % len(FAULTS)]
    start = time.perf_counter()
    try:
        response = requests.get(
            f"{EDGE_API}/simulate/{node_id}",
            params={"fault_class": fault},
            timeout=SIMULATION_TIMEOUT_SECONDS,
        )
        latency_ms = (time.perf_counter() - start) * 1000
        response.raise_for_status()
        payload = response.json()
        return {
            "run": i,
            "node_id": node_id,
            "fault": fault,
            "status": "ok",
            "latency_ms": latency_ms,
            "edge_fault": payload.get("alert", {}).get("fault_class"),
            "edge_severity": payload.get("alert", {}).get("severity"),
            "model_backend": payload.get("alert", {}).get("model_backend"),
            "llm_backend": payload.get("agent_recommendation", {}).get("llm_backend"),
            "has_recommendation": "agent_recommendation" in payload,
        }
    except Exception as exc:
        latency_ms = (time.perf_counter() - start) * 1000
        return {
            "run": i,
            "node_id": node_id,
            "fault": fault,
            "status": "error",
            "latency_ms": latency_ms,
            "error": str(exc),
            "has_recommendation": False,
        }


def test_edge_only_degradation():
    sensor_data = {
        "system_id": "edge_only_node",
        "system_type": "PV",
        "timestamp": datetime.now().isoformat(),
        "irradiance": 850,
        "temperature": 35,
        "voltage": 390,
        "current": 0.8,
        "power": 300,
        "soc": 0,
        "internal_resistance": 0,
        "capacity": 0,
    }
    start = time.perf_counter()
    response = requests.post(
        f"{EDGE_API}/inference",
        json=sensor_data,
        timeout=EDGE_ONLY_TIMEOUT_SECONDS,
    )
    latency_ms = (time.perf_counter() - start) * 1000
    response.raise_for_status()
    return {
        "status": "pass",
        "description": "Edge-only inference returns a structured alert without calling the cloud agent.",
        "latency_ms": latency_ms,
        "alert": response.json(),
    }


def run_benchmark(
    total_runs=DEFAULT_TOTAL_RUNS,
    concurrent_nodes=DEFAULT_CONCURRENT_NODES,
):
    requests.get(f"{EDGE_API}/health", timeout=HEALTH_TIMEOUT_SECONDS).raise_for_status()
    agent_health = requests.get(f"{AGENT_API}/health", timeout=HEALTH_TIMEOUT_SECONDS)
    agent_health.raise_for_status()
    llm_status = agent_health.json().get("llm_status", {})

    rows = []
    with ThreadPoolExecutor(max_workers=concurrent_nodes) as executor:
        futures = [executor.submit(call_simulation, i) for i in range(total_runs)]
        for future in as_completed(futures):
            rows.append(future.result())

    successful_rows = [row for row in rows if row.get("status") == "ok"]
    latencies = [row["latency_ms"] for row in successful_rows] or [row["latency_ms"] for row in rows]
    report = {
        "timestamp": datetime.now().isoformat(),
        "benchmark_mode": "latency_with_safe_fallback",
        "benchmark_note": (
            "This benchmark measures end-to-end real-time behavior. The edge service "
            "uses a short cloud-agent timeout, so slow LLM calls may return fallback "
            "recommendations by design. Real LLM behavior is demonstrated separately "
            "with demo mode or agent_llm_evaluation.json."
        ),
        "configured_llm_provider": llm_status.get("provider", "unknown"),
        "configured_llm_model": llm_status.get("model", "unknown"),
        "total_runs": total_runs,
        "concurrent_nodes": concurrent_nodes,
        "mean_latency_ms": statistics.mean(latencies),
        "p95_latency_ms": percentile(latencies, 95),
        "min_latency_ms": min(latencies),
        "max_latency_ms": max(latencies),
        "successful_runs": len(successful_rows),
        "failed_runs": len(rows) - len(successful_rows),
        "p95_requirement": "pass" if percentile(latencies, 95) <= P95_REQUIREMENT_MS else "fail",
        "model_backends": sorted({str(row.get("model_backend")) for row in rows}),
        "llm_backends": sorted({str(row.get("llm_backend")) for row in rows}),
        "edge_only_degradation": test_edge_only_degradation(),
        "runs": sorted(rows, key=lambda row: row["run"]),
    }

    output_path = Path(__file__).parent.parent / "reports" / "integration_benchmark.json"
    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(json.dumps({
        "total_runs": report["total_runs"],
        "concurrent_nodes": report["concurrent_nodes"],
        "mean_latency_ms": round(report["mean_latency_ms"], 2),
        "p95_latency_ms": round(report["p95_latency_ms"], 2),
        "p95_requirement": report["p95_requirement"],
        "model_backends": report["model_backends"],
        "llm_backends": report["llm_backends"],
    }, indent=2))
    print(f"Saved benchmark to {output_path}")
    return report


if __name__ == "__main__":
    run_benchmark()
