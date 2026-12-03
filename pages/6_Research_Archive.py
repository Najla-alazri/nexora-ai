"""Read-only consolidated measured snapshots; never compare incompatible protocols as one score."""
import json
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT=Path(__file__).resolve().parents[1]/"experiments"
SOURCES={
    "Phase 2 — row-level detection":"re1ob_verified_summary.json",
    "Known-onset RCA":"re1ob_rca_summary.json",
    "V1 automatic replay":"re1_e2e_summary.json",
    "V2 development":"v2_development_summary.json",
    "V2 frozen holdout":"v2_holdout_summary.json",
    "V3 development":"v3_development_summary.json",
    "V3 frozen holdout":"v3_holdout_summary.json",
    "Evidence fusion development":"fusion_development_summary.json",
    "Evidence fusion frozen holdout":"fusion_holdout_summary.json",
}
st.title("NEXORA AI | Research Archive")
st.warning("Negative results retained. Automatic incident detection is not approved for operational use. Cohorts and metric definitions differ; do not rank methods across studies as if they share a test set.")
name=st.selectbox("Experiment",list(SOURCES),key="archive_experiment")
payload=json.loads((ROOT/SOURCES[name]).read_text(encoding="utf-8"))
st.caption(f"Recorded source commit: {payload['source_commit']}")
st.markdown(f"[Verified GitHub Actions run](https://github.com/Najla-alazri/nexora-ai/actions/runs/{payload['source_run']})")
st.json(payload["metadata"])
table=pd.DataFrame(payload["summary"])
st.dataframe(table,hide_index=True)
st.download_button("Export recorded experiment",json.dumps(payload,indent=2),"nexora-research.json","application/json")
st.caption("RE2-TT and RE3 remain unused in this project. No new benchmark or parameter selection in the manual workflow.")
