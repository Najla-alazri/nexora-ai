"""Automatic chronological incident replay and explanation."""
import json
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from src.rca import synthetic_case, METHODS
from src.incidents import replay

st.set_page_config(page_title="Incident Center | NEXORA AI",layout="wide")
st.title("NEXORA AI | Incident Center")
st.caption("Automatic historical replay — no injected onset is supplied to the detector")
mode=st.sidebar.radio("Data source",["Synthetic replay","Wide telemetry CSV"])
if mode=="Synthetic replay":
    scenario=st.sidebar.selectbox("Scenario",["Database saturation","CPU overload","Memory pressure","Network latency","Normal"])
    frame,_,dependencies=synthetic_case(scenario)
    window,quiet=600,600
    st.info("Synthetic minute-level replay; illustrative dependency graph. Timing differs from the benchmark.")
else:
    upload=st.sidebar.file_uploader("Wide CSV (time, service_metric)",type=["csv"])
    if upload is None:
        st.info("Upload more than 120 chronological observations. No onset field required.")
        st.stop()
    if upload.size>10_000_000:
        st.error("CSV exceeds 10 MB")
        st.stop()
    try:
        frame=pd.read_csv(upload)
    except (ValueError,TypeError) as exc:
        st.error(str(exc))
        st.stop()
    dependencies=None
    window,quiet=120,120
try:
    incidents,score,threshold,baseline_end=replay(frame,window,quiet,dependencies)
except (ValueError,TypeError) as exc:
    st.error(str(exc))
    st.stop()
st.metric("Detected episodes",len(incidents))
st.caption(f"First 120 observations reserved for calibration through {pd.to_datetime(baseline_end,unit='s',utc=True)}.")
chart=pd.DataFrame({"time":pd.to_datetime(score.index,unit="s",utc=True),"score":score.values})
fig=px.line(chart,x="time",y="score")
fig.add_hline(y=threshold,line_dash="dash",annotation_text="Calibrated threshold")
st.plotly_chart(fig)
if incidents:
    choices=list(range(len(incidents)))
    index=st.selectbox("Investigate episode",choices,format_func=lambda i:str(pd.to_datetime(incidents[i].triggered_at,unit="s",utc=True)),key="episode_index")
    item=incidents[index]
    st.write(f"Status: {item.status}; trigger score: {item.trigger_score:.4f}")
    if item.published_at is not None:
        st.caption(f"Investigation available at {pd.to_datetime(item.published_at,unit='s',utc=True)}.")
    method=st.selectbox("Ranking method",METHODS,key="incident_method")
    ranking=item.ranking.get(method,[])
    if ranking:
        st.metric("Top suspected service",ranking[0])
        table=item.evidence.set_index("service").loc[ranking].reset_index()
        st.dataframe(table,hide_index=True)
        selected=st.selectbox("Evidence service",ranking,key="incident_service")
        row=table[table.service.eq(selected)].iloc[0]
        st.write(f"{row.metric}: baseline median {row.baseline_median:.4g}; incident median {row.incident_median:.4g}; signed change {row.median_change:.4g}; {row.fraction_above_3z:.1%} of observed readings exceeded 3 standardized deviations. Graph boost {row.graph_boost:.2f}.")
        st.caption("Scores are evidence, not probabilities or causal proof. Compare ranked hypotheses before intervening.")
        st.download_button("Export evidence",table.to_csv(index=False),"incident-evidence.csv","text/csv")
    else:
        st.warning("No ranked hypothesis for this episode.")
else:
    st.info("No above-threshold episodes in this replay.")
st.subheader("End-to-end evaluation")
path=Path(__file__).resolve().parents[1]/"experiments/re1_e2e_summary.json"
if path.exists():
    payload=json.loads(path.read_text(encoding="utf-8"))
    st.caption("Previously evaluated RE1-OB vs new-system RE1-SS; misses count zero for Top-K and MRR. Pre-injection episodes are proxy false events.")
    st.warning("Experimental automatic detection is not operationally reliable: the frozen benchmark has low new-episode detection rates and frequent pre-injection alerts. Known-onset RCA is a separate task.")
    all_results=pd.DataFrame(payload["summary"])
    cohort=st.selectbox("Evaluation cohort",["RE1-SS / external","RE1-OB / test","RE1-OB / validation","RE1-OB / development"],key="e2e_cohort")
    dataset,split=cohort.split(" / ")
    view=all_results[all_results.dataset.eq(dataset)&all_results.split.eq(split)].reset_index(drop=True)
    first=view.iloc[0]
    cols=st.columns(3)
    cols[0].metric("Cases evaluated",str(int(first.cases)))
    cols[1].metric("New post-injection triggers",f"{first.detected:.1%}")
    cols[2].metric("Cases with pre-injection triggers",f"{first.any_false_episode:.1%}")
    st.plotly_chart(px.bar(view,x="method",y=["top1","top3","top5","mrr"],barmode="group",labels={"value":"Case-average score","variable":"Metric"}))
    st.caption("Detection means a new episode starting after injection, not all anomalous readings or an already-active episode. Delay averages are conditional and may use different denominators.")
    st.dataframe(view,hide_index=True)
    st.download_button("Export selected benchmark summary",view.to_csv(index=False),"e2e-summary.csv","text/csv")
    st.markdown(f"[Verified run](https://github.com/Najla-alazri/nexora-ai/actions/runs/{payload['source_run']})")
else:
    st.info("No measured end-to-end summary bundled yet.")
