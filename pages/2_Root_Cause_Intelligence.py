"""Interactive evidence and dependency hypotheses."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from src.rca import METHODS, investigate, rank_services, synthetic_case

st.set_page_config(page_title="Root Cause Intelligence | NEXORA AI",layout="wide")
st.title("NEXORA AI | Root Cause Intelligence")
st.caption("Known-onset investigation • ranked hypotheses, not causal proof")
mode=st.sidebar.radio("Investigation source",["Synthetic scenario","Wide telemetry CSV"])
if mode=="Synthetic scenario":
    scenario=st.sidebar.selectbox("Scenario",["Database saturation","CPU overload","Memory pressure","Network latency","Normal"])
    frame,onset,dependencies=synthetic_case(scenario)
    window=st.sidebar.slider("Investigation window (minutes)",2,40,10)*60
    st.info("Synthetic replay. Directed topology is illustrative, not discovered from infrastructure.")
else:
    upload=st.sidebar.file_uploader("Wide CSV (time, service_metric)",type=["csv"])
    if upload is None:
        st.info("Upload Unix-second timestamps and numeric service_metric columns. Enter a known incident onset.")
        st.stop()
    if upload.size>10_000_000:
        st.error("CSV exceeds 10 MB.")
        st.stop()
    try:
        frame=pd.read_csv(upload)
        onset=int(st.sidebar.text_input("Known onset (Unix seconds)",value="0"))
    except (ValueError,TypeError) as exc:
        st.error(str(exc))
        st.stop()
    dependencies=None
    window=st.sidebar.slider("Investigation window (seconds)",2,600,120)
    st.info("Graph edges are baseline correlations, not verified service dependencies.")
method=st.sidebar.selectbox("Ranking method",METHODS,index=0)
try:
    table,edges=investigate(frame,onset,window,dependencies)
except (ValueError,TypeError) as exc:
    st.error(str(exc))
    st.stop()
ranking=rank_services(table,method)
if ranking:
    st.metric("Top suspected service",ranking[0])
else:
    st.warning("No sustained metric evidence above the investigation threshold. Ranking withheld.")
services=sorted(table.service)
angles=np.linspace(0,2*np.pi,len(services),endpoint=False)
xy={s:(float(np.cos(a)),float(np.sin(a))) for s,a in zip(services,angles)}
fig=go.Figure()
for edge in edges:
    a,b=xy[edge["source"]],xy[edge["target"]]
    fig.add_trace(go.Scatter(x=[a[0],b[0]],y=[a[1],b[1]],mode="lines",
                             line={"color":"#64748b","width":1+edge["weight"]},
                             name=edge["kind"],hoverinfo="name",showlegend=False))
    if dependencies is not None:
        fig.add_annotation(x=b[0],y=b[1],ax=a[0],ay=a[1],xref="x",yref="y",axref="x",ayref="y",
                           showarrow=True,arrowhead=2,standoff=16,startstandoff=16,arrowcolor="#64748b")
scores=table.set_index("service").graph_score
fig.add_trace(go.Scatter(x=[xy[s][0] for s in services],y=[xy[s][1] for s in services],
                         text=services,mode="markers+text",textposition="top center",
                         marker={"size":20,"color":[scores[s] for s in services],"colorscale":"Viridis","showscale":True},
                         customdata=[f"{scores[s]:.2f}" for s in services],
                         hovertemplate="%{text}<br>Graph score %{customdata}<extra></extra>",showlegend=False))
fig.update_layout(height=430,xaxis={"visible":False,"range":[-1.5,1.5]},yaxis={"visible":False,"range":[-1.4,1.4],"scaleanchor":"x"},margin={"l":10,"r":10,"t":10,"b":10})
st.plotly_chart(fig)
st.caption("Node color = graph score (even when ranking by metric severity). Hover for evidence strength. Edges are supplied or association-based as stated above.")
if ranking:
    ranked=table.set_index("service").loc[ranking].reset_index()
    ranked.insert(0,"rank",range(1,len(ranked)+1))
    st.dataframe(ranked,hide_index=True)
    selected=st.selectbox("Inspect service evidence",ranking)
    row=ranked[ranked.service.eq(selected)].iloc[0]
    st.write(f"Strongest metric: {row.metric}; median absolute standardized deviation {row.median_abs_z:.2f}. Supporting services: {row.supporting_services or 'none'}.")
    st.download_button("Export ranked evidence",ranked.to_csv(index=False),"rca-evidence.csv","text/csv")
st.subheader("RE1-OB ranking evaluation")
snapshot=Path(__file__).resolve().parents[1]/"experiments/re1ob_rca_summary.json"
if snapshot.exists():
    payload=json.loads(snapshot.read_text(encoding="utf-8"))
    st.caption("Known injection onset supplied; not end-to-end detection or causal proof.")
    split=st.selectbox("Benchmark split",["test","validation","development"],key="rca_benchmark_split")
    summary=pd.DataFrame(payload["summary"])
    st.dataframe(summary[summary.split.eq(split)],hide_index=True)
    st.markdown(f"[Verified workflow](https://github.com/Najla-alazri/nexora-ai/actions/runs/{payload['source_run']})")
else:
    st.info("Run the RCA benchmark workflow to generate verified results.")
