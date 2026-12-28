# Evaluation Summary

AgentPV includes evaluation artifacts for both the edge model and the LLM agent workflow.

## Dataset

- 50,400 synthetic sensor windows
- 12 classes
- 50 time steps per window
- 70/15/15 train/validation/test split

The dataset is synthetic so that the full application can be demonstrated repeatably. Real deployment would require field validation.

## Edge Model

Model: compact 1D CNN  
Runtime: ONNX Runtime  
Input: 50-step multivariate sensor window

Key results:

| Metric | Result |
| --- | --- |
| Validation macro F1 | 1.000 |
| Baseline held-out accuracy | 0.9997 |
| 2% noise accuracy | 0.9999 |
| 5% noise accuracy | 0.9985 |
| 10% noise accuracy | 0.9726 |
| Mean edge latency | 0.2537 ms |
| P95 edge latency | 0.5928 ms |
| Combined ONNX size | 2.706 MB |

Reports:

- `reports/model_evaluation.json`
- `reports/deployment_benchmark.json`
- `reports/dataset_robustness.json`
- `reports/confusion_matrix.png`
- `reports/training_curves.png`

## Agent Evaluation

The LLM agent was evaluated across operational scenarios with three configurations:

| Configuration | Score |
| --- | ---: |
| Full agent | 4.675 / 5.0 |
| No RAG | 4.325 / 5.0 |
| No reasoning trace | 3.925 / 5.0 |

This result shows that RAG improves source grounding and the reasoning trace improves explainability.

Report:

- `reports/agent_llm_evaluation.json`

## Integration Benchmark

The full service path was benchmarked across 50 runs with 10 concurrent nodes.

| Metric | Result |
| --- | ---: |
| Mean latency | 4.37 s |
| P95 latency | 4.52 s |
| Successful runs | 50 / 50 |

This benchmark measures the full dashboard-to-edge-to-agent workflow, not only model inference.

Report:

- `reports/integration_benchmark.json`

## Interpretation

The model metrics are strong because the generated classes are intentionally structured and well separated. This is useful for validating the software pipeline, but it should not be presented as proof of production readiness.

The main portfolio value is the complete AI application design: model inference, service boundaries, RAG recommendation, fallback behavior, dashboard, and documented evaluation.
