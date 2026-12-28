# AgentPV Portfolio Notes

This file summarizes how to present AgentPV as a GitHub portfolio project for AI application development or software development internships.

## One-Sentence Pitch

AgentPV is an edge-to-cloud AI monitoring prototype that detects PV/BESS faults from sensor time-series data and uses a RAG-based DeepSeek agent to generate explainable maintenance recommendations.

## Resume Bullet Examples

- Built an end-to-end AI agent application for PV/BESS fault diagnosis using FastAPI, Streamlit, PyTorch, ONNX Runtime, and DeepSeek.
- Developed a compact 1D CNN edge classifier for 12 fault classes, achieving 1.000 validation macro F1 on a controlled synthetic benchmark.
- Exported the model to ONNX Runtime, reducing edge inference to 0.2537 ms mean latency with a 2.706 MB combined model size.
- Implemented a RAG-style cloud agent that retrieves curated PV maintenance knowledge and returns structured JSON recommendations.
- Designed fallback and timeout behavior so the dashboard remains usable when the external LLM is slow or unavailable.

## Interview Talking Points

### Why this project matters

PV operators do not only need a fault label. They need to know how serious the event is, why it happened, what evidence supports the diagnosis, and what maintenance action should be taken.

### Why use edge plus cloud

The edge model handles fast local classification. The cloud agent handles slower reasoning tasks such as retrieval, history comparison, RUL context, and LLM recommendation generation.

### Why use RAG

RAG makes the recommendation more grounded. Instead of letting the LLM produce a generic answer, the agent first retrieves PV/BESS diagnostic knowledge and displays the cited sources in the dashboard.

### Why use ONNX

ONNX Runtime makes the trained PyTorch model easier to deploy as a lightweight inference backend. In this project, the combined ONNX artifact is about 2.706 MB and the mean inference latency is about 0.2537 ms.

### Why the dashboard can take several seconds

The CNN inference is less than one millisecond. The full recommendation path includes Streamlit refresh, edge API call, cloud API call, knowledge retrieval, tool checks, and DeepSeek or fallback handling.

## Suggested GitHub Screenshots

Create a folder named `docs/screenshots/` and add:

1. `dashboard_overview.png` - main Streamlit dashboard.
2. `recommendation_deepseek.png` - recommendation panel with DeepSeek backend.
3. `reasoning_trace.png` - expanded reasoning trace.
4. `knowledge_sources.png` - expanded source metadata.
5. `alert_history.png` - fault count/history view.

Then update the README Demo Preview section with these images.

## Honest Limitations to Mention

- The dataset is synthetic, so real deployment would require field validation.
- The knowledge base is curated and useful for demonstration, but it is not a full expert maintenance manual.
- External LLM calls can introduce latency, timeout, and cost.
- The dashboard is a prototype and would need authentication, audit logging, and stronger workflow controls for production.

## Best Repository Hygiene

Commit:

- source code
- README
- `.env.example`
- small model artifacts if GitHub accepts them
- report figures and JSON summaries
- knowledge base metadata

Do not commit:

- `.env`
- virtual environments
- API keys
- `__pycache__`
- large generated `.npy` datasets
- duplicate extracted project folders
