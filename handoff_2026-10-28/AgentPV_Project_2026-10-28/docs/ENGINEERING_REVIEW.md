# Engineering Review Notes

This document summarizes the software-engineering cleanup applied to AgentPV
while keeping the original product behavior unchanged.

## Scope

The goal was to make the repository easier to understand, run, review, and
discuss in software engineering or AI application development interviews.
No new business features were added.

## Changes Made

### Shared Domain Constants

Fault classes, feature columns, system types, dataset defaults, and timeout
values were centralized in `common/constants.py`.

Why this matters:

- Reduces duplicated mappings across data generation, edge inference, and UI.
- Makes the PV/BESS taxonomy easier to audit.
- Lowers the risk that one service silently uses a different class order.

### Edge Service Cleanup

The edge API now uses shared constants and helper functions for alert handling.
Demo-window selection uses a stable hash instead of Python's process-dependent
`hash()` behavior.

Why this matters:

- Keeps demo behavior reproducible.
- Makes alert history logic easier to test and maintain.
- Replaces hidden magic behavior with explicit names.

### Cloud Agent Cleanup

Recommendation generation was extracted into a helper function, and batch
recommendation now calls that helper directly instead of reusing a FastAPI route
function with request-specific defaults.

Why this matters:

- Separates API routing from business logic.
- Makes future testing easier.
- Avoids subtle bugs caused by passing FastAPI `Query` objects into internal
Python calls.

### Dashboard Cleanup

The dashboard now uses shared constants for selectable fault classes, system
types, timeout values, and backend labels. Repeated UI rendering logic was moved
into small helper functions.

Why this matters:

- Makes the Streamlit code easier to scan.
- Keeps UI options aligned with backend taxonomy.
- Fixes dashboard metrics so they read alert history from the service instead
of relying on missing session state.

### Lightweight Verification

Two verification entry points were added:

```powershell
python scripts\smoke_check.py
python -m unittest discover tests
```

Why this matters:

- A reviewer can quickly check that key project files, knowledge-base entries,
  and domain contracts are present.
- The tests document important assumptions such as 12 classes, 50-step windows,
  8 input features, and severity mapping behavior.
- These checks are small enough to run before a demo or interview.

### Repository Hygiene

The repository now includes:

- `README.md` optimized for quick recruiter and interviewer review.
- `docs/` for deeper technical documentation.
- `CONTRIBUTING.md`, `CHANGELOG.md`, and MIT `LICENSE`.
- `.env.example` for safe configuration without exposing secrets.
- `.gitignore` rules for local environments, cache files, logs, and generated
  data artifacts.

Why this matters:

- Makes the project look maintained instead of one-off coursework.
- Keeps sensitive and machine-specific files out of GitHub.
- Gives technical reviewers a predictable open-source style layout.

## Verification Result

The following checks passed locally:

```powershell
python scripts\smoke_check.py
python -m unittest discover tests
```

Smoke check result:

- Required repository files are present.
- Core domain contracts are valid.
- Knowledge base loads with 45 entries.
- Optional runtime artifacts are present.

Unit test result:

- 4 tests passed.

## Remaining Engineering Limitations

These are intentionally left as future improvements because they would require
larger structural changes:

- The project is not yet packaged as an installable Python package.
- Several scripts still assume execution from the repository root.
- End-to-end API tests are not included because they require starting multiple
  services and optionally calling an external LLM.
- Large generated data and model artifacts should be handled carefully when
  uploading to GitHub, using regeneration scripts, Git LFS, or release assets if
  needed.
