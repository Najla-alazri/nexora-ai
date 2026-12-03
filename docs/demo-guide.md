# Reproducible portfolio demonstration
## Interactive walkthrough (about 2–3 minutes of presentation)
Start with Executive Center in synthetic-only mode. Click Load guided demo in the sidebar; fictional notes are prefilled, not decisions executed automatically. Submit Record review and investigate if confirmed. Explain the leading hypotheses or abstention and evidence cutoff. Submit Compare conditional plans with fictional Database, 30% lost capability, 600 OMR/hour and 200 OMR budget assumptions. Read the plan table and constraints, choose Defer decision and generate PDF. Download PDF and JSON. Open Research Archive and select Phase 7 — external ablations to show negative findings and reproducibility. Clear executive session. Do not enter real identifiers. This is a recording script, not a recorded video.
## Reproduce without browser
```bash
python -m pip install -r requirements.txt
python -m scripts.demo_portfolio
```
Artifacts in ignored data/processed/portfolio-demo/: executive-brief.pdf, decision.json and analytical-summary.json. The last contains source fingerprint, hypothesis ranking, comparison and decision; repeating in the same environment must match byte-for-byte. PDF/JSON include timestamps and generated case IDs and are not expected to match byte-for-byte. No network access during demo computation. For browser: run app.py on loopback and install Playwright/Chromium; python -m scripts.portfolio_browser. See workflow for exact sequence. Separate research benchmark requires pinned dataset downloads and environment, not part of live demo.
