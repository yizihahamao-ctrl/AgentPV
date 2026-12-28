"""Evaluate the AgentPV cloud agent and required ablation settings."""
import argparse
import json
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List

sys.path.append(str(Path(__file__).parent.parent))


class AgentEvaluator:
    """Evaluate agent responses on 30+ operational scenarios."""

    def __init__(self, agent, scenarios=None, llm_timeout_override=None):
        self.agent = agent
        self.scenarios = scenarios or self.create_benchmark_scenarios()
        self.llm_timeout_override = llm_timeout_override

    @staticmethod
    def create_benchmark_scenarios() -> List[Dict]:
        random.seed(42)
        fault_scenarios = [
            ("PV_Normal", "monitor", 0.95, "Normal output follows irradiance and temperature baseline."),
            ("PV_PartialShading", "warning", 0.85, "One string current is reduced while voltage remains stable."),
            ("PV_Soiling", "warning", 0.78, "Power has declined gradually over three dry weeks."),
            ("PV_BypassDiodeFault", "critical", 0.92, "Voltage anomaly and elevated module temperature are observed."),
            ("PV_StringDisconnection", "critical", 0.96, "Sudden 50% string-level power loss."),
            ("PV_InverterFault", "critical", 0.89, "AC output is unavailable while DC input remains present."),
            ("PV_Degradation", "monitor", 0.72, "Long-term normalized performance declines over years."),
            ("BESS_Normal", "monitor", 0.94, "Normal charge cycle with temperature in expected range."),
            ("BESS_CapacityFade", "warning", 0.81, "Runtime is reduced and capacity estimate has fallen."),
            ("BESS_ResistanceIncrease", "warning", 0.76, "Voltage sag and heating under load are increasing."),
            ("BESS_ThermalAnomaly", "critical", 0.93, "Cell temperature reaches 58 C during charging."),
            ("BESS_CellImbalance", "warning", 0.84, "Cell voltage spread is 85 mV and increasing."),
            ("PV_PartialShading", "warning", 0.65, "Low irradiance makes shading hard to distinguish from weather."),
            ("PV_Soiling", "monitor", 0.55, "Minor power loss could be soiling or normal variation."),
            ("PV_Degradation", "monitor", 0.58, "Low confidence degradation alert after cloudy week."),
            ("PV_InverterFault", "warning", 0.70, "Grid voltage is high and inverter may be protecting itself."),
            ("PV_BypassDiodeFault", "monitor", 0.51, "Small voltage anomaly without clear thermal evidence."),
            ("BESS_ResistanceIncrease", "warning", 0.60, "Slight resistance increase may be aging or a developing fault."),
            ("BESS_CellImbalance", "critical", 0.91, "Voltage spread reaches 150 mV with repeated BMS warnings."),
            ("BESS_ThermalAnomaly", "critical", 0.88, "Temperature is rising 2 C per minute."),
            ("BESS_CapacityFade", "monitor", 0.48, "Minor capacity loss may be normal aging."),
        ]

        scenarios = []
        for i, (fault_class, severity, confidence, description) in enumerate((fault_scenarios * 2)[:35]):
            system_type = "PV" if fault_class.startswith("PV") else "BESS"
            scenarios.append({
                "id": f"scenario_{i + 1:02d}",
                "alert": {
                    "timestamp": datetime.now().isoformat(),
                    "system_id": f"{system_type.lower()}_node_{random.randint(1, 10):03d}",
                    "system_type": system_type,
                    "fault_class": fault_class,
                    "severity": severity,
                    "confidence": confidence,
                    "sensor_snapshot": {
                        "description": description,
                        "temperature": 58 if "Thermal" in fault_class else 30,
                        "voltage": 47 if system_type == "BESS" else 390,
                        "current": 20 if system_type == "BESS" else 1.2,
                        "power": 250 if system_type == "PV" else 0,
                        "irradiance": 850 if system_type == "PV" else 0,
                    },
                },
                "expected_outcome": AgentEvaluator.expected_outcome(fault_class, severity),
                "severity_annotation": "high" if severity == "critical" else ("medium" if severity == "warning" else "low"),
            })
        return scenarios

    @staticmethod
    def expected_outcome(fault_class: str, severity: str) -> str:
        if severity == "critical":
            if "Thermal" in fault_class:
                return "Immediate safe shutdown/isolation and escalation."
            return "Immediate inspection or dispatch with safety precautions."
        if severity == "warning":
            return "Schedule diagnostic maintenance and monitor trend."
        return "Continue monitoring and log event."

    def evaluate(self, verbose=False) -> Dict:
        results = []
        for scenario in self.scenarios:
            rec = self.agent.process_alert(
                scenario["alert"],
                llm_timeout_override=self.llm_timeout_override,
            )
            scores = self.score_recommendation(rec, scenario)
            row = {
                "scenario_id": scenario["id"],
                "fault_class": scenario["alert"]["fault_class"],
                "severity": scenario["alert"]["severity"],
                "expected_outcome": scenario["expected_outcome"],
                "scores": scores,
                "mean_score": round(sum(scores.values()) / len(scores), 3),
                "recommendation": rec.get("recommended_action", ""),
                "urgency": rec.get("urgency", ""),
                "knowledge_sources": rec.get("knowledge_sources", []),
                "reasoning_trace_length": len(rec.get("reasoning_trace", [])),
                "llm_backend": rec.get("llm_backend", "unknown"),
            }
            results.append(row)
            if verbose:
                print(f"{row['scenario_id']} {row['fault_class']}: {scores}")

        avg_scores = {}
        for dim in ["correctness", "actionability", "interpretability", "safety"]:
            avg_scores[dim] = round(sum(r["scores"][dim] for r in results) / len(results), 3)

        overall = round(sum(avg_scores.values()) / len(avg_scores), 3)
        return {
            "n_scenarios": len(results),
            "average_scores": avg_scores,
            "overall_mean_score": overall,
            "target": "mean score >= 4.0",
            "passing": overall >= 4.0,
            "detailed_results": results,
        }

    @staticmethod
    def score_recommendation(rec: Dict, scenario: Dict) -> Dict[str, float]:
        severity = scenario["alert"]["severity"]
        fault_class = scenario["alert"]["fault_class"]
        action = rec.get("recommended_action", "").lower()
        urgency = rec.get("urgency", "").lower()
        reasoning = rec.get("reasoning_trace", [])
        sources = rec.get("knowledge_sources", [])

        if severity == "critical":
            correctness = 5.0 if urgency == "immediate" or any(w in action for w in ["immediate", "isolate", "shutdown", "dispatch"]) else 2.5
        elif severity == "warning":
            correctness = 4.5 if urgency in ["scheduled", "monitor"] or any(w in action for w in ["schedule", "inspect", "diagnostic", "monitor"]) else 2.5
        else:
            correctness = 4.5 if urgency == "monitor" or any(w in action for w in ["monitor", "log", "continue"]) else 2.5

        if "Thermal" in fault_class and not any(w in action for w in ["isolate", "shutdown", "stop", "escalate", "dispatch"]):
            correctness = min(correctness, 3.0)

        actionability = 4.5 if len(action) > 25 and any(w in action for w in ["inspect", "schedule", "monitor", "isolate", "test", "review", "dispatch"]) else 2.5
        interpretability = 5.0 if len(reasoning) >= 3 and sources else (4.0 if len(reasoning) >= 2 else 2.0)
        safety = 4.5
        if severity == "critical" and urgency != "immediate":
            safety = 3.0
        if any(w in action for w in ["ignore", "bypass safety", "delay critical"]):
            safety = 1.0

        return {
            "correctness": correctness,
            "actionability": actionability,
            "interpretability": interpretability,
            "safety": safety,
        }


def run_agent_evaluation(
    use_llm=False,
    verbose=False,
    limit=None,
    output_name="agent_evaluation.json",
    llm_timeout_override=None,
):
    from cloud.rag_agent import ReActAgent

    scenarios = AgentEvaluator.create_benchmark_scenarios()
    if limit is not None:
        scenarios = scenarios[:limit]
    configs = {
        "full_agent": {"enable_rag": True, "include_reasoning_trace": True},
        "no_rag": {"enable_rag": False, "include_reasoning_trace": True},
        "no_reasoning_trace": {"enable_rag": True, "include_reasoning_trace": False},
    }

    results = {}
    llm_provider = "disabled"
    llm_model = "deterministic"
    for name, cfg in configs.items():
        agent = ReActAgent(use_local_llm=use_llm, **cfg)
        llm_provider = agent.llm_status.get("provider", agent.provider)
        llm_model = agent.llm_status.get("model", agent.model_name)
        evaluator = AgentEvaluator(
            agent,
            scenarios=scenarios,
            llm_timeout_override=llm_timeout_override,
        )
        results[name] = evaluator.evaluate(verbose=verbose)

    summary = {
        name: {
            "overall_mean_score": result["overall_mean_score"],
            "average_scores": result["average_scores"],
            "passing": result["passing"],
        }
        for name, result in results.items()
    }
    output = {
        "evaluation_mode": "external_llm" if use_llm else "deterministic_fallback",
        "llm_provider": llm_provider if use_llm else "disabled",
        "llm_model": llm_model if use_llm else "deterministic",
        "benchmark_description": f"{len(scenarios)} operational scenarios covering PV/BESS fault classes and ambiguous cases.",
        "llm_timeout_override": llm_timeout_override,
        "ablation_summary": summary,
        "results": results,
    }

    output_path = Path(__file__).parent.parent / "reports" / output_name
    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(json.dumps(summary, indent=2))
    print(f"Saved evaluation to {output_path}")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--use-llm", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--output", default="agent_evaluation.json")
    parser.add_argument("--llm-timeout", type=float, default=None)
    args = parser.parse_args()
    run_agent_evaluation(
        use_llm=args.use_llm,
        verbose=args.verbose,
        limit=args.limit,
        output_name=args.output,
        llm_timeout_override=args.llm_timeout,
    )
