# Realism Upgrade Notes

This document records the practical changes that make AgentPV feel more like a
real AI application rather than only a classroom model demo.

## What Was Improved

### 1. Dashboard Metrics Use Alert Evidence

The dashboard previously displayed randomly generated metric values. That made
the UI visually active, but it was not connected to the actual alert being
shown.

The dashboard now displays sensor evidence from the latest structured alert:

- PV examples: irradiance, temperature, voltage, and power
- BESS examples: temperature, SOC, internal resistance, and capacity

This is more realistic because an operator recommendation should be connected
to the evidence that triggered the alert.

### 2. Edge-to-Agent Recommendation Is Preserved

When the edge service simulates a fault, it already forwards the alert to the
cloud agent. The dashboard now keeps that returned recommendation in session
state when it is available.

This makes the demo flow more natural:

1. Select a fault case.
2. Inject the fault.
3. Inspect the alert and recommendation.
4. Open the reasoning trace and knowledge sources.

The manual `Get Recommendation` button still remains useful when the user wants
to re-run the agent or toggle real LLM demo mode.

### 3. Recommended Demo Faults Are Visible

The sidebar now shows suggested demo fault cases for PV and BESS. These cases
are useful for portfolio screenshots because they usually produce visible
sensor evidence and meaningful maintenance recommendations.

### 4. Recommendation View Is Evidence-First

The recommendation panel now shows a compact alert summary instead of placing
raw JSON directly in the main view. The raw alert is still available in an
expander for technical inspection.

The panel also includes:

- urgency, confidence, and backend status as metrics;
- expanded reasoning trace and knowledge source sections;
- a downloadable JSON incident report containing the alert, recommendation,
  reasoning trace, and source evidence.

This makes the demo closer to an operator support tool: the user can inspect
why the recommendation was produced and export the incident for review.

## Why This Helps the Portfolio

These changes make the project easier for recruiters and interviewers to
understand in less than a minute:

- The UI looks like an operator-facing workflow.
- Metrics are tied to actual model output.
- Recommendations are tied to exportable incident evidence.
- The system boundary between edge inference and cloud reasoning is clearer.
- Fallback behavior is easier to explain as a reliability feature.

## Remaining Realism Gaps

The project is still a prototype. The most important future improvements are:

- validate the classifier on real PV/BESS field data;
- persist alert history in a small database instead of in-memory lists;
- add authentication and audit logs for operator actions;
- add downloadable incident reports for each recommendation;
- add a small real-data demo mode using an open PV dataset if licensing allows.

These gaps should be described as future work, not hidden.
