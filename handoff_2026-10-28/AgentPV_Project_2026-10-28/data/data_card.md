# AgentPV Dataset Card

## Dataset Description
- **Name**: AgentPV Synthetic Windowed Dataset
- **Purpose**: Multi-class fault classification for photovoltaic (PV) and battery energy storage systems (BESS)
- **Total windowed samples**: 50,400
- **Fault classes**: 12 total, covering 7 PV classes and 5 BESS classes
- **Generation seed**: 42

## Data Schema
- **Feature columns**: irradiance, temperature, voltage, current, power, soc, internal_resistance, capacity
- **Window length**: 50 time steps
- **Sliding-window step**: 10 time steps
- **Array shape**: `(samples, 50, 8)`
- **Missing system-specific values**: PV-only windows use 0 for BESS-only fields; BESS-only windows use 0 for irradiance and power when unavailable

## Train / Validation / Test Split
The split is fixed and reproducible using random seed 42.

| Split | Samples | Percentage |
|---|---:|---:|
| Train | 35,280 | 70% |
| Validation | 7,560 | 15% |
| Test | 7,560 | 15% |
| **Total** | **50,400** | **100%** |

## Class Distribution
The dataset is balanced across all classes.

| Class ID | Name | Total | Train | Validation | Test |
|---:|---|---:|---:|---:|---:|
| 0 | PV_Normal | 4,200 | 2,940 | 630 | 630 |
| 1 | PV_PartialShading | 4,200 | 2,940 | 630 | 630 |
| 2 | PV_Soiling | 4,200 | 2,940 | 630 | 630 |
| 3 | PV_BypassDiodeFault | 4,200 | 2,940 | 630 | 630 |
| 4 | PV_StringDisconnection | 4,200 | 2,940 | 630 | 630 |
| 5 | PV_InverterFault | 4,200 | 2,940 | 630 | 630 |
| 6 | PV_Degradation | 4,200 | 2,940 | 630 | 630 |
| 7 | BESS_Normal | 4,200 | 2,940 | 630 | 630 |
| 8 | BESS_CapacityFade | 4,200 | 2,940 | 630 | 630 |
| 9 | BESS_ResistanceIncrease | 4,200 | 2,940 | 630 | 630 |
| 10 | BESS_ThermalAnomaly | 4,200 | 2,940 | 630 | 630 |
| 11 | BESS_CellImbalance | 4,200 | 2,940 | 630 | 630 |

## Operating Conditions
The synthetic data includes multiple operating regimes required by the project:

- **Low irradiance**: PV irradiance below 400 W/m2 or low-power operating periods
- **High irradiance**: PV irradiance above 700 W/m2 during strong sun
- **High temperature**: PV/BESS temperatures above nominal baselines
- **Charge/discharge variation**: BESS current includes charging and discharging cases

## Generation Methodology
- PV data is generated using the project PV simulator with class-specific signatures for normal operation, partial shading, soiling, bypass diode faults, string disconnection, inverter faults, and degradation.
- BESS data is generated using a simplified equivalent-circuit style simulator with class-specific signatures for normal operation, capacity fade, internal resistance increase, thermal anomaly, and cell imbalance.
- Each class is windowed independently before merging. This prevents training windows from crossing fault-class boundaries.
- The final dataset is stratified into train/validation/test splits.

## Known Limitations
- Data is synthetic and uses simplified fault signatures.
- The simulation is designed for distinguishable ML classification patterns, not full physical fidelity.
- Real-world validation is not included.
- Some fields are system-specific, so zeros are used as placeholders when a feature does not apply to PV or BESS.

## Presentation Guidance
This dataset should be presented as a controlled synthetic benchmark, not as a real industrial field dataset. The high validation/test accuracy is expected because each class has intentionally separable signatures. In the presentation, describe the result as proof that the edge/cloud pipeline, model compression, RAG agent, and latency controls work end to end.

To make the limitation explicit, the project includes a noise stress-test script:

```bash
python data/robustness_check.py
```

The script writes `reports/dataset_robustness.json` and evaluates the held-out test split after adding feature-scaled sensor noise. This gives the report a more honest discussion of robustness and domain shift.
