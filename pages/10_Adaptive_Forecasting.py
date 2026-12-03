"""Locked adaptive forecasts and conditional scenario comparison."""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.adaptive_forecast import METHODS,REGIMES,Policy,synthetic,forecast,warning,bridge
from src.predictive import validate
from src.advanced_twin import default_config,validate as validate_twin
from src.investigation import digest

ROOT=Path(__file__).resolve().parents[1]/"experiments"
lock=json.loads((ROOT/"adaptive_policy_lock.json").read_text())
policy=Policy(*lock["policy"])
st.title("NEXORA AI | Adaptive Forecasting & Risk Intelligence")
st.warning("Research prototype. Threshold signals are not outage predictions. No probability or guaranteed interval coverage.")
st.caption(f"Development-locked policy: {policy.lookback} matured forecast origins, drift ratio {policy.drift_ratio:g}.")
source=st.sidebar.radio("Source",["Synthetic replay","CSV"],key="adapt_source")
if source=="Synthetic replay":
    regime=st.sidebar.selectbox("Regime",REGIMES,index=1,key="adapt_regime")
    data=synthetic(regime,42)
    st.caption("Illustrative replay; seed 42 is not part of the locked benchmark.")
else:
    upload=st.sidebar.file_uploader("One-minute timestamp,value CSV",type=["csv"])
    if upload is None:
        st.info("Upload contiguous minute utilization values between 0 and 100.")
        st.stop()
    if upload.size>5_000_000:
        st.error("CSV too large")
        st.stop()
    try:
        data=validate(pd.read_csv(upload))
    except (ValueError,TypeError,OverflowError) as exc:
        st.error(str(exc))
        st.stop()
if len(data)<200:
    st.error("Require at least 200 observations")
    st.stop()
n=st.slider("Observed prefix length",200,len(data),min(300,len(data)),key="adapt_cutoff") if len(data)>200 else 200
method=st.selectbox("Forecast method",METHODS,index=4,key="adapt_method")
period=st.slider("Assumed seasonal period (minutes)",5,120,60,key="adapt_period")
h=st.slider("Forecast horizon (minutes)",5,60,30,5,key="adapt_horizon")
threshold=st.slider("Capacity warning threshold (%)",50,100,85,key="adapt_threshold")
prefix=data.iloc[:n]
table,info=forecast(prefix,method,policy,h,period)
w=warning(table,float(prefix.value.iloc[-1]),threshold,info["drift"])
cols=st.columns(3)
cols[0].metric("Selected model",info["selected"])
cols[1].metric("Drift review", "Required" if info["drift"] else "Not flagged")
cols[2].metric("Capacity signal",w["status"])
st.caption("Three consecutive samples at or above threshold; leads identify the first minute of each projected run.")
st.write(w["leads"])
fig=go.Figure()
fig.add_trace(go.Scatter(x=prefix.timestamp.tail(120),y=prefix.value.tail(120),name="Observed"))
fig.add_trace(go.Scatter(x=table.timestamp,y=table.lower,line={"width":0},showlegend=False))
fig.add_trace(go.Scatter(x=table.timestamp,y=table.upper,line={"width":0},fill="tonexty",name="Empirical 90% target interval"))
fig.add_trace(go.Scatter(x=table.timestamp,y=table.point,name="Forecast"))
fig.add_hline(y=threshold,line_dash="dash")
fig.update_yaxes(range=[0,100],title="Utilization (%)")
st.plotly_chart(fig)
st.download_button("Export forecast",table.to_csv(index=False),"adaptive-forecast.csv","text/csv")
st.subheader("Conditional Digital Twin scenarios")
st.caption("Each path is a separate assumption, not a probability or financial confidence interval. No crossing means conditional actions for this service are disabled.")
raw=st.text_area("Twin configuration JSON",json.dumps(default_config(),indent=2),height=180,key="adapt_config")
try:
    if len(raw)>100000:
        raise ValueError("Configuration too large")
    config=json.loads(raw)
    validate_twin(config)
except (ValueError,TypeError,RecursionError) as exc:
    st.error(str(exc))
    st.stop()
service=st.selectbox("Assumed affected service",config["nodes"],key="adapt_service")
severity=st.slider("Human-assumed lost capability (%)",1,100,30,key="adapt_severity")/100
actor=st.text_input("Reviewer",max_chars=100,key="adapt_actor")
reason=st.text_area("Scenario rationale",max_chars=2000,key="adapt_reason")
if st.button("Review all three conditional paths",key="adapt_bridge"):
    try:
        result=bridge(config,table,float(prefix.value.iloc[-1]),threshold,service,severity,actor,reason,info["drift"])
        result.pop("sha256")
        result["forecast_context"]={"as_of":prefix.timestamp.iloc[-1].isoformat(),"source":source,"method":method,
            "selected_model":info["selected"],"policy":lock["policy"],"period":period,
            "forecast":json.loads(table.to_json(orient="records",date_format="iso"))}
        result["sha256"]=digest(result)
        st.session_state.adaptive_scenario=result
    except ValueError as exc:
        st.error(str(exc))
if "adaptive_scenario" in st.session_state:
    snap=st.session_state.adaptive_scenario
    st.caption("Recorded scenario snapshot, independent of current controls.")
    st.dataframe(pd.DataFrame([{"path":c["path"],"crossing":c["crossing_in_simulation"],"lead":c["lead_minutes"],
                               "plan":r["name"],"total_omr":r["total_omr"],"feasible":r["feasible"]}
                              for c in snap["cases"] for r in c["comparison"]]),hide_index=True)
    st.download_button("Export conditional scenario evidence",json.dumps(snap,indent=2),"adaptive-risk.json","application/json")
    path=st.selectbox("Export individual scenario",["lower","point","upper"],key="adapt_export_path")
    cfg=next(c["config"] for c in snap["cases"] if c["path"]==path)
    st.download_button("Export for Advanced Decision Lab",json.dumps(cfg,indent=2),"adaptive-scenario.json","application/json")
st.subheader("Measured synthetic evaluation")
sources={"Development":"adaptive_development_summary.json"}
if (ROOT/"adaptive_holdout_summary.json").exists():
    sources["Frozen holdout"]="adaptive_holdout_summary.json"
cohort=st.selectbox("Evaluation cohort",list(sources),key="adapt_cohort")
payload=json.loads((ROOT/sources[cohort]).read_text())
st.dataframe(pd.DataFrame(payload["summary"]),hide_index=True)
regime_filter=st.selectbox("Regime-specific forecast errors",REGIMES,key="adapt_eval_regime")
st.dataframe(pd.DataFrame([r for r in payload["regimes"] if r["regime"]==regime_filter]),hide_index=True)
st.caption("On the frozen synthetic holdout, Adaptive had lower pooled MAE but Last value achieved the 90% coverage target. No guarantee of operational warning reliability." if cohort=="Frozen holdout" else "Development data used for policy selection.")
lead=st.selectbox("Warning evaluation horizon",[10,20,30],index=2,key="adapt_eval_horizon")
st.dataframe(pd.DataFrame([r for r in payload["warnings"] if r["horizon"]==lead]),hide_index=True)
st.caption("Overlapping origins; synthetic only. Path-level signals are not dispatched alerts. Different protocol from original Phase 5.")
st.download_button("Export measured evaluation",json.dumps(payload,indent=2),"adaptive-evaluation.json","application/json")
st.markdown(f"[Verified run](https://github.com/Najla-alazri/nexora-ai/actions/runs/{payload['source_run']})")
