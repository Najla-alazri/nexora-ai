"""Separate research preview of the development-locked hybrid detector."""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.incidents_v2 import Policy, replay
from src.rca import synthetic_case, METHODS

ROOT=Path(__file__).resolve().parents[1]/"experiments"
st.set_page_config(page_title="Incident Intelligence V2 | NEXORA AI",layout="wide")
st.title("NEXORA AI | Incident Intelligence V2")
st.warning("Research preview only. V2 is not an approved replacement for V1 or a production-ready incident detector.")
lock=json.loads((ROOT/"v2_policy_lock.json").read_text(encoding="utf-8"))
policy=Policy(**lock["policy"])
st.caption(f"Development-locked policy: quantile {policy.quantile:.0%}; strong ratio {policy.strong_ratio:g}; confirmation {policy.persistence}; recovery {policy.recovery}.")
mode=st.sidebar.radio("Data source",["Synthetic replay","Wide telemetry CSV"],key="v2_source")
if mode=="Synthetic replay":
    scenario=st.sidebar.selectbox("Scenario",["Database saturation","CPU overload","Memory pressure","Network latency","Normal"],key="v2_scenario")
    frame,_,dependencies=synthetic_case(scenario)
    cadence,window=60,600
    st.info("Synthetic minute-level demonstration; timings differ from the one-second benchmark.")
else:
    upload=st.sidebar.file_uploader("Wide CSV with Unix-second time",type=["csv"])
    if upload is None:
        st.info("Upload more than 120 observations. No injected onset or root label is required.")
        st.stop()
    if upload.size>10_000_000:
        st.error("CSV exceeds 10 MB.")
        st.stop()
    try:
        frame=pd.read_csv(upload)
    except (ValueError,TypeError) as exc:
        st.error(str(exc))
        st.stop()
    cadence=st.sidebar.number_input("Expected maximum sampling gap (seconds)",1,300,1)
    window=120
    dependencies=None
try:
    incidents,events,sig,baseline=replay(frame,policy,window=window,max_gap_seconds=cadence,dependencies=dependencies)
except (ValueError,TypeError) as exc:
    st.error(str(exc))
    st.stop()
cols=st.columns(3)
cols[0].metric("Confirmed episodes",len(events))
cols[1].metric("Recovered episodes",sum(e["closed_at"] is not None for e in events))
cols[2].metric("Unrecovered episodes",sum(e["closed_at"] is None for e in events))
st.caption(f"First 120 readings reserved for fitting/calibration; baseline ends {pd.to_datetime(baseline,unit='s',utc=True)}. Unrecovered is not proof of an ongoing real outage.")
chart=sig.reset_index()
chart["time"]=pd.to_datetime(chart["time"],unit="s",utc=True)
fig=px.line(chart,x="time",y="stat_ratio")
fig.add_hline(y=policy.strong_ratio,line_dash="dash",annotation_text="Strong statistical ratio")
st.plotly_chart(fig)
st.caption("Hybrid agreement can also trigger below the strong-ratio line. Statistical ratios are not probabilities.")
if events:
    timeline=pd.DataFrame([{**event,"diagnosis_status":item.status} for event,item in zip(events,incidents)])
    for name in ["opened_at","closed_at"]:
        timeline[name]=pd.to_datetime(timeline[name],unit="s",utc=True)
    st.dataframe(timeline,hide_index=True)
    selected=st.selectbox("Episode",list(range(len(events))),format_func=lambda i:str(timeline.iloc[i].opened_at),key="v2_episode")
    item=incidents[selected]
    method=st.selectbox("Ranking method",METHODS,key="v2_method")
    ranking=item.ranking.get(method,[])
    if ranking:
        st.metric("Top suspected service",ranking[0])
        evidence=item.evidence.set_index("service").loc[ranking].reset_index()
        st.dataframe(evidence,hide_index=True)
        st.download_button("Export ranked evidence",evidence.to_csv(index=False),"v2-evidence.csv","text/csv")
    else:
        st.info(f"Diagnosis status: {item.status}. No ranked hypothesis.")
else:
    st.info("No confirmed episodes in this replay.")
st.subheader("Measured benchmark comparison")
sources={"Development — RE1-OB":"v2_development_summary.json"}
if (ROOT/"v2_holdout_summary.json").exists():
    sources["Frozen holdout — RE1-TT"]="v2_holdout_summary.json"
cohort=st.selectbox("Evaluation cohort",list(sources),key="v2_cohort")
payload=json.loads((ROOT/sources[cohort]).read_text(encoding="utf-8"))
table=pd.DataFrame(payload["summary"])
st.caption("Case averages; pre-injection events are proxy false alerts. Detection requires a new post-injection episode. Conditional delays have different denominators.")
st.dataframe(table,hide_index=True)
view=table[table.method.eq("Metric severity")]
st.plotly_chart(px.bar(view,x="version",y=["detected","any_false_episode","top1"],barmode="group",labels={"value":"Case fraction","variable":"Metric"}))
st.download_button("Export measured summary",table.to_csv(index=False),"v2-benchmark.csv","text/csv")
st.markdown(f"[Verified experiment](https://github.com/Najla-alazri/nexora-ai/actions/runs/{payload['source_run']})")
