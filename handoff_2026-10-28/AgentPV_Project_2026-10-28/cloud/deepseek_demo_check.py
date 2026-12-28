"""Generate a small proof report that the configured DeepSeek LLM can answer."""
import json
import time
from datetime import datetime
from pathlib import Path

import requests


AGENT_API = "http://127.0.0.1:8002"
HEALTH_TIMEOUT_SECONDS = 20
LLM_TIMEOUT_SECONDS = 15
REQUEST_TIMEOUT_SECONDS = 25
FALLBACK_BACKENDS = {"fallback", "timeout_fallback", None}


def main():
    health = requests.get(f"{AGENT_API}/health", timeout=HEALTH_TIMEOUT_SECONDS)
    health.raise_for_status()
    llm_status = health.json().get("llm_status", {})

    alert = {
        "timestamp": datetime.now().isoformat(),
        "system_id": "deepseek_demo_pv_001",
        "system_type": "PV",
        "fault_class": "PV_Soiling",
        "severity": "warning",
        "confidence": 0.86,
        "sensor_snapshot": {
            "irradiance": 850,
            "temperature": 34,
            "voltage": 395,
            "current": 0.76,
            "power": 300,
        },
    }

    start = time.perf_counter()
    response = requests.post(
        f"{AGENT_API}/recommend",
        params={"llm_timeout": LLM_TIMEOUT_SECONDS},
        json=alert,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    latency_ms = (time.perf_counter() - start) * 1000
    response.raise_for_status()
    recommendation = response.json()

    report = {
        "timestamp": datetime.now().isoformat(),
        "purpose": "Single-scenario proof that the configured external LLM returns a real recommendation.",
        "llm_status": llm_status,
        "latency_ms": round(latency_ms, 2),
        "alert": alert,
        "llm_backend": recommendation.get("llm_backend"),
        "used_real_llm": recommendation.get("llm_backend") not in FALLBACK_BACKENDS,
        "llm_error": recommendation.get("llm_error"),
        "recommended_action": recommendation.get("recommended_action"),
        "urgency": recommendation.get("urgency"),
        "confidence": recommendation.get("confidence"),
        "knowledge_sources": recommendation.get("knowledge_sources", []),
        "reasoning_trace": recommendation.get("reasoning_trace", []),
    }

    output_path = Path(__file__).parent.parent / "reports" / "deepseek_demo_check.json"
    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(json.dumps({
        "llm_backend": report["llm_backend"],
        "used_real_llm": report["used_real_llm"],
        "latency_ms": report["latency_ms"],
        "recommended_action": report["recommended_action"],
    }, indent=2))
    print(f"Saved DeepSeek demo check to {output_path}")


if __name__ == "__main__":
    main()
