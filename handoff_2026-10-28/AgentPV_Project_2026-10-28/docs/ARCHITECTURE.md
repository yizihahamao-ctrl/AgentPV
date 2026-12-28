# Architecture

AgentPV is organized as a three-service application. The goal is to keep fast local inference separate from slower cloud reasoning and dashboard interaction.

## Service Overview

```mermaid
flowchart LR
    A["50-step PV/BESS sensor window"] --> B["Edge API :8001"]
    B --> C["Structured alert"]
    C --> D["Cloud Agent API :8002"]
    D --> E["Streamlit Dashboard :8501"]
```

## Edge API

Location: `edge/edge_service.py`

Responsibilities:

- load the ONNX model through `edge/inference.py`;
- simulate held-out test windows for dashboard demos;
- classify each window into one of 12 PV/BESS classes;
- assign alert severity based on fault type and confidence;
- forward structured alerts to the cloud agent.

The edge API keeps inference fast and deterministic. It does not depend on the LLM to produce the fault alert.

## Cloud Agent API

Location: `cloud/agent_service.py`

Responsibilities:

- receive structured alerts from the edge API;
- retrieve relevant knowledge from `cloud/knowledge_base/`;
- run tool-style checks such as recent history, simple RUL estimation, and escalation policy;
- call DeepSeek when configured;
- return a validated recommendation object for the dashboard;
- fall back to deterministic rules if the LLM is unavailable or returns invalid output.

## Dashboard

Location: `dashboard/app.py`

Responsibilities:

- provide an operator-facing demo workflow;
- trigger simulated PV/BESS faults;
- display fault class, severity, confidence, and sensor evidence;
- show recommendation, reasoning trace, knowledge sources, and alert history.

## Alert Contract

The edge service sends a structured alert to the cloud agent:

```json
{
  "timestamp": "2026-06-26T12:00:00",
  "system_id": "pv_node_001",
  "system_type": "PV",
  "fault_class": "PV_Soiling",
  "severity": "warning",
  "confidence": 0.9998,
  "sensor_snapshot": {
    "irradiance": 366.7,
    "temperature": 39.1,
    "voltage": 404.7,
    "current": 1.19,
    "power": 470.7
  }
}
```

This contract is important because it decouples fast fault detection from slower recommendation generation.

## Design Choices

- **FastAPI for services:** simple HTTP boundaries make the system easy to run, test, and explain.
- **ONNX Runtime for edge inference:** keeps the model lightweight and deployment-oriented.
- **TF-IDF retrieval:** simple, transparent, and enough for a small curated knowledge base.
- **Structured JSON output:** makes the LLM result easier to validate and display.
- **Fallback path:** prevents the demo from failing when the external LLM is slow or unavailable.
