"""Pure view-model helpers for the Streamlit dashboard."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any


DEMO_FAULTS = {
    "PV": ["PV_Soiling", "PV_PartialShading", "PV_StringDisconnection"],
    "BESS": ["BESS_ThermalAnomaly", "BESS_ResistanceIncrease", "BESS_CapacityFade"],
}

RECOMMENDATION_FIELDS = [
    "recommended_action",
    "urgency",
    "confidence",
    "llm_backend",
]


def select_latest_alert(session_last_alert: dict[str, Any] | None, alerts: list[dict[str, Any]]):
    """Return the newest alert, preferring the alert generated in the active UI session."""
    if session_last_alert:
        return session_last_alert.get("alert", {})
    return alerts[-1] if alerts else {}


def sensor_cards(alert: dict[str, Any] | None):
    """Convert a structured alert into label/value cards for the dashboard."""
    snapshot = alert.get("sensor_snapshot", {}) if alert else {}
    system_type = alert.get("system_type", "PV") if alert else "PV"

    if system_type == "BESS":
        metric_values = [
            ("Temperature", snapshot.get("temperature"), "C"),
            ("SOC", snapshot.get("soc"), "%"),
            ("Internal Resistance", snapshot.get("internal_resistance"), "ohm"),
            ("Capacity", snapshot.get("capacity"), "%"),
        ]
    else:
        metric_values = [
            ("Irradiance", snapshot.get("irradiance"), "W/m2"),
            ("Temperature", snapshot.get("temperature"), "C"),
            ("Voltage", snapshot.get("voltage"), "V"),
            ("Power", snapshot.get("power"), "W"),
        ]

    cards = []
    for label, value, unit in metric_values:
        if value is None:
            cards.append((label, "No data"))
        else:
            cards.append((label, f"{value:.2f} {unit}"))
    return cards


def alert_history_counts(alerts: list[dict[str, Any]], limit: int = 10):
    """Summarize recent alert frequency for the history section."""
    counts = Counter(alert.get("fault_class", "Unknown") for alert in alerts)
    return counts.most_common(limit)


def build_incident_report(
    alert: dict[str, Any],
    recommendation: dict[str, Any],
    generated_at: str | None = None,
):
    """Build the downloadable incident report payload shown in the dashboard."""
    return {
        "generated_at": generated_at or datetime.now().isoformat(),
        "alert": alert,
        "recommendation": {
            field: recommendation.get(field)
            for field in RECOMMENDATION_FIELDS
        },
        "reasoning_trace": recommendation.get("reasoning_trace", []),
        "knowledge_sources": recommendation.get("source_details")
        or recommendation.get("knowledge_sources", []),
    }
