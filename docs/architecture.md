# NEXORA AI — architecture
**Research prototype | CPU-only | Python 3.12**
```mermaid
flowchart TD
  A[Synthetic historical telemetry] --> V[Validation and source fingerprint]
  L[Local opt-in CSV] --> V
  V --> H[Explicit human review]
  H --> R[Bounded RCA evidence and abstention]
  R --> F[Optional past-only adaptive utilization forecast]
  R --> T[Reviewed scenario assumptions]
  F --> T
  T --> D[Dependency what-if simulation and feasibility]
  D --> J[Human decision or defer]
  J --> X[In-memory PDF and JSON evidence]
  B[Versioned benchmark snapshots] --> Q[Read-only Research Archive]
```
| Layer | Implementation | Boundary |
|---|---|---|
| Navigation | app.py, Executive Center, Research Archive | Synthetic-only default; local mode restores legacy tools |
| Input | src/telemetry.py, src/product.py | Bounded local CSV, fingerprint |
| Investigation | src/investigation.py, src/rca.py | Confirmed review, cutoff-bounded evidence, no causal proof |
| Forecast | src/predictive.py, src/adaptive_forecast.py | Matured residuals, drift heuristic, threshold paths not probabilities |
| Simulation | src/digital_twin.py, src/advanced_twin.py | Assumed topology and loss, OMR exposure, constraints and Pareto trade-offs |
| Decision | src/product.py, src/executive_pdf.py | Recorded reviewer, no execution, session-local digest |
| Research | experiments/, scripts/, docs/ | Frozen protocols and measured results, offline repeatability |
Public runtime reads bundled snapshots and generates fictional telemetry. It does not download benchmark datasets, require credentials, call paid AI APIs, or write a persistent database. Research runners are separate offline/CI processes that may download pinned public benchmark data. SHA-256 audit records detect internal inconsistencies, not authenticated identity or trusted timestamps. The executive workflow compares reviewed scenarios, not guaranteed operational outcomes.
