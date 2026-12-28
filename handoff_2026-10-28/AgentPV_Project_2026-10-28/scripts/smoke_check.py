"""Quick repository health check for AgentPV.

This script verifies the project structure, core constants, model artifacts,
and knowledge-base files without starting the API services.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "README.md",
    "requirements.txt",
    ".env.example",
    "docker-compose.yml",
    "cloud/knowledge_base/documents.json",
    "cloud/knowledge_base/source_metadata.json",
    "models/model.onnx",
    "reports/model_evaluation.json",
]
OPTIONAL_RUNTIME_FILES = [
    "data/processed/metadata.json",
]


def _print_status(label: str, message: str) -> None:
    print(f"[{label}] {message}")


def check_required_files() -> bool:
    missing = [path for path in REQUIRED_FILES if not (ROOT / path).exists()]
    if missing:
        for path in missing:
            _print_status("FAIL", f"Missing required file: {path}")
        return False

    _print_status("OK", "Required repository files are present.")
    return True


def check_optional_runtime_files() -> None:
    missing = [path for path in OPTIONAL_RUNTIME_FILES if not (ROOT / path).exists()]
    if missing:
        for path in missing:
            _print_status(
                "WARN",
                f"Optional runtime artifact not found: {path}. Regenerate data before a full demo.",
            )
        return

    _print_status("OK", "Optional runtime artifacts are present.")


def check_domain_contracts() -> bool:
    sys.path.insert(0, str(ROOT))

    from common.constants import CLASS_MAPPING, FEATURE_COLUMNS, WINDOW_SIZE
    from common.severity import get_severity_from_prediction

    checks = [
        (len(CLASS_MAPPING) == 12, "Expected 12 fault classes."),
        (len(FEATURE_COLUMNS) == 8, "Expected 8 input feature columns."),
        (WINDOW_SIZE == 50, "Expected 50-step sensor windows."),
        (get_severity_from_prediction(0, 1.0) == "monitor", "Normal class should monitor."),
        (get_severity_from_prediction(10, 0.9) == "critical", "Thermal anomaly should be critical."),
        (get_severity_from_prediction(2, 0.9) == "warning", "PV soiling should be warning."),
        (get_severity_from_prediction(10, 0.1) == "monitor", "Low confidence should monitor."),
    ]

    failed = [message for ok, message in checks if not ok]
    if failed:
        for message in failed:
            _print_status("FAIL", message)
        return False

    _print_status("OK", "Core domain contracts are valid.")
    return True


def check_knowledge_base() -> bool:
    kb_path = ROOT / "cloud" / "knowledge_base" / "documents.json"
    metadata_path = ROOT / "cloud" / "knowledge_base" / "source_metadata.json"

    with open(kb_path, "r", encoding="utf-8") as file:
        kb = json.load(file)
    with open(metadata_path, "r", encoding="utf-8") as file:
        metadata = json.load(file)

    documents = kb.get("documents", [])
    if not documents:
        _print_status("FAIL", "Knowledge base has no documents.")
        return False

    missing_title = [doc for doc in documents if not doc.get("title")]
    if missing_title:
        _print_status("FAIL", "Some knowledge documents are missing titles.")
        return False

    source_names = {doc.get("source") for doc in documents if doc.get("source")}
    documented_sources = set(metadata)
    if not source_names.intersection(documented_sources):
        _print_status("FAIL", "Knowledge base sources do not match source metadata.")
        return False

    _print_status("OK", f"Knowledge base loaded with {len(documents)} entries.")
    return True


def main() -> int:
    checks = [
        check_required_files(),
        check_domain_contracts(),
        check_knowledge_base(),
    ]
    check_optional_runtime_files()

    if all(checks):
        _print_status("OK", "AgentPV smoke check passed.")
        return 0

    _print_status("FAIL", "AgentPV smoke check failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
