# AgentPV

**End-to-end AI application for PV/BESS fault diagnosis and maintenance recommendation.**

AgentPV demonstrates a complete edge-to-cloud AI workflow: a lightweight edge
model detects photovoltaic (PV) and battery energy storage system (BESS) faults,
FastAPI services exchange structured alerts, and a retrieval-grounded LLM agent
generates operator-facing maintenance recommendations in a Streamlit dashboard.

The original application is also the implementation base for a supervised
synthetic-data research pilot. The dashboard is a demonstration interface;
the frozen Phase 2 experiment, its methods, and its limits are documented in
[PROJECT_STATUS_2026-10-19.md](PROJECT_STATUS_2026-10-19.md).

## What This Project Shows

- **End-to-end AI product thinking:** data simulation, model inference, backend APIs, LLM reasoning, and dashboard presentation.
- **Production-oriented model deployment:** a compact 1D CNN exported to ONNX Runtime for fast edge inference.
- **Structured service design:** separate Edge API, Cloud Agent API, and Dashboard boundaries.
- **Grounded AI recommendation:** RAG-style retrieval gives the LLM relevant PV/BESS knowledge sources.
- **Reliable demo behavior:** fallback logic keeps the application usable when the external LLM is slow or unavailable.
- **Operator-ready evidence view:** dashboard recommendations include alert evidence, reasoning trace, source metadata, and a downloadable incident report.

## Demo

The dashboard is the main portfolio surface. It shows the operator workflow:
select a system, inject a simulated PV/BESS fault, inspect the structured alert,
and review the agent recommendation with traceable evidence.

| Dashboard Main | Reasoning Trace |
| --- | --- |
| ![Dashboard main](docs/screenshots/dashboard-main.png) | ![Reasoning trace](docs/screenshots/reasoning-trace.png) |

| Sensor Evidence | Knowledge Sources |
| --- | --- |
| ![Sensor evidence](docs/screenshots/sensor-evidence.png) | ![Knowledge sources](docs/screenshots/knowledge-sources.png) |

Model evidence is kept in the reports folder for technical review:

| Confusion Matrix | Training Curves |
| --- | --- |
| ![Confusion matrix](reports/confusion_matrix.png) | ![Training curves](reports/training_curves.png) |

## Architecture

```mermaid
flowchart LR
    A["PV/BESS sensor window"] --> B["Edge API<br/>1D CNN + ONNX Runtime"]
    B --> C["Structured alert"]
    C --> D["Cloud Agent API<br/>RAG + tools + DeepSeek"]
    D --> E["Streamlit dashboard"]
```

| Service | Port | Purpose |
| --- | ---: | --- |
| Edge API | `8001` | Classifies sensor windows and creates structured alerts |
| Cloud Agent API | `8002` | Retrieves knowledge and generates maintenance recommendations |
| Dashboard | `8501` | Displays alerts, reasoning trace, sources, and history |

## Tech Stack

- **Machine Learning:** PyTorch, 1D CNN, ONNX Runtime, scikit-learn
- **Backend:** FastAPI, Pydantic, httpx
- **LLM & RAG:** DeepSeek Chat API, TF-IDF retrieval, structured JSON output
- **Frontend:** Streamlit
- **Engineering:** Docker Compose, `.env` configuration, smoke check, unit tests, JSON evaluation reports

## Results

The figures in the following table are historical application-demo metrics on
synthetic data, not results from the frozen Phase 2 pilot. They should not be
interpreted as production field performance. Real PV deployment would require
validation on real plant data.

| Metric | Result |
| --- | --- |
| Dataset | 50,400 synthetic windows, 12 classes |
| Validation macro F1 | 1.000 on generated validation split |
| 10% noise accuracy | 0.9726 |
| Edge inference latency | 0.2537 ms mean / 0.5928 ms P95 |
| Combined ONNX size | 2.706 MB |
| Full agent score | 4.675 / 5.0 |
| Integration benchmark | 4.37 s mean / 4.52 s P95 |

The dashboard now displays latest-alert sensor evidence rather than random UI
values, so the visible metrics correspond to the selected simulated fault case.
It also supports a downloadable JSON incident report for each recommendation.

## Quick Start

```powershell
git clone https://github.com/greyqwe/AgentPV.git
cd AgentPV
docker compose up --build
```

Open `http://127.0.0.1:8501`.

For local Python setup, environment variables, and demo steps, see
[docs/QUICKSTART.md](docs/QUICKSTART.md).

## Quality Checks

```powershell
python scripts\smoke_check.py
python -m unittest discover tests
python scripts\retrieval_boundary_audit.py
```

Retrieval excludes passages from the wrong asset domain before an evidence
snapshot is created. The default minimum TF-IDF score is `0.10` and can be
configured with `RETRIEVAL_SCORE_THRESHOLD`. Distractor and below-threshold
items are not citable evidence. Experiment records store project-relative
artifact paths so they remain portable across machines.

Professor Dib accepted the Phase 1 fixes and authorized the Phase 2 fixture
freeze. The active formal 12-case set is now `data/phase2_frozen_2026-10-19_v3`;
`data/phase2_candidates` remains historical preparation data. See
[PROJECT_STATUS_2026-10-19.md](PROJECT_STATUS_2026-10-19.md) for the corrected
episode design, hash verification, exact model tags, and formal-run commands.
The amended v4 pilot has 108/108 real cloud and local model outputs and a
36-row method A gate table under `reports/phase2/formal_pilot_2026-10-19_v4`.
The local models had high fallback rates, and the output cap and prompt were
revised after observing earlier pilot outputs. These changes are disclosed for
professor review; the table does not imply P2 gate approval or final model
performance. Do not begin Phase 4 rating before the professor's decision.

## Resume / Interview Highlights

- Designed and implemented an end-to-end edge-cloud AI application integrating ONNX Runtime, FastAPI, RAG, and LLM-based maintenance recommendation.
- Designed FastAPI service boundaries between edge inference and cloud recommendation.
- Exported a PyTorch 1D CNN to ONNX Runtime for lightweight edge deployment.
- Integrated a RAG-style knowledge retrieval flow with DeepSeek structured JSON recommendations.
- Implemented fallback behavior so the dashboard remains usable when the LLM times out or returns invalid output.
- Improved the operator dashboard with evidence-first layout and downloadable incident reports.
- Added GitHub-ready documentation, smoke checks, unit tests, security notes, and environment templates.

## Repository Layout

```text
AgentPV/
|-- cloud/                 # Cloud recommendation API and RAG agent
|-- common/                # Shared constants and domain contracts
|-- dashboard/             # Streamlit dashboard
|-- data/                  # Synthetic data generation scripts and data card
|-- docs/                  # Detailed project documentation
|-- edge/                  # Edge inference API, model, training, export scripts
|-- models/                # Model artifacts used by the demo
|-- reports/               # Evaluation summaries and figures
|-- scripts/               # Local verification utilities
|-- tests/                 # Lightweight regression tests
|-- .env.example           # Safe environment variable template
|-- SECURITY.md
|-- docker-compose.yml
|-- requirements.txt
`-- README.md
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Quickstart and Demo Guide](docs/QUICKSTART.md)
- [Evaluation Summary](docs/EVALUATION.md)
- [Realism Upgrade Notes](docs/REALISM_UPGRADE.md)
- [Engineering Review Notes](docs/ENGINEERING_REVIEW.md)
- [Portfolio Notes](docs/PORTFOLIO_NOTES.md)
- [GitHub Upload Guide](docs/GITHUB_UPLOAD_GUIDE.md)
- [Security Policy](SECURITY.md)

## GitHub Topics

Recommended repository topics:

`python`, `fastapi`, `onnx`, `llm`, `rag`, `streamlit`, `ai`, `edge-ai`, `computer-vision`, `renewable-energy`

## Release

Recommended first release: `v1.0.0` with the release name `Portfolio Release`.

## Limitations

- The dataset is synthetic and requires real field validation before production use.
- The knowledge base is curated for demonstration and does not replace expert maintenance procedures.
- DeepSeek improves realism but introduces network latency and API dependency.
- The dashboard is a prototype and would need authentication, audit logs, and richer workflows for production.

## License

MIT License. See [LICENSE](LICENSE).
