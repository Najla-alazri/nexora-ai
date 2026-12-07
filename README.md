# NEXORA AI
**Predict. Investigate. Simulate. Decide.**

A CPU-only, AI-assisted operational decision intelligence **research prototype**. Explore historical service telemetry, review root-cause evidence, simulate interventions and record a human decision with an executive PDF. Not a production monitoring system, outage predictor, or validated financial model.

| Explore | Evidence |
|---|---|
| [Architecture](docs/architecture.md) | [Reproducible demonstration](docs/demo-guide.md) |
| [Case study](docs/portfolio-case-study.md) | [External research report](docs/phase7-research-report.md) |
| [Security review](docs/security-review.md) | [Release checklist](docs/release-checklist.md) |

## Quick start
Python 3.12. Windows: run INSTALL.bat then START_NEXORA.bat for loopback local mode. For public-mode synthetic demo:
```bash
python -m venv .venv
# Activate the virtual environment for your OS.
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```
Choose a story in the sidebar, then follow **Investigate this example → Continue to compare solutions → Compare solutions → Continue to decision → Record decision and create report**. Optional Arabic explanations are in the sidebar. The previous technical Executive Workspace remains available in loopback local mode. [Guided UX](docs/guided-ux.md). No secrets or paid APIs. Default navigation exposes only synthetic Executive Center and Research Archive. Local mode (NEXORA_LOCAL_DATA=1) is for loopback only. Do not enter confidential data. Public deployment is prepared, not published.

## What it does
```mermaid
flowchart LR
 A[Observe] --> B[Human review]
 B --> C[RCA evidence]
 C --> D[Optional forecast]
 C --> E[What-if simulation]
 D --> E
 E --> F[Human decision]
 F --> G[PDF + JSON]
```
- Historical RCA hypotheses with evidence and abstention; not causal proof.
- Chronological utilization forecasting, drift review and empirical uncertainty.
- Dependency-aware what-if simulation, explicit OMR contribution exposure, costs and feasibility.
- Session-local decision evidence and reproducible research archive.

## Measured research (not operational reliability)
| Study | Result | Important limitation |
|---|---|---|
| RCAEval Phase 2 | 125 RE1-OB cases, 262,603 observations | Injection proxy labels |
| Adaptive forecasting | 60 synthetic series, 99,000 forecast points, 16.08% lower aggregate MAE vs persistence | Adaptive coverage 87.83%, below 90% target |
| Phase 7 external evaluation | 120 cases, 840 case-method records, exact offline repetition | Fusion Top-1 30% / 36.67%; proxy alert precision 2.99% / 4.79% |
Negative results retained. Phase 7 uses recordings unused in earlier tuning, from previously seen benchmark systems, not independent production validation. No measured business savings or autonomous remediation.
## Test and reproduce
```bash
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m pytest -q -rs
python -m scripts.demo_portfolio
```
[Verified Phase 7 run](https://github.com/Najla-alazri/nexora-ai/actions/runs/47091880296) · [Frozen results](experiments/phase7_external_summary.json) · [GitHub Actions](https://github.com/Najla-alazri/nexora-ai/actions).
## Technology and provenance
Python, pandas, NumPy, scikit-learn, Streamlit, Plotly, ReportLab, pytest, Playwright and GitHub Actions. Original code MIT licensed; see DATA_SOURCES.md for third-party dataset provenance. Personal project by Najla Alazri, AI-assisted development. See PROJECT_STATUS.md for review gate. No release tag or hosted URL until approved and verified.

<details>
<summary>Historical implementation and research notes (retained)</summary>

## Historical README
**Predict. Investigate. Simulate. Decide.**

Explainable operational intelligence and decision support. The default Investigation Workspace supports human-reviewed historical investigations, not production monitoring. No APIs or paid services required.

```mermaid
graph LR
 A[Synthetic or CSV telemetry] --> B[Validation]
 B --> C[Chronological calibration]
 C --> D[Threshold / Robust Z / Isolation Forest]
 D --> E[Streamlit evidence and export]
```

## Run locally (Python 3.12)
Windows: run INSTALL.bat then START_NEXORA.bat. Alternatively create a venv and install `requirements-dev.txt`, then run `python -m streamlit run app.py`. Test with `python -m pytest -q -rs`. Codespaces is optional; confirm remaining included quota before using it, never enable billing. Community Cloud entrypoint: `app.py` (deployment not verified).

## Method
First third per service calibrates each model; remaining observations are scored. Robust Z uses median and scaled MAD. Fixed thresholds are illustrative. Isolation Forest is CPU-only and seeded. Metric deviations are supporting evidence, not causal proof. CSV requires clean initial calibration and at least 60 observations per service. Synthetic labels are used only for evaluation. This describes the synthetic/CSV Operations Center; the separate Research Lab uses a different wide-metric benchmark protocol.

## Research Lab — Phase 2
Open Research Lab in the Streamlit sidebar to view the bundled measured summary (125 RE1-OB cases, 75/25/25 split). For case-level filters, run `python -m scripts.run_full_benchmark` or use the CI artifact `case-results.csv`. See [protocol](docs/full-benchmark.md) and [integrity review](docs/research-integrity.md). Results are pre/post-injection proxy classification, not RCA accuracy or production outage detection.

## Root Cause Intelligence — Phase 3
Open Root Cause Intelligence in the Streamlit sidebar. Investigate a synthetic case or wide CSV with a known onset, inspect ranked evidence and an interactive graph, and compare the bundled measured RE1-OB results. Metric severity is the simple comparator; graph-assisted is experimental and did not outperform it on the held-out case split. See [RCA protocol](docs/rca.md). This is not a causal or end-to-end detection claim.

## Roadmap
Phase 2: merged. Phase 3: merged as a human-assisted research prototype. Phase 4: digital twin, intervention comparison and financial exposure in OMR. Later: forecasting, reports and research evaluation. See PROJECT_STATUS.md.

Author: Najla Alazri. Existing repository MIT license applies to original code.

## Automatic Incident Center
Historical replay with automatic triggers, incident grouping, fixed-window RCA, and metric evidence. See [frozen E2E protocol](docs/e2e.md). No live monitoring or production validation.

The frozen automatic replay evaluated 250 RE1-OB/RE1-SS cases. External RE1-SS new-episode detection was 10.4%, severity Top-1 was 7.2%, and all cases had pre-injection proxy alerts. This is a negative research result; do not use for autonomous operations. The known-onset RCA benchmark is separate. The Incident Center displays the measured summary and its limitations offline.

## Incident Intelligence V2 (experimental)
Open the separate V2 page to replay the development-locked hybrid detector, inspect explicit confirmation/recovery events and compare measured V1/V2 results. V2 remains a research candidate, not an operational upgrade. See [V2 protocol and results](docs/incident-v2.md). No automatic remediation.

## Adaptive Incident Intelligence V3 (research)
Compare past-only fixed and rolling Z scores with robust change detection, service-scoped episodes and ambiguity abstention. Development diagnostics and locked RE2-OB evaluation are in [V3 protocol](docs/incident-v3.md). The adaptive candidate has a high false-event burden and is not approved for operations; the separate V3 page displays measured comparisons and historical replay. V1/V2 preserved.

## Evidence Fusion & Alert Validation (research)
A development-locked empirical two-of-three service evidence rule, persistence and notification deduplication, evaluated with one-to-one injection matching and pooled pre-injection false notifications/hour. The frozen RE2-SS result detects all injected cases within the matching window but does not reduce alert burden vs Fixed Z. Not approved for operational use. See [protocol and results](docs/evidence-fusion.md), [development snapshot](experiments/fusion_development_summary.json) and [holdout snapshot](experiments/fusion_holdout_summary.json). Previous engines and results retained; no new application page in this increment.

## Human-in-the-loop workspace
Start app.py, choose an observed candidate, enter reviewer identifier and reason, confirm/dismiss/defer, then record bounded RCA evidence and a human disposition. Export the session-local audit JSON before leaving. Research pages are grouped separately, with a read-only Research Archive. No automatic remediation or production claims. See [workflow and research integrity review](docs/human-in-the-loop.md).

## Digital Twin & Decision Lab — Phase 4
Compare dependency-aware what-if scenarios with editable assumptions, modeled OMR contribution exposure and intervention costs, sensitivity ranges and a recorded human decision. Optional link to an investigation from the same session. Illustrative only; no actual financial loss or action execution. [Model and limitations](docs/digital-twin.md).

## Advanced Decision Lab
Edit a bounded JSON scenario template for custom DAGs, concurrent faults, business streams, intervention plans and operational constraints. Compare feasible Pareto trade-offs, break-even and sensitivity; record a human decision and export an executive report. [Model and validation](docs/advanced-twin.md). Illustrative only; no automatic actions.

## Predictive Intelligence — Phase 5
Causal historical utilization forecasts, empirical horizon-specific intervals, threshold warnings, fixed synthetic walk-forward comparison and reviewed scenario bridge to Advanced Decision Lab. [Protocol and limitations](docs/predictive.md). No outage prediction or real financial claims.

## Adaptive Forecasting & Risk Intelligence
Separate adaptive page with seasonal naive, matured-error model selection, drift review and conditional lower/point/upper Digital Twin scenarios. See [locked synthetic protocol](docs/adaptive-forecast.md). No operational prediction or financial probability claims.

## Executive Center — Phase 6
Default public-demo entrypoint combines observed telemetry, human review, RCA evidence, reviewed onset or forecast scenarios, feasible decisions and in-memory PDF/JSON export. Use synthetic data only on shared hosts. Local opt-in `NEXORA_LOCAL_DATA=1` restores all legacy pages; Windows launcher binds to loopback. [Product quality and privacy](docs/product-quality.md).

## Phase 7 — preregistered research evaluation
[Protocol](docs/phase7-protocol.md) and [machine-readable lock](experiments/phase7_protocol.json) were committed before opening RE2-TT and RE3-SS telemetry. Frozen metrics-only ablations and paired cluster bootstrap comparisons, with unsupported cases retained and an offline repeatability check. Same benchmark family, not independent production validation. [Verified run](https://github.com/Najla-alazri/nexora-ai/actions/runs/47091880296): 120/120 cases, 172,920 rows, 840 case-method records; offline byte-for-byte repeatability passed. Fusion Top-1 30.00% / 36.67% but precision 2.99% / 4.79% and high alert burden. See the [full research report](docs/phase7-research-report.md) and [complete summary](experiments/phase7_external_summary.json). Both cohorts are now exposed. No autonomous operational approval.

</details>
