# NEXORA AI — Operational Decision Intelligence
## Problem
Operational teams need to investigate anomalies and compare interventions while keeping evidence, assumptions and decisions distinguishable. A dashboard alone cannot establish causal failure or business loss.
## Solution
NEXORA is a personal, CPU-only research prototype integrating human-reviewed RCA, past-only forecasting, dependency-aware what-if analysis and executive reporting. The fictional demo illustrates service saturation and OMR contribution exposure; it is not connected to an employer or production system.
## Engineering and research
Python, Streamlit, pandas, NumPy, scikit-learn, Plotly, ReportLab, GitHub Actions, pytest and Chromium. Frozen experiments compare simple statistical baselines, with chronological boundaries, explicit abstention, ablations, paired bootstrap and versioned outcomes. AI-assisted development was used; claims should reflect the owner's actual contribution and understanding.
## Verified evidence
- Phase 2: 125 RCAEval RE1-OB cases, 262,603 metric observations; distinct known-onset RCA and automatic detection protocols.
- Phase 5: 60 fresh synthetic series, 99,000 forecast-point evaluations across five methods. Adaptive MAE 5.5885 vs Last Value 6.6595 percentage points (16.08% lower); empirical coverage 87.83% vs 90.44%, below 90% target for Adaptive.
- Phase 7: 120 previously unused RCAEval recordings, 172,920 rows and 840 case-method evaluations; exact same-runner offline repetition. Fusion Top-1 30.00% and 36.67%; proxy precision 2.99% and 4.79%. High alert burden and uncertain paired improvements preclude autonomous use.
- Phase 6: real Chromium investigation-to-PDF journey, session clearing and isolation validated. Phase 8 final verification documented in release PR.
## What changed because of the research
Known-onset ranking was substantially easier than automatic detection. Negative automatic alert results motivated a human confirmation gate instead of unsupported automation. Synthetic forecast gains did not guarantee interval coverage. Financial outcomes are conditional assumptions, not demonstrated savings.
## Demo narrative
Load guided demo, confirm a fictional observation, inspect the RCA hypotheses or abstention, compare OMR scenarios, record a deferral, download PDF/JSON, then open the Research Archive. The reproducible demo script generates a fixed analytical summary; time and random audit identifiers differ.
## Next steps
Independent operational validation, genuinely new cohorts, healthy-only monitoring, human usability studies, authenticated access and a calibrated business model are required before real operational use. No employer endorsement or production claim.
