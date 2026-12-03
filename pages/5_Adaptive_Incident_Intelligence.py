"""Historical replay and locked research comparisons; no operational claims."""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.incidents_v3 import METHODS, Policy, prepare, replay
from src.rca import synthetic_case

ROOT=Path(__file__).resolve().parents[1]/"experiments"
st.set_page_config(page_title="Adaptive Incident Intelligence | NEXORA AI",layout="wide")
st.title("NEXORA AI | Adaptive Incident Intelligence V3")
st.warning("Research preview: high false-event burden. No detector is approved for autonomous operations.")
lock=json.loads((ROOT/"v3_policy_lock.json").read_text(encoding="utf-8"))
source=st.sidebar.radio("Source",["Synthetic replay","Wide telemetry CSV"],key="v3_source")
if source=="Synthetic replay":
    scenario=st.sidebar.selectbox("Scenario",["Database saturation","CPU overload","Memory pressure","Network latency","Normal"],key="v3_scenario")
    frame,_,_=synthetic_case(scenario)
    cadence=60
    st.info("Synthetic minute-level demonstration; the benchmark uses one-second continuity.")
else:
    upload=st.sidebar.file_uploader("Wide CSV with Unix-second time and service_metric columns",type=["csv"])
    if upload is None:
        st.info("Upload more than 120 observations; no ground truth required.")
        st.stop()
    if upload.size>10_000_000:
        st.error("CSV exceeds 10 MB.")
        st.stop()
    try:
        frame=pd.read_csv(upload)
    except (ValueError,TypeError) as exc:
        st.error(str(exc))
        st.stop()
    cadence=st.sidebar.number_input("Maximum sampling gap (seconds)",1,300,1)
method=st.sidebar.selectbox("Locked method",METHODS,index=2,key="v3_method")
policy=Policy(**lock["policies"][method])
st.caption(f"Development-locked threshold {policy.threshold:g}; confirmation {policy.persistence} readings. Scores are evidence, not probabilities.")
try:
    prepared=prepare(frame)
    events,ranks,scores=replay(prepared,method,policy,max_gap_seconds=cadence)
except (ValueError,TypeError) as exc:
    st.error(str(exc))
    st.stop()
cols=st.columns(3)
cols[0].metric("Service episodes",len(events))
cols[1].metric("Score recovery events",sum(e["closed_at"] is not None for e in events))
cols[2].metric("Abstained confirmations",sum(not rank for rank in ranks.values()))
st.caption("Score recovery is not proof of remediation. Baseline uses only historical readings.")
service=st.selectbox("Service score",list(scores.columns),key="v3_service")
chart=pd.DataFrame({"time":pd.to_datetime(scores.index,unit="s",utc=True),"score":scores[service].to_numpy()})
fig=px.line(chart,x="time",y="score")
fig.add_hline(y=policy.threshold,line_dash="dash",annotation_text="Confirmation threshold")
st.plotly_chart(fig)
if events:
    timeline=pd.DataFrame([{**e,"hypotheses":", ".join(ranks[e["opened_at"]]) or "Abstained"} for e in events])
    for name in ["opened_at","closed_at"]:
        timeline[name]=pd.to_datetime(timeline[name],unit="s",utc=True)
    st.dataframe(timeline,hide_index=True)
    st.download_button("Export episode evidence",timeline.to_csv(index=False),"v3-episodes.csv","text/csv")
else:
    st.info("No confirmed episodes in this replay.")
st.subheader("Measured benchmark comparison")
cohort=st.selectbox("Evaluation cohort",["Frozen holdout — RE2-OB","Development — RE1-OB"],key="v3_cohort")
name="v3_holdout_summary.json" if cohort.startswith("Frozen") else "v3_development_summary.json"
payload=json.loads((ROOT/name).read_text(encoding="utf-8"))
table=pd.DataFrame(payload["summary"])
st.caption("Case averages; new service episodes after injection, not verified outages. Pre-injection service events are proxy false alerts; delays are conditional.")
st.dataframe(table,hide_index=True)
st.plotly_chart(px.bar(table,x="method",y=["detected","raw_fpr","top1"],barmode="group",labels={"value":"Case-average fraction","variable":"Metric"}))
st.download_button("Export measured summary",table.to_csv(index=False),"v3-benchmark.csv","text/csv")
st.markdown(f"[Verified experiment](https://github.com/Najla-alazri/nexora-ai/actions/runs/{payload['source_run']})")
