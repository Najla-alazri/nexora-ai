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
    "Forecasting — fixed synthetic stress test":"predictive_summary.json",
    "Adaptive forecasting — development":"adaptive_development_summary.json",
    "Adaptive forecasting — frozen synthetic holdout":"adaptive_holdout_summary.json",
}
st.title("NEXORA AI | Research Archive")
st.warning("Negative results retained. Automatic incident detection is not approved for operational use. Cohorts and metric definitions differ; do not rank methods across studies as if they share a test set.")
if (ROOT/"phase7_external_summary.json").exists():
    SOURCES["Phase 7 — external ablations"]="phase7_external_summary.json"
name=st.selectbox("Experiment",list(SOURCES),key="archive_experiment")
payload=json.loads((ROOT/SOURCES[name]).read_text(encoding="utf-8"))
st.caption(f"Recorded source commit: {payload['source_commit']}")
st.markdown(f"[Verified GitHub Actions run](https://github.com/Najla-alazri/nexora-ai/actions/runs/{payload['source_run']})")
st.json(payload["metadata"])
table=pd.DataFrame(payload["summary"])
st.dataframe(table,hide_index=True)
st.download_button("Export recorded experiment",json.dumps(payload,indent=2),"nexora-research.json","application/json")
if name=="Phase 7 — external ablations":
    st.caption("Frozen Phase 7 results; same benchmark family, not an independent production validation.")
    cohort=st.selectbox("External cohort",sorted(table.dataset.unique()),key="phase7_cohort")
    st.success("Verified offline reproduction: summary, case-level results and provenance matched byte-for-byte.")
    st.markdown("[Full research report](https://github.com/Najla-alazri/nexora-ai/blob/feature/phase-7-research/docs/phase7-research-report.md)")
    st.caption("Fusion led Top-1 on both cohorts but proxy alert precision remained below 5%. No autonomous operational approval.")
    st.subheader("Paired cluster bootstrap differences (fusion minus comparator)")
    intervals=pd.DataFrame(payload["contrasts"])
    comparator=st.selectbox("Comparator",["All comparators",*sorted(intervals.comparator.unique())],key="phase7_comparator")
    visible=intervals[intervals.dataset.eq(cohort)]
    if comparator!="All comparators":
        visible=visible[visible.comparator.eq(comparator)]
    st.dataframe(visible,hide_index=True)
    st.caption("Detection, Top-1 and precision differences are fractions; false_per_hour is notifications/hour.")
    st.subheader("Failure analysis")
    failures=pd.DataFrame(payload["failures"])
    st.dataframe(failures[failures.dataset.eq(cohort)],hide_index=True)
    st.caption("Intervals are descriptive; related recordings and small cluster counts limit inference. No post-test tuning.")
else:
    st.caption("Historical result snapshots. Their original cohort-exposure statements are dated to the experiment.")
with st.expander("Phase 7 frozen protocol"):
    st.json(json.loads((ROOT/"phase7_protocol.json").read_text(encoding="utf-8")))
    st.markdown("[Preregistered method and limitations](https://github.com/Najla-alazri/nexora-ai/blob/1745db40da1e0595783cfbe02a5d6b49071234dc/docs/phase7-protocol.md)")
    if "Phase 7 — external ablations" not in SOURCES:
        st.info("No verified Phase 7 result snapshot bundled yet.")
