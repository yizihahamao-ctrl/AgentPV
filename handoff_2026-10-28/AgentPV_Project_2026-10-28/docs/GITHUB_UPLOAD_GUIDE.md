# GitHub Upload Guide

Use this checklist before uploading AgentPV to GitHub.

## Files to Commit

Commit these files and folders:

- `README.md`
- `.gitignore`
- `.env.example`
- `requirements.txt`
- `docker-compose.yml`
- `Dockerfile.edge`
- `Dockerfile.agent`
- `Dockerfile.dashboard`
- `cloud/`
- `dashboard/`
- `data/*.py`
- `data/data_card.md`
- `edge/`
- `models/model.onnx`
- `models/model.onnx.data`
- `reports/*.json`
- `reports/*.png`
- `docs/`

## Files Not to Commit

Do not commit:

- `.env`
- `.venv/`
- `.venv312/`
- `__pycache__/`
- `*.pyc`
- `*.log`
- `*.err.log`
- `data/processed/*.npy`
- duplicate nested project folders

## Why Some Data Files Are Ignored

The processed NumPy files are generated artifacts and can make the repository large. The source generation scripts are kept in `data/`, so the dataset can be regenerated locally.

## If GitHub Says the Repository Is Too Large

1. Remove `data/processed/*.npy` from the commit.
2. Remove `.venv/` and `.venv312/` from the commit.
3. Remove duplicate nested project copies.
4. Keep only the small ONNX runtime artifacts in `models/`.

## If an API Key Was Committed by Mistake

1. Delete the key from the repository immediately.
2. Regenerate or revoke the exposed key from the provider dashboard.
3. Commit only `.env.example`, not `.env`.

## Suggested GitHub Description

Edge-to-cloud AI agent for PV/BESS fault diagnosis using FastAPI, Streamlit, ONNX Runtime, RAG, and DeepSeek.

## Suggested Topics

`python`, `fastapi`, `onnx`, `llm`, `rag`, `streamlit`, `ai`, `edge-ai`, `computer-vision`, `renewable-energy`

## Suggested Release

Create a first GitHub release after uploading:

- Tag: `v1.0.0`
- Release name: `Portfolio Release`
- Summary: cleaned portfolio version of AgentPV with edge inference, FastAPI services, RAG recommendation flow, Streamlit dashboard, screenshots, tests, and documentation.
