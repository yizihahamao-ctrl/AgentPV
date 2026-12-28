# Quickstart and Demo Guide

This guide shows how to run AgentPV locally and demonstrate the project.

## 1. Install Dependencies

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-runtime.txt
```

## 2. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

Edit `.env`:

```text
LLM_PROVIDER=deepseek
DEEPSEEK_MODEL=deepseek-flash
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_API_KEY=your_api_key_here
LLM_TIMEOUT=4
LLM_OUTPUT_TOKEN_CAP=2048
```

Do not commit `.env` or put it in a ZIP. The dashboard settings are for the
interactive demonstration; the Phase 2 pilot loads its fixed 2,048-token,
180-second research budget from `research/phase2_generation_budget_2026-10-19_v3.json`.

## 3. Run Local Checks

Before starting the full demo, verify that the repository structure and stable
domain contracts are intact:

```powershell
python scripts\smoke_check.py
python -m unittest discover tests
```

## 4. Start Services

From the repository root, run `start-local.ps1` to start the three services,
or open three terminals and use the commands below.

Terminal 1:

```powershell
python -m uvicorn cloud.agent_service:app --host 127.0.0.1 --port 8002
```

Terminal 2:

```powershell
python -m uvicorn edge.edge_service:app --host 127.0.0.1 --port 8001
```

Terminal 3:

```powershell
python -m streamlit run dashboard\app.py --server.address 127.0.0.1 --server.port 8501
```

Open:

```text
http://127.0.0.1:8501
```

## Docker Compose

```powershell
docker compose up --build
```

Then open `http://127.0.0.1:8501`.

## Suggested Demo Flow

1. Open the dashboard.
2. Select a visible fault case such as `PV_Soiling` or `PV_PartialShading`.
3. Generate an alert.
4. Confirm the edge model returns a fault class, severity, confidence, and sensor evidence.
5. Review the recommendation returned from the cloud agent.
6. Use `Get Recommendation` if you want to re-run the agent or enable real LLM demo mode.
7. Open Reasoning Trace.
8. Open Knowledge Sources.
9. Show Alert History.

## What to Say in an Interview

The edge model is very fast, but the full dashboard recommendation can take several seconds because it includes API calls, retrieval, tool checks, Streamlit rendering, and the LLM request. The delay mainly comes from the cloud agent path, not the CNN inference path.
