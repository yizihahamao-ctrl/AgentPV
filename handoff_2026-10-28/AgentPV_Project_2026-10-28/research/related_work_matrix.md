# AgentPV Related-Work Matrix

Prepared for the Phase 1 gate on 28 September 2026. “Grounding metric” means an explicit metric for factuality, faithfulness, citation support, or retrieval-grounded output quality; ordinary classification accuracy alone does not count.

| # | Paper | Task | Data | Agent? | Grounding metric? | Venue / Year |
|---:|---|---|---|:---:|:---:|---|
| 1 | FD-LLM: Large language model for fault diagnosis of complex equipment | Multimodal equipment fault diagnosis | Engineering time series; real/benchmark | No | No | Advanced Engineering Informatics, 2025 |
| 2 | Empirical study on fine-tuning pre-trained LLMs for fault diagnosis of complex systems | LLM fine-tuning for diagnosis | Simulation + real industrial cases | No | No | Reliability Engineering & System Safety, 2024 |
| 3 | LLM-TSFD: Industrial time-series human-in-the-loop fault diagnosis | Time-series diagnosis and operator interaction | Real steel-metallurgy case | Workflow | No | Expert Systems with Applications, 2025 |
| 4 | PHM-GPT | Unified fault detection, diagnosis, and maintenance | Mixed bearing/gear PHM benchmarks | No | No | Engineering, 2025 |
| 5 | Large Language Model Agents as PHM Copilots | RAG-supported PHM decision support | Historical PHM cases | Yes | Human evaluation only | PHM Society Annual Conference, 2024 |
| 6 | Using Multi-Modal LLMs to Create Models for Fault Diagnosis | MLLM-assisted physical/model-based diagnosis | Process and P&ID examples | No | No | DX, OASIcs, 2024 |
| 7 | Large language models for explainable fault diagnosis of machines | Explainable diagnosis from vibration signals | Multiple machine benchmarks | No | No | Engineering Applications of AI, 2026 |
| 8 | RAGAS | Reference-free evaluation of retrieval-augmented generation | QA/RAG benchmarks | No | Yes | EACL System Demonstrations, 2024 |
| 9 | SelfCheckGPT | Black-box hallucination detection | WikiBio generations | No | Yes | EMNLP, 2023 |
| 10 | QAFactEval | Factual consistency evaluation | Summarization benchmarks | No | Yes | NAACL, 2022 |
| 11 | TruthfulQA | Truthfulness and misconception evaluation | Authored adversarial QA | No | Yes | ACL, 2022 |
| 12 | On the use of cross-validation for time series predictor evaluation | Leakage-aware time-series evaluation | Synthetic + real time series | No | No | Information Sciences, 2012 |
| 13 | Evaluating time series forecasting models: an empirical study on performance estimation methods | Temporal split/model evaluation | Multiple real time series | No | No | Machine Learning, 2020 |
| 14 | A photovoltaic performance dataset for benchmarking failure detection and diagnosis algorithms | PV failure detection benchmark | Real PV SCADA | No | No | Zenodo dataset, 2025 |
| 15 | Automatic fault detection in grid-connected PV systems via VAE-based monitoring | PV fault detection | Public GPVS-Faults; real/experimental | No | No | Energy Conversion and Management, 2024 |
| 16 | Prognostics in Battery Health Management | Battery degradation/prognostics | Real battery cycling | No | No | NASA Open Data, public dataset |

The matrix shows the gap AgentPV targets: recent PHM work applies LLMs or agents, and general RAG work measures grounding, but the reviewed energy-diagnostic systems do not combine a frozen sensor-evidence snapshot, evidence-ID citations, and deterministic claim checking.

