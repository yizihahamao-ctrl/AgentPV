"""FastAPI edge service for local inference, simulation, and cloud forwarding."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Dict, List, Literal, Optional
import sys
import traceback

import httpx
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator, model_validator

sys.path.append(str(Path(__file__).parent.parent))
from common.constants import (
    CLASS_NAME_TO_ID,
    DEFAULT_AGENT_TIMEOUT_SECONDS,
    DEFAULT_ALERT_HISTORY_LIMIT,
    DEFAULT_HISTORY_QUERY_LIMIT,
    FEATURE_COLUMNS,
    WINDOW_SIZE,
)
from edge.inference import get_inference_engine


app = FastAPI(title="AgentPV Edge Service", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROJECT_ROOT = Path(__file__).parent.parent
AGENT_URL = os.getenv("AGENT_URL", "http://localhost:8002")

alert_history = []


class SensorData(BaseModel):
    system_id: str
    system_type: str
    timestamp: str
    irradiance: Optional[float] = 0.0
    temperature: float
    voltage: float
    current: float
    power: Optional[float] = 0.0
    soc: Optional[float] = 0.0
    internal_resistance: Optional[float] = 0.0
    capacity: Optional[float] = 0.0


class WindowSample(BaseModel):
    """One complete time step in the formal 50 x 8 inference contract."""

    timestamp: str
    irradiance: float
    temperature: float
    voltage: float
    current: float
    power: float
    soc: float
    internal_resistance: float
    capacity: float

    @field_validator(*FEATURE_COLUMNS)
    @classmethod
    def values_must_be_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("sensor values must be finite")
        return value


class SensorWindowRequest(BaseModel):
    """A single-asset, ordered, complete 50-step window."""

    system_id: str
    system_type: Literal["PV", "BESS"]
    samples: List[WindowSample]

    @field_validator("samples")
    @classmethod
    def window_must_have_exact_length(cls, samples: List[WindowSample]):
        if len(samples) != WINDOW_SIZE:
            raise ValueError(
                f"samples must contain exactly {WINDOW_SIZE} time steps"
            )
        return samples

    @model_validator(mode="after")
    def timestamps_must_be_ordered(self):
        timestamps = []
        for sample in self.samples:
            try:
                parsed = datetime.fromisoformat(sample.timestamp.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                timestamps.append(parsed.astimezone(timezone.utc))
            except ValueError as exc:
                raise ValueError(f"invalid ISO timestamp: {sample.timestamp}") from exc
        if any(right <= left for left, right in zip(timestamps, timestamps[1:])):
            raise ValueError("sample timestamps must be strictly increasing")
        return self

    def to_engine_rows(self) -> List[Dict]:
        return [
            {
                **sample.model_dump(),
                "system_id": self.system_id,
                "system_type": self.system_type,
            }
            for sample in self.samples
        ]


class AlertResponse(BaseModel):
    alert: Dict
    agent_recommendation: Optional[Dict] = None


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "edge"}


def _trim_history():
    while len(alert_history) > DEFAULT_ALERT_HISTORY_LIMIT:
        alert_history.pop(0)


def _timeout_recommendation(alert: Dict, error: Exception) -> Dict:
    return {
        "recommended_action": "Cloud agent timed out; edge alert issued for operator review.",
        "urgency": "immediate" if alert.get("severity") == "critical" else "monitor",
        "reasoning_trace": [
            "Edge model produced a structured alert.",
            "Cloud agent did not respond within the configured latency budget.",
            "System degraded gracefully and returned the alert without blocking.",
        ],
        "knowledge_sources": [],
        "confidence": "low",
        "llm_backend": "timeout_fallback",
        "error": f"Agent service error: {error}",
    }


def _record_alert(alert: Dict) -> None:
    alert_history.append(alert)
    _trim_history()


async def _request_agent_recommendation(
    alert: Dict,
    timeout: float = DEFAULT_AGENT_TIMEOUT_SECONDS,
) -> Dict:
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{AGENT_URL}/recommend",
                json=alert,
                timeout=timeout,
            )
            if response.status_code == 200:
                return response.json()
            return {
                "error": f"Agent returned {response.status_code}",
                "detail": response.text,
            }
        except Exception as exc:
            return _timeout_recommendation(alert, exc)


def _load_demo_window(system_id: str, fault_class: str) -> List[Dict]:
    label = CLASS_NAME_TO_ID[fault_class]
    processed_dir = PROJECT_ROOT / "data" / "processed"
    with open(processed_dir / "metadata.json", "r", encoding="utf-8") as f:
        metadata = json.load(f)

    feature_cols = metadata["feature_cols"]
    x_test = np.load(processed_dir / "X_test.npy")
    y_test = np.load(processed_dir / "y_test.npy")
    matching_indices = np.where(y_test == label)[0]
    if len(matching_indices) == 0:
        raise ValueError(f"No held-out test windows available for {fault_class}")

    selection_key = f"{system_id}:{fault_class}".encode("utf-8")
    stable_hash = int(hashlib.sha256(selection_key).hexdigest(), 16)
    index = int(matching_indices[stable_hash % len(matching_indices)])
    window = x_test[index]
    system_type = "PV" if fault_class.startswith("PV") else "BESS"
    start_time = datetime.now(timezone.utc)

    rows = []
    for step_idx, values in enumerate(window):
        sample = {
            feature: float(value)
            for feature, value in zip(feature_cols, values)
        }
        sample.update({
            "system_id": system_id,
            "system_type": system_type,
            "timestamp": (start_time + timedelta(seconds=step_idx)).isoformat(),
            "requested_fault_class": fault_class,
            "window_step": step_idx,
        })
        rows.append(sample)
    return rows


@app.post("/inference")
async def run_inference(sensor_data: SensorData):
    """Run edge inference on a single sensor reading."""
    try:
        engine = get_inference_engine()
        alert = engine.predict(sensor_data.model_dump())
        _record_alert(alert)
        return alert
    except Exception as exc:
        print("Error in /inference:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/inference/window")
async def run_window_inference(request: SensorWindowRequest):
    """Run strict inference on one ordered 50-step, 8-feature window."""
    try:
        engine = get_inference_engine()
        alert = engine.predict_window(request.to_engine_rows())
        _record_alert(alert)
        return alert
    except Exception as exc:
        print("Error in /inference/window:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/inference/batch")
async def batch_inference(sensor_data_list: List[SensorData]):
    """Run inference independently on multiple sensor readings."""
    try:
        engine = get_inference_engine()
        alerts = []
        for sensor_data in sensor_data_list:
            alert = engine.predict(sensor_data.model_dump())
            alerts.append(alert)
            _record_alert(alert)
        return alerts
    except Exception as exc:
        print("Error in /inference/batch:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/process_and_forward")
async def process_and_forward(sensor_data: SensorData):
    """Run edge inference and forward the resulting alert to the cloud agent."""
    try:
        engine = get_inference_engine()
        alert = engine.predict(sensor_data.model_dump())
        recommendation = await _request_agent_recommendation(alert)
        _record_alert(alert)
        return AlertResponse(alert=alert, agent_recommendation=recommendation)
    except Exception as exc:
        print("Error in /process_and_forward:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/process_window_and_forward")
async def process_window_and_forward(request: SensorWindowRequest):
    """Run strict window inference and forward its complete evidence alert."""
    try:
        engine = get_inference_engine()
        alert = engine.predict_window(request.to_engine_rows())
        recommendation = await _request_agent_recommendation(alert)
        _record_alert(alert)
        return AlertResponse(alert=alert, agent_recommendation=recommendation)
    except Exception as exc:
        print("Error in /process_window_and_forward:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/history/{system_id}")
async def get_system_history(system_id: str, limit: int = DEFAULT_HISTORY_QUERY_LIMIT):
    """Get recent alert history for a system."""
    history = [a for a in alert_history if a.get("system_id") == system_id][-limit:]
    return {"system_id": system_id, "alerts": history, "count": len(history)}


@app.get("/simulate/{system_id}")
async def simulate_alert(system_id: str, fault_class: str):
    """Simulate a fault using a held-out 50-step test window."""
    try:
        if fault_class not in CLASS_NAME_TO_ID:
            raise HTTPException(status_code=400, detail=f"Unknown fault class: {fault_class}")

        engine = get_inference_engine()
        sensor_window = _load_demo_window(system_id, fault_class)
        alert = engine.predict_window(sensor_window)
        alert["requested_fault_class"] = fault_class
        alert["simulation_source"] = "held_out_test_window"
        recommendation = await _request_agent_recommendation(alert)
        _record_alert(alert)
        return AlertResponse(alert=alert, agent_recommendation=recommendation)
    except HTTPException:
        raise
    except Exception as exc:
        print("Error in /simulate:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8001)
