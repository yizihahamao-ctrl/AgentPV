"""Audit domain filtering and the retrieval score threshold on 12 candidates."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cloud.tools import AgentTools  # noqa: E402
from cloud.rag_agent import build_retrieval_query  # noqa: E402
from sklearn.metrics.pairwise import cosine_similarity  # noqa: E402


DATASET = os.getenv("PHASE2_AUDIT_DATASET", "phase2_candidates")
if DATASET not in {"phase2_candidates", "phase2_design_v2"}:
    raise ValueError("Unsupported PHASE2_AUDIT_DATASET")
DATA = ROOT / "data" / DATASET
OUTPUT = ROOT / "reports" / "phase2" / (
    "design_v2_retrieval_audit.json" if DATASET == "phase2_design_v2"
    else "retrieval_boundary_audit.json"
)


def run() -> dict:
    tools = AgentTools()
    cases = []
    for path in sorted((DATA / "test").glob("*.json")):
        episode = json.loads(path.read_text(encoding="utf-8"))
        start = int(episode["pilot_window_start"])
        end = int(episode["pilot_window_end_exclusive"])
        latest = episode["steps"][start:end][-1]
        domain = str(episode["system_type"]).upper()
        query = build_retrieval_query({
            "fault_class": episode["fault_class"],
            "severity": "monitor",
            "sensor_snapshot": {
                key: latest[key] for key in latest if key not in {"timestamp", "step"}
            },
        }, domain)
        passages = tools.retrieve_knowledge(query, top_k=3, domain=domain)
        admitted = {doc["id"] for doc in passages}
        raw_scores = cosine_similarity(
            tools.vectorizer.transform([query]), tools.doc_matrix
        )[0]
        decisions = []
        for doc, raw_score in zip(tools.documents, raw_scores):
            score = float(raw_score)
            passage_domain = tools.document_domain(doc)
            if passage_domain not in {domain, "GENERAL"}:
                decision = "cross_domain"
            elif score <= 0:
                decision = "zero_score"
            elif score < tools.retrieval_score_threshold:
                decision = "below_threshold"
            elif doc["id"] in admitted:
                decision = "admitted"
            else:
                decision = "eligible_not_top_k"
            decisions.append({
                "id": doc["id"],
                "score": round(score, 8),
                "domain": passage_domain,
                "decision": decision,
            })
        cross_domain = [
            doc["id"] for doc in passages
            if tools.document_domain(doc) not in {domain, "GENERAL"}
        ]
        below_threshold = [
            doc["id"] for doc in passages
            if float(doc["retrieval_score"]) < tools.retrieval_score_threshold
        ]
        cases.append({
            "case_id": episode["episode_id"],
            "domain": domain,
            "fault_class": episode["fault_class"],
            "admitted_ids": [doc["id"] for doc in passages],
            "scores": [doc["retrieval_score"] for doc in passages],
            "cross_domain_ids": cross_domain,
            "below_threshold_ids": below_threshold,
            "retrieval_decisions": decisions,
        })

    report = {
        "status": "candidate_audit_only_not_fixture_freeze",
        "dataset": DATASET,
        "retrieval_score_threshold": tools.retrieval_score_threshold,
        "cross_domain_action": "excluded_at_retrieval_time",
        "cases_checked": len(cases),
        "cases_with_at_least_one_passage": sum(bool(case["admitted_ids"]) for case in cases),
        "cross_domain_passages_admitted": sum(len(case["cross_domain_ids"]) for case in cases),
        "below_threshold_passages_admitted": sum(len(case["below_threshold_ids"]) for case in cases),
        "rejected_zero_score": sum(
            item["decision"] == "zero_score"
            for case in cases for item in case["retrieval_decisions"]
        ),
        "rejected_cross_domain": sum(
            item["decision"] == "cross_domain"
            for case in cases for item in case["retrieval_decisions"]
        ),
        "rejected_below_threshold": sum(
            item["decision"] == "below_threshold"
            for case in cases for item in case["retrieval_decisions"]
        ),
        "passed": len(cases) == 12 and all(
            case["admitted_ids"] and not case["cross_domain_ids"] and not case["below_threshold_ids"]
            and all(
                item["decision"] == "admitted"
                for item in case["retrieval_decisions"]
                if item["id"] in case["admitted_ids"]
            )
            for case in cases
        ),
        "cases": cases,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
