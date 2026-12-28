# Prompt for Improving AgentPV as a GitHub Portfolio Project

You are a senior software engineer, GitHub open-source maintainer, and technical recruiter reviewing my project for software development / AI application development internship applications.

Please help me improve this project as a resume-boosting GitHub portfolio project.

## Project Context

Project name: **AgentPV**

Repository: `https://github.com/greyqwe/AgentPV`

AgentPV is an edge-to-cloud AI application for photovoltaic (PV) and battery energy storage system (BESS) fault diagnosis.

The system takes simulated time-series sensor windows, predicts a fault class using an edge 1D CNN model, and then sends a structured alert to a cloud agent. The cloud agent uses retrieval-augmented generation (RAG), a knowledge base, rule-based tools, and a DeepSeek LLM backend to generate operator-facing maintenance recommendations.

This project was originally built as a course project, but I want to present it as a professional GitHub portfolio project for:

- AI application development internship
- Software development internship
- Backend / full-stack AI system internship

## Important Requirement

Do **not** add new business features just to make the project look more complex.

Do **not** add unnecessary AI frameworks, databases, vector databases, Kubernetes, or cloud deployment unless there is a clear reason.

The goal is not to make the project look inflated.  
The goal is to make the project clean, understandable, reliable, and interview-ready.

## Current System

Main components:

- `edge/`: FastAPI edge inference service
- `cloud/`: FastAPI cloud agent service with RAG and DeepSeek integration
- `dashboard/`: Streamlit dashboard
- `data/`: synthetic PV/BESS data generation
- `models/`: trained model artifacts
- `reports/`: evaluation outputs and figures
- `docs/`: detailed documentation
- `scripts/`: local verification utilities
- `tests/`: lightweight unit tests
- `common/`: shared constants and domain contracts

Runtime services:

- Edge API: port `8001`
- Cloud Agent API: port `8002`
- Streamlit dashboard: port `8501`

Main technologies:

- Python
- FastAPI
- Streamlit
- PyTorch
- ONNX Runtime
- scikit-learn
- DeepSeek API
- TF-IDF retrieval
- Docker Compose

## Current Results

The project currently reports:

- Dataset: 50,400 synthetic windows
- Fault classes: 12
- Input window length: 50 time steps
- Input features: irradiance, temperature, voltage, current, power, SOC, internal resistance, capacity
- Validation macro F1: 1.000 on generated validation data
- 10% noise accuracy: 0.9726
- Mean edge inference latency: 0.2537 ms
- P95 edge inference latency: 0.5928 ms
- Combined ONNX model size: 2.706 MB
- Full agent evaluation score: 4.675 / 5.0
- Integration benchmark: 4.37 s mean / 4.52 s P95

Please treat the high validation score carefully because the dataset is synthetic. The README and docs should clearly state that real field validation is still needed.

## What I Want You To Review

Please review the project from the perspective of:

1. A software engineering tech lead
2. A GitHub open-source maintainer
3. A technical interviewer
4. A recruiter who only has 30 seconds to scan the README

## Review Goals

Please identify and improve:

- README clarity and first-screen impact
- Project value proposition
- Technical architecture explanation
- Quick start instructions
- Demo flow
- Screenshot / visual explanation suggestions
- Folder structure
- Code organization
- Naming consistency
- Repeated code
- Magic numbers
- Missing tests
- Missing documentation
- Security and secret handling
- GitHub upload readiness
- Resume bullet points
- Interview talking points
- Limitations and future work

## README Requirements

The README should allow HR and interviewers to understand the project in 30 seconds.

The README should include:

- One-sentence project summary
- What problem it solves
- Why it matters
- Key features
- Architecture diagram
- Tech stack
- Demo screenshots
- Evaluation results
- Quick start
- Repository structure
- Limitations
- Links to detailed docs

The README should not be too long.  
Move detailed explanations into `docs/`.

## Documentation Requirements

Please suggest or improve documentation such as:

- `docs/ARCHITECTURE.md`
- `docs/QUICKSTART.md`
- `docs/EVALUATION.md`
- `docs/ENGINEERING_REVIEW.md`
- `docs/PORTFOLIO_NOTES.md`
- `docs/GITHUB_UPLOAD_GUIDE.md`
- `SECURITY.md`
- `CONTRIBUTING.md`
- `CHANGELOG.md`

## Code Quality Requirements

Please check whether the project:

- follows Python engineering conventions
- has clear module boundaries
- avoids repeated class mappings and constants
- avoids hard-coded magic numbers
- has meaningful function names
- has clear error handling
- keeps API routing separate from business logic where possible
- avoids committing secrets
- avoids committing virtual environments and cache files
- has lightweight but useful tests
- can be explained in an interview

## What Not To Do

Do not turn this into a research paper repository.

Do not add unnecessary features such as:

- new LLM providers
- vector database migration
- authentication system
- complex cloud deployment
- Kubernetes
- monitoring stack
- user accounts
- database persistence

These may be future work, but they should not be added unless they directly improve portfolio clarity and maintainability.

## Expected Output

Please provide:

1. A strict GitHub portfolio review of the current project
2. Specific problems that reduce hiring value
3. Concrete changes to make
4. Suggested README structure
5. Suggested docs structure
6. Suggested resume bullet points
7. Suggested interview explanation
8. Any code or documentation edits that improve maintainability without changing core functionality

## Tone

Be direct and practical.

Do not overpraise the project.

Focus on making the repository look like a clean, credible, interview-ready software engineering project.

## Final Goal

The final repository should make an interviewer think:

> This candidate can build an end-to-end AI application, organize a Python project clearly, document tradeoffs honestly, and explain engineering decisions.
