"""Streamlit operator dashboard for AgentPV."""
from datetime import datetime
import html
import json
import os
import textwrap

import pandas as pd
import requests
import streamlit as st

from common.constants import (
    BESS_FAULTS,
    DASHBOARD_REQUEST_TIMEOUT_SECONDS,
    DEFAULT_HISTORY_QUERY_LIMIT,
    DEFAULT_HTTP_TIMEOUT_SECONDS,
    DEMO_LLM_TIMEOUT_SECONDS,
    PV_FAULTS,
    SYSTEM_TYPES,
)
from dashboard.view_models import (
    DEMO_FAULTS,
    alert_history_counts,
    build_incident_report,
    select_latest_alert,
    sensor_cards,
)

EDGE_API = os.getenv("EDGE_API_URL", "http://localhost:8001")
AGENT_API = os.getenv("AGENT_API_URL", "http://localhost:8002")

SYSTEM_OPTIONS = [
    "pv_system_001",
    "pv_system_002",
    "bess_system_001",
    "bess_system_002",
    "simulated_node_001",
]

SYSTEM_OPTIONS_BY_TYPE = {
    "PV": ["pv_system_001", "pv_system_002", "simulated_node_001"],
    "BESS": ["bess_system_001", "bess_system_002"],
}

SEVERITY_COLORS = {
    "critical": "#d92d20",
    "warning": "#f79009",
    "monitor": "#2e90fa",
}

SEVERITY_SCORES = {
    "normal": 0,
    "monitor": 1,
    "warning": 2,
    "critical": 3,
}

SENSOR_DISPLAY_RANGES = {
    "PV": {
        "irradiance": (0, 1000),
        "temperature": (0, 80),
        "voltage": (0, 600),
        "current": (0, 15),
        "power": (0, 6000),
    },
    "BESS": {
        "temperature": (0, 90),
        "voltage": (0, 80),
        "current": (0, 120),
        "soc": (0, 100),
        "internal_resistance": (0, 0.2),
        "capacity": (0, 100),
    },
}

FALLBACK_BACKENDS = {"fallback", "timeout_fallback"}
LOCAL_SOURCE_PREFIXES = ("local_", "local:")


st.set_page_config(
    page_title="AgentPV Operator Dashboard",
    page_icon="APV",
    layout="wide",
)


def get_json(url, **kwargs):
    response = requests.get(url, **kwargs)
    response.raise_for_status()
    return response.json()


def fetch_alert_history(system_id: str, limit: int = DEFAULT_HISTORY_QUERY_LIMIT):
    return get_json(
        f"{EDGE_API}/history/{system_id}",
        params={"limit": limit},
        timeout=DEFAULT_HTTP_TIMEOUT_SECONDS,
    ).get("alerts", [])


def fetch_all_alert_history(limit_per_system: int = DEFAULT_HISTORY_QUERY_LIMIT):
    """Fetch alert history across all demo systems for stable dashboard context."""
    merged_alerts = []
    for option in SYSTEM_OPTIONS:
        merged_alerts.extend(fetch_alert_history(option, limit=limit_per_system))
    return sorted(merged_alerts, key=lambda alert: alert.get("timestamp", ""))


def get_latest_alert(alerts, system_id, system_type=None, all_alerts=None):
    session_last_alert = st.session_state.get("last_alert")
    session_alert = session_last_alert.get("alert", {}) if session_last_alert else {}
    if session_alert.get("system_id") == system_id:
        return select_latest_alert(session_last_alert, alerts)
    if alerts:
        return alerts[-1]
    if system_type and all_alerts:
        type_alerts = [
            alert for alert in all_alerts
            if alert.get("system_type") == system_type
        ]
        if type_alerts:
            return type_alerts[-1]
    return all_alerts[-1] if all_alerts else {}


def render_global_styles():
    st.markdown(
        """
        <style>
          .stApp {
            background: #f8fafc;
          }
          section[data-testid="stSidebar"] {
            background: #ffffff;
            border-right: 1px solid #e5e7eb;
          }
          .block-container {
            padding-top: 1.35rem;
            padding-bottom: 2rem;
            max-width: 1220px;
          }
          h1, h2, h3 {
            letter-spacing: 0;
          }
          .hero {
            background: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 12px;
            padding: 22px 24px;
            color: #111827;
            margin-bottom: 18px;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
          }
          .hero-kicker {
            color: #64748b;
            font-weight: 700;
            font-size: 0.85rem;
            text-transform: uppercase;
            margin-bottom: 8px;
          }
          .hero-title {
            color: #0f172a;
            font-size: 1.85rem;
            font-weight: 750;
            line-height: 1.18;
            margin-bottom: 8px;
          }
          .hero-subtitle {
            max-width: 760px;
            color: #475569;
            font-size: 1rem;
            line-height: 1.5;
          }
          .hero-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 16px;
          }
          .hero-pill {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 999px;
            padding: 6px 11px;
            color: #334155;
            font-size: 0.88rem;
          }
          .section-title {
            color: #111827;
            font-size: 1.05rem;
            font-weight: 750;
            margin-bottom: 4px;
          }
          .section-note {
            color: #667085;
            font-size: 0.9rem;
            margin-bottom: 14px;
          }
          .status-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 20px;
          }
          .status-card {
            background: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            padding: 16px;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.035);
          }
          .status-label {
            color: #667085;
            font-size: 0.82rem;
            margin-bottom: 7px;
          }
          .status-value {
            color: #101828;
            font-size: 1rem;
            font-weight: 720;
            overflow-wrap: anywhere;
          }
          .metric-card {
            min-height: 98px;
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            background: #ffffff;
            padding: 16px 18px;
            margin-bottom: 12px;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.03);
          }
          .metric-label {
            color: #64748b;
            font-size: 0.9rem;
            margin-bottom: 8px;
          }
          .metric-value {
            color: #0f172a;
            font-size: 1.08rem;
            font-weight: 650;
            line-height: 1.2;
            overflow-wrap: anywhere;
            white-space: normal;
          }
          .sensor-panel {
            background: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            padding: 14px 16px 8px;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.03);
          }
          .sensor-row {
            margin-bottom: 14px;
          }
          .sensor-row-head,
          .sensor-meta {
            display: flex;
            justify-content: space-between;
            gap: 12px;
            align-items: center;
          }
          .sensor-name {
            color: #0f172a;
            font-weight: 680;
            font-size: 0.92rem;
          }
          .sensor-status {
            color: #475569;
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 999px;
            padding: 2px 9px;
            font-size: 0.78rem;
            font-weight: 650;
          }
          .sensor-track {
            position: relative;
            display: grid;
            grid-template-columns: 25% 40% 20% 15%;
            height: 9px;
            border-radius: 999px;
            overflow: visible;
            margin: 9px 0 7px;
            background: #f1f5f9;
          }
          .sensor-segment {
            display: block;
            height: 9px;
          }
          .sensor-segment.low {
            background: #dbeafe;
            border-radius: 999px 0 0 999px;
          }
          .sensor-segment.normal {
            background: #dcfce7;
          }
          .sensor-segment.elevated {
            background: #fef3c7;
          }
          .sensor-segment.high {
            background: #fee2e2;
            border-radius: 0 999px 999px 0;
          }
          .sensor-marker {
            position: absolute;
            top: 50%;
            width: 13px;
            height: 13px;
            border-radius: 999px;
            background: #2563eb;
            border: 2px solid #ffffff;
            box-shadow: 0 1px 4px rgba(37, 99, 235, 0.35);
            transform: translate(-50%, -50%);
          }
          .sensor-meta {
            color: #64748b;
            font-size: 0.78rem;
          }
          @media (max-width: 900px) {
            .status-grid {
              grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .hero-title {
              font-size: 1.5rem;
            }
          }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header():
    st.markdown(
        """
        <div class="hero">
          <div class="hero-kicker">AgentPV</div>
          <div class="hero-title">PV and BESS fault monitoring dashboard</div>
          <div class="hero-subtitle">
            Edge model alerts, sensor evidence, and RAG-based maintenance recommendations
            for an operator-facing renewable-energy monitoring workflow.
          </div>
          <div class="hero-pills">
            <span class="hero-pill">ONNX Runtime</span>
            <span class="hero-pill">FastAPI</span>
            <span class="hero-pill">RAG sources</span>
            <span class="hero-pill">DeepSeek / fallback</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_overview(system_id, system_type, selected_fault, latest_alert):
    latest_fault = latest_alert.get("fault_class", "No alert")
    latest_severity = latest_alert.get("severity", "n/a")
    st.markdown(
        f"""
        <div class="status-grid">
          <div class="status-card">
            <div class="status-label">Selected Asset</div>
            <div class="status-value">{html.escape(system_id)}</div>
          </div>
          <div class="status-card">
            <div class="status-label">Asset Type</div>
            <div class="status-value">{html.escape(system_type)}</div>
          </div>
          <div class="status-card">
            <div class="status-label">Demo Fault</div>
            <div class="status-value">{html.escape(selected_fault)}</div>
          </div>
          <div class="status-card">
            <div class="status-label">Latest Result</div>
            <div class="status-value">{html.escape(latest_fault)} / {html.escape(str(latest_severity).upper())}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_header(title, note):
    st.markdown(
        f"""
        <div class="section-title">{html.escape(title)}</div>
        <div class="section-note">{html.escape(note)}</div>
        """,
        unsafe_allow_html=True,
    )


def render_value_cards(items, columns=4):
    cols = st.columns(columns)
    for index, (label, value) in enumerate(items):
        with cols[index % columns]:
            st.markdown(
                textwrap.dedent(
                    f"""
                    <div class="metric-card">
                      <div class="metric-label">{html.escape(str(label))}</div>
                      <div class="metric-value">{html.escape(str(value))}</div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )


def _history_count_frame(alerts):
    fault_classes = PV_FAULTS + BESS_FAULTS
    counts = {fault_class: 0 for fault_class in fault_classes}
    for fault_class, count in alert_history_counts(alerts, limit=len(fault_classes)):
        if fault_class in counts:
            counts[fault_class] = count
    rows = [
        {"Fault Class": fault_class, "Count": counts[fault_class]}
        for fault_class in fault_classes
    ]
    return pd.DataFrame(rows).set_index("Fault Class")


def _trend_frame(alerts):
    rows = []
    for index, alert in enumerate(alerts, start=1):
        timestamp = alert.get("timestamp") or f"Alert {index}"
        severity = str(alert.get("severity", "monitor")).lower()
        rows.append(
            {
                "Alert": timestamp[:19] if isinstance(timestamp, str) else f"Alert {index}",
                "Severity Score": SEVERITY_SCORES.get(severity, 1),
            }
        )
    if not rows:
        return pd.DataFrame(columns=["Severity Score"])
    return pd.DataFrame(rows).set_index("Alert")


def _sensor_snapshot_frame(alert):
    snapshot = alert.get("sensor_snapshot", {}) if alert else {}
    system_type = alert.get("system_type", "PV") if alert else "PV"
    sensor_ranges = SENSOR_DISPLAY_RANGES.get(system_type, SENSOR_DISPLAY_RANGES["PV"])
    rows = [
        {
            "Key": label,
            "Sensor": label.replace("_", " ").title(),
            "Range Score": (float(snapshot.get(label, 0)) - min_value) / (max_value - min_value),
            "Value": float(snapshot.get(label, 0)),
            "Min": min_value,
            "Max": max_value,
        }
        for label, (min_value, max_value) in sensor_ranges.items()
        if isinstance(snapshot.get(label), (int, float))
        and not isinstance(snapshot.get(label), bool)
        and max_value > min_value
    ]
    if not rows:
        return pd.DataFrame(columns=["Sensor", "Range Score", "Value", "Min", "Max"])
    return pd.DataFrame(rows)


def render_alert_distribution_chart(alerts):
    count_frame = _history_count_frame(alerts)
    if count_frame.empty or count_frame["Count"].sum() == 0:
        st.info("No alert distribution data available.")
        return
    st.bar_chart(count_frame)


def render_fault_trend_chart(alerts):
    trend_frame = _trend_frame(alerts[-20:])
    if trend_frame.empty:
        st.info("No trend data available.")
        return
    if len(trend_frame) == 1:
        st.info("At least two alerts are needed to draw a fault trend.")
        st.dataframe(trend_frame, use_container_width=True)
        return
    st.line_chart(trend_frame)
    st.caption("Severity score: normal=0, monitor=1, warning=2, critical=3.")


def _sensor_status_label(score):
    if score < 0.25:
        return "Low"
    if score < 0.65:
        return "Normal"
    if score < 0.85:
        return "Elevated"
    return "High"


def render_sensor_state_bars(alert):
    sensor_frame = _sensor_snapshot_frame(alert)
    if sensor_frame.empty:
        st.info("No numeric sensor snapshot available.")
        return

    rows = []
    for row in sensor_frame.to_dict("records"):
        score = max(0, min(1, row["Range Score"]))
        rows.append(
            textwrap.dedent(
                f"""
                <div class="sensor-row">
                  <div class="sensor-row-head">
                    <span class="sensor-name">{html.escape(row["Sensor"])}</span>
                    <span class="sensor-status">{_sensor_status_label(score)}</span>
                  </div>
                  <div class="sensor-track">
                    <span class="sensor-segment low"></span>
                    <span class="sensor-segment normal"></span>
                    <span class="sensor-segment elevated"></span>
                    <span class="sensor-segment high"></span>
                    <span class="sensor-marker" style="left:{score * 100:.1f}%;"></span>
                  </div>
                  <div class="sensor-meta">
                    <span>{row["Value"]:.2f}</span>
                    <span>Range: {row["Min"]:.2f} - {row["Max"]:.2f}</span>
                  </div>
                </div>
                """
            ).strip()
        )

    st.markdown(
        "<div class=\"sensor-panel\">" + "\n".join(rows) + "</div>",
        unsafe_allow_html=True,
    )
    st.caption(
        "Each sensor is scaled against its own expected operating range. Low readings are "
        "shown as visible markers instead of disappearing into the center of a radar chart."
    )


def render_sensor_metrics(alert):
    render_value_cards(sensor_cards(alert))


def render_alert_summary(alert):
    if not alert:
        st.info("Use the fault simulator to generate an alert.")
        return

    render_value_cards(
        [
            ("Fault Class", alert.get("fault_class", "unknown")),
            ("Severity", alert.get("severity", "unknown").upper()),
            ("Confidence", f"{alert.get('confidence', 0):.1%}"),
            ("Model Backend", alert.get("model_backend", "unknown")),
        ]
    )

    with st.expander("Structured Alert JSON"):
        st.json(alert)


def render_incident_download(alert, recommendation):
    report = build_incident_report(alert, recommendation)
    st.download_button(
        "Download incident report",
        data=json.dumps(report, indent=2),
        file_name=f"agentpv_{alert.get('system_id', 'system')}_{alert.get('fault_class', 'alert')}.json",
        mime="application/json",
    )


def _short_text(value, max_length=140):
    text = str(value or "Not specified").strip()
    if len(text) <= max_length:
        return text
    return text[: max_length - 3].rstrip() + "..."


def _source_focus(source):
    relevance = source.get("relevance_to_agentpv")
    scope = source.get("experiment_or_scope")
    return _short_text(relevance or scope, max_length=150)


def render_knowledge_sources(recommendation):
    source_details = recommendation.get("source_details", [])
    if source_details:
        top_source = source_details[0].get("source_name", "Unknown source")
        evidence_focus = _source_focus(source_details[0])
        st.caption(
            f"{len(source_details)} reference(s) retrieved. Top match: {top_source}. "
            f"Evidence focus: {evidence_focus}"
        )

        for index, source in enumerate(source_details, start=1):
            title = source.get("document_title", "Unknown document")
            source_name = source.get("source_name", "Unknown source")
            source_url = str(source.get("source_url", ""))

            with st.container(border=True):
                st.markdown(f"**[{index}] {title}**")
                st.caption(source_name)
                st.write(f"Used for: {_source_focus(source)}")

                with st.expander("View source details"):
                    st.write(
                        f"Author / Organization: {source.get('authors', 'Not specified')}"
                    )
                    st.write(
                        f"Experiment / Project: {source.get('study_or_project', 'Not specified')}"
                    )
                    st.write(
                        f"Scope: {source.get('experiment_or_scope', 'Not specified')}"
                    )
                    st.write(
                        f"Relevance: {source.get('relevance_to_agentpv', 'Not specified')}"
                    )

                if source_url and not source_url.startswith(LOCAL_SOURCE_PREFIXES):
                    st.link_button("Open source", source_url)
        return

    sources = recommendation.get("knowledge_sources", [])
    if sources:
        st.caption(f"{len(sources)} reference title(s) returned.")
        for index, source in enumerate(sources, start=1):
            st.write(f"{index}. {source}")
    else:
        st.caption("No knowledge source was returned for this recommendation.")


def render_recommendation(alert, recommendation):
    st.markdown(
        textwrap.dedent(
            f"""
        <div style="border:1px solid #dbeafe;background:#f8fbff;padding:18px 20px;border-radius:10px;margin:6px 0 16px;">
          <div style="color:#0f172a;font-size:1.16rem;font-weight:720;line-height:1.4;">
            {html.escape(recommendation.get('recommended_action', 'No action recommended'))}
          </div>
        </div>
        """
        ),
        unsafe_allow_html=True,
    )

    render_value_cards(
        [
            ("Urgency", recommendation.get("urgency", "unknown").upper()),
            ("Confidence", recommendation.get("confidence", "low").upper()),
            ("LLM Backend", recommendation.get("llm_backend", "unknown")),
        ],
        columns=3,
    )

    backend = recommendation.get("llm_backend")
    if backend in FALLBACK_BACKENDS:
        st.info(
            "Safe fallback recommendation was used. This is expected in latency mode "
            "when the LLM is slow or returns invalid JSON. Enable Real LLM demo mode "
            "to wait longer for DeepSeek."
        )
        if recommendation.get("llm_error"):
            st.caption(f"Fallback reason: {recommendation.get('llm_error')}")
        elif recommendation.get("error"):
            st.caption(f"Fallback reason: {recommendation.get('error')}")
    elif backend:
        st.success("Real LLM response is displayed.")

    render_incident_download(alert, recommendation)

    with st.expander("Reasoning Trace", expanded=True):
        for step in recommendation.get("reasoning_trace", []):
            st.write(f"- {step}")

    st.markdown("**Knowledge Sources**")
    with st.container(border=True):
        render_knowledge_sources(recommendation)


def render_recent_alert(alert):
    severity = alert.get("severity", "monitor")
    marker = SEVERITY_COLORS.get(severity, "#64748b")
    st.markdown(
        textwrap.dedent(
            f"""
        <div style="padding:14px 15px;margin:10px 0;background:#ffffff;border:1px solid #e5e7eb;border-radius:10px;box-shadow:0 1px 2px rgba(16,24,40,0.03);">
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:5px;">
            <span style="width:8px;height:8px;border-radius:50%;background:{marker};display:inline-block;"></span>
            <span style="font-weight:720;color:#0f172a;">{html.escape(alert.get('fault_class', 'Unknown'))}</span>
          </div>
          <div style="color:#64748b;font-size:0.86rem;">Severity: {html.escape(severity.upper())} | Confidence: {alert.get('confidence', 0):.1%}</div>
          <div style="color:#64748b;font-size:0.86rem;">Requested: {html.escape(alert.get('requested_fault_class', 'n/a'))}</div>
          <div style="color:#94a3b8;font-size:0.82rem;margin-top:4px;">{html.escape(alert.get('timestamp', '')[:19])}</div>
        </div>
        """
        ),
        unsafe_allow_html=True,
    )


render_global_styles()
render_page_header()


with st.sidebar:
    st.header("System Controls")

    system_type = st.selectbox("System Type", SYSTEM_TYPES)
    available_systems = SYSTEM_OPTIONS_BY_TYPE.get(system_type, SYSTEM_OPTIONS)
    previous_system_id = st.session_state.get("selected_system_id")
    if previous_system_id not in available_systems:
        st.session_state["selected_system_id"] = available_systems[0]
        previous_system_id = available_systems[0]
    system_index = (
        available_systems.index(previous_system_id)
        if previous_system_id in available_systems
        else 0
    )
    system_id = st.selectbox(
        "Select System",
        available_systems,
        index=system_index,
        key="selected_system_id",
    )
    selected_fault = st.selectbox("Fault Type", PV_FAULTS if system_type == "PV" else BESS_FAULTS)
    st.caption("Suggested portfolio demo cases: " + ", ".join(DEMO_FAULTS[system_type]))

    if st.button("Inject Fault", type="primary"):
        with st.spinner("Simulating a held-out test window and processing the alert..."):
            try:
                result = get_json(
                    f"{EDGE_API}/simulate/{system_id}",
                    params={"fault_class": selected_fault},
                    timeout=DASHBOARD_REQUEST_TIMEOUT_SECONDS,
                )
                st.session_state["last_alert"] = result
                if result.get("agent_recommendation"):
                    st.session_state["recommendation"] = result["agent_recommendation"]
                else:
                    st.session_state.pop("recommendation", None)
                st.success("Fault injected successfully.")
                st.rerun()
            except Exception as exc:
                st.error(f"Simulation failed: {exc}")

    st.divider()
    st.subheader("System Health")
    try:
        edge_health = get_json(f"{EDGE_API}/health", timeout=DEFAULT_HTTP_TIMEOUT_SECONDS)
        agent_health = get_json(f"{AGENT_API}/health", timeout=DEFAULT_HTTP_TIMEOUT_SECONDS)
        st.success(f"Edge Service: {edge_health.get('status', 'unknown')}")
        st.success(f"Agent Service: {agent_health.get('status', 'unknown')}")

        llm_status = agent_health.get("llm_status", {})
        if agent_health.get("llm_available"):
            st.caption(f"LLM: {llm_status.get('provider', 'unknown')} {llm_status.get('model', '')}")
        else:
            st.caption(f"LLM fallback: {llm_status.get('reason', 'unavailable')}")
    except Exception as exc:
        st.warning(f"Services unreachable: {exc}")


alerts = []
all_alerts = []
history_error = None
try:
    alerts = fetch_alert_history(system_id)
    all_alerts = fetch_all_alert_history(limit_per_system=50)
except Exception as exc:
    history_error = exc

latest_alert = get_latest_alert(alerts, system_id, system_type, all_alerts)
render_status_overview(system_id, system_type, selected_fault, latest_alert)

col1, col2 = st.columns(2)

with col1:
    render_section_header(
        "Recent Alerts",
        "Latest edge predictions across monitored PV and BESS assets.",
    )
    if history_error:
        st.warning(f"Cannot fetch alert history: {history_error}")
    elif all_alerts:
        visible_alerts = list(reversed(all_alerts[-2:]))
        older_alerts = list(reversed(all_alerts[:-2]))

        for alert in visible_alerts:
            render_recent_alert(alert)

        if older_alerts:
            with st.expander(f"Show {len(older_alerts)} older alert(s)"):
                for alert in older_alerts[:18]:
                    render_recent_alert(alert)
    else:
        st.info("No recent alerts yet. Inject a PV or BESS fault to start the live history.")

    if all_alerts:
        st.divider()
        st.caption("Fault trend")
        render_fault_trend_chart(all_alerts)


with col2:
    render_section_header(
        "AI Agent Recommendation",
        "Maintenance recommendation grounded in alert evidence, retrieval, and tool checks.",
    )
    real_llm_demo = st.checkbox(
        "Real LLM demo mode",
        value=False,
        help="Wait longer for the configured LLM so the page can show a real provider response. Keep this off for latency benchmarks.",
    )

    if "last_alert" in st.session_state and st.session_state["last_alert"]:
        alert_data = st.session_state["last_alert"].get("alert", {})
        render_alert_summary(alert_data)

        if st.button("Get Recommendation"):
            with st.spinner("Agent analyzing fault..."):
                try:
                    params = {"llm_timeout": DEMO_LLM_TIMEOUT_SECONDS} if real_llm_demo else None
                    timeout = DASHBOARD_REQUEST_TIMEOUT_SECONDS
                    response = requests.post(
                        f"{AGENT_API}/recommend",
                        json=alert_data,
                        params=params,
                        timeout=timeout,
                    )
                    response.raise_for_status()
                    st.session_state["recommendation"] = response.json()
                except Exception as exc:
                    st.error(f"Agent request failed: {exc}")

        if "recommendation" in st.session_state:
            rec = st.session_state["recommendation"]
            render_recommendation(alert_data, rec)
    else:
        st.info("Use the fault simulator to generate an alert.")


render_section_header(
    "Latest Sensor Evidence",
    "Sensor values are read from the latest structured alert for presentation-ready evidence.",
)
if latest_alert:
    render_sensor_metrics(latest_alert)
    st.caption("Sensor operating range")
    render_sensor_state_bars(latest_alert)
    st.caption(
        "Metrics are taken from the latest structured alert rather than randomly generated dashboard values."
    )
else:
    st.info("Generate an alert to view sensor evidence.")


render_section_header(
    "Alert History",
    "Distribution across all PV and BESS fault classes in the current demo session.",
)
if history_error:
    st.info("Connect to the edge service to view historical data.")
elif all_alerts:
    st.caption("All PV and BESS fault classes are shown on the x-axis; injected faults increase their counts.")
    render_alert_distribution_chart(all_alerts)
else:
    st.info("No injected alerts yet. Inject a PV or BESS fault to populate the history chart.")

st.divider()
st.caption(f"AgentPV demo dashboard | Last refreshed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
