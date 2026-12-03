# NEXORA AI
**Predict. Investigate. Simulate. Decide.**

Explainable operational intelligence and decision support. Phase 1 is a synthetic and CSV replay operations center, not production monitoring. No APIs or paid services required.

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
First third per service calibrates each model; remaining observations are scored. Robust Z uses median and scaled MAD. Fixed thresholds are illustrative. Isolation Forest is CPU-only and seeded. Metric deviations are supporting evidence, not causal proof. CSV requires clean initial calibration and at least 60 observations per service. Synthetic labels are used only for evaluation. No real benchmark results yet.

## Roadmap
Phase 2: RCAEval adapter and incident-level evaluation. Phase 3: graph RCA. Phase 4: digital twin, intervention comparison and financial exposure in OMR. Later: forecasting, reports and research evaluation. See PROJECT_STATUS.md.

Author: Najla Alazri. Existing repository MIT license applies to original code.
