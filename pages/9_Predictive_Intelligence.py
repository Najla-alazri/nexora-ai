"""Causal historical forecasting and explicitly reviewed scenario bridge."""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.predictive import METHODS,REGIMES,synthetic,validate,forecast,warning,scenario_bridge
from src.advanced_twin import default_config,validate as validate_twin

st.title("NEXORA AI | Predictive Intelligence")
st.warning("Research prototype: utilization forecasts are not outage predictions. Intervals are empirical and may fail under drift.")
source=st.sidebar.radio("Forecast source",["Synthetic replay","CSV"],key="predict_source")
if source=="Synthetic replay":
    regime=st.sidebar.selectbox("Synthetic regime",REGIMES,index=1,key="predict_regime")
    data=synthetic(regime)
else:
    upload=st.sidebar.file_uploader("One-minute CSV (timestamp,value)",type=["csv"])
    if upload is None:
        st.info("Upload regularly sampled utilization percentages (0–100). No gaps or imputation.")
        st.stop()
    if upload.size>5_000_000:
        st.error("CSV exceeds 5 MB")
        st.stop()
    try:
        data=validate(pd.read_csv(upload))
    except (ValueError,TypeError,OverflowError) as exc:
        st.error(str(exc))
        st.stop()
if len(data)<180:
    st.error("Require at least 180 observations")
    st.stop()
cutoff=st.slider("Observed rows (replay cutoff)",180,len(data),min(300,len(data)),key="predict_cutoff") if len(data)>180 else 180
history=data.iloc[:cutoff]
method=st.selectbox("Forecast model",METHODS,index=2,key="predict_method")
horizon=st.slider("Forecast horizon (minutes)",5,60,30,5,key="predict_horizon")
threshold=st.slider("Capacity warning threshold (%)",50,100,85,key="predict_threshold")
table=forecast(history,method,horizon)
current=float(history.value.iloc[-1])
w=warning(table,current,threshold)
cols=st.columns(3)
cols[0].metric("Last observed utilization",f"{current:.1f}%")
cols[1].metric("Warning status",w["status"])
cols[2].metric("Point crossing lead",f"{w['point_lead']} min" if w["point_lead"] is not None else "None")
st.caption(f"Upper-bound crossing: {w['upper_lead']} min; lower-bound crossing: {w['lower_lead']} min (None means no crossing on that path). Threshold crossing is not evidence of service exhaustion.")
fig=go.Figure()
fig.add_trace(go.Scatter(x=history.timestamp.tail(120),y=history.value.tail(120),name="Observed"))
fig.add_trace(go.Scatter(x=table.timestamp,y=table.lower,line={"width":0},showlegend=False))
fig.add_trace(go.Scatter(x=table.timestamp,y=table.upper,line={"width":0},fill="tonexty",name="Empirical 90% target interval"))
fig.add_trace(go.Scatter(x=table.timestamp,y=table.point,name="Forecast"))
fig.add_hline(y=threshold,line_dash="dash",annotation_text="Warning threshold")
fig.update_yaxes(range=[0,100],title="Utilization (%)")
st.plotly_chart(fig)
st.caption("Only rows through replay cutoff used. Marginal per-lead target coverage, not a simultaneous confidence band or crossing probability.")
st.dataframe(table,hide_index=True)
st.download_button("Export forecast",table.to_csv(index=False),"nexora-forecast.csv","text/csv")
st.subheader("Forecast-driven Digital Twin")
st.caption("Human-assumed persistent impairment is required. Utilization cannot be converted into business loss automatically. Other assumed faults in the scenario are retained.")
raw=st.text_area("Advanced twin configuration (JSON)",json.dumps(default_config(),indent=2),height=220,key="predict_config")
try:
    if len(raw)>100000:
        raise ValueError("Configuration too large")
    c=json.loads(raw)
    validate_twin(c)
except (ValueError,TypeError,RecursionError) as exc:
    st.error(str(exc))
    st.stop()
service=st.selectbox("Assumed affected service",c["nodes"],key="predict_service")
path=st.selectbox("Forecast crossing path",["point","upper","lower"],key="predict_path")
severity=st.slider("Assumed lost capability (%) — not forecast value",1,100,30,key="predict_impairment")/100
reviewer=st.text_input("Scenario reviewer",max_chars=100,key="predict_actor")
reason=st.text_area("Justification for assumed impairment",max_chars=2000,key="predict_reason")
if st.button("Review and simulate scenario",key="predict_bridge"):
    try:
        result=scenario_bridge(c,table,current,threshold,service,severity,path,reviewer,reason)
        result["forecast_context"]={"source":source,"as_of":history.timestamp.iloc[-1].isoformat(),"method":method,
                                    "horizon":horizon,"forecast":json.loads(table.to_json(orient="records",date_format="iso"))}
        st.session_state.predict_snapshot=result
    except ValueError as exc:
        st.error(str(exc))
if "predict_snapshot" in st.session_state:
    result=st.session_state.predict_snapshot
    st.caption("Recorded scenario snapshot; later widget changes do not change this result. No intervention executed.")
    st.dataframe(pd.DataFrame(result["comparison"]),hide_index=True)
    st.download_button("Export scenario for Advanced Decision Lab",json.dumps(result["config"],indent=2),"forecast-scenario.json","application/json")
    st.download_button("Export forecast and scenario evidence",json.dumps(result,indent=2),"forecast-decision-evidence.json","application/json")
st.subheader("Walk-forward research results")
snapshot=Path(__file__).resolve().parents[1]/"experiments/predictive_summary.json"
if snapshot.exists():
    payload=json.loads(snapshot.read_text(encoding="utf-8"))
    st.caption("Fixed synthetic regime stress test only; overlapping forecast origins are not independent trials.")
    cohort=st.selectbox("Evaluation regime",["All",*REGIMES],key="predict_eval")
    summary=pd.DataFrame(payload["summary"])
    st.dataframe(summary[summary.regime.eq(cohort)].reset_index(drop=True),hide_index=True)
    st.caption("The simple last-value baseline had the lowest overall MAE in this synthetic experiment. None met the nominal 90% empirical interval coverage target; no operational model superiority claim.")
    leads=pd.DataFrame(payload["lead_summary"])
    fig=go.Figure()
    for name in METHODS:
        subset=leads[leads.method.eq(name)]
        fig.add_trace(go.Scatter(x=subset.lead,y=subset.mae,name=name))
    fig.update_layout(xaxis_title="Forecast lead (minutes)",yaxis_title="MAE (percentage points)")
    st.plotly_chart(fig)
    st.caption("Lead-specific comparison pools all synthetic regimes; independent of the selected regime filter.")
    st.download_button("Export measured benchmark summary",json.dumps(payload,indent=2),"predictive-benchmark.json","application/json")
    st.markdown(f"[Verified benchmark run](https://github.com/Najla-alazri/nexora-ai/actions/runs/{payload['source_run']})")
else:
    st.info("Measured benchmark snapshot not bundled yet.")
