"""Unified dashboard; explicit session actions, no global user-data caching."""
import json
import hashlib
from pathlib import Path

import pandas as pd
import streamlit as st

from src.product import (SCENARIOS,local_mode,read_telemetry,demo,prepare,review,forecast_service,
                         scenario,decide,comparison,valid_snapshot)
from src.adaptive_forecast import Policy
from src.executive_pdf import render

ROOT=Path(__file__).resolve().parents[1]/"experiments"
st.title("NEXORA AI | Executive Center")
st.caption("Predict. Investigate. Simulate. Decide.")
st.markdown("Explore a historical service incident, review the evidence, compare modeled interventions, and document a human decision.")
st.warning("Research prototype. No real outage prediction, financial validation or automatic intervention.")
st.sidebar.caption("Synthetic demo by default. Do not enter confidential data or personal identifiers. Session records are not durable.")
def clear_executive():
    generation=st.session_state.get("exec_generation",0)+1
    for key in list(st.session_state):
        if key.startswith("exec_") and key!="exec_clear":
            del st.session_state[key]
    st.session_state.exec_generation=generation
    # Explicitly reset frontend widget values; deleting state alone is insufficient.
    for key in ("exec_actor","exec_reason","exec_mapping","exec_justification"):
        st.session_state[key]=""
    st.session_state.exec_source="Synthetic demonstration"
    st.session_state.exec_demo=SCENARIOS[0]


def discard_data():
    for key in ("exec_data","exec_data_key","exec_source_hash","exec_events","exec_snapshot",
                "exec_decision","exec_pdf","exec_forecast"):
        st.session_state.pop(key,None)


def load_example():
    clear_executive()
    st.session_state.exec_actor="Demo reviewer"
    st.session_state.exec_reason="Synthetic database saturation observed; review bounded evidence."
    st.session_state.exec_mapping="Illustrative mapping to Database; assume 30% lost capability, not inferred from CPU."
    st.session_state.exec_justification="Defer pending independent verification of the assumed impact."


st.sidebar.button("Clear executive session",key="exec_clear",on_click=clear_executive)
st.sidebar.button("Load guided demo",key="exec_example",on_click=load_example)
with st.expander("Start here — guided demo",expanded=True):
    st.markdown("Use **Load guided demo** in the sidebar to fill fictional review notes and reset the scenario. "
                "Then submit the review, compare plans and record the decision. No actions are executed. "
                "All values are illustrative; no company data is required.")
    st.caption("Selections are drafts until submitted. Export the recorded PDF and JSON before clearing the session.")
source=st.sidebar.radio("Data source",["Synthetic demonstration","Local telemetry CSV"] if local_mode() else ["Synthetic demonstration"],key="exec_source")
if source=="Synthetic demonstration":
    name=st.sidebar.selectbox("Replay scenario",SCENARIOS,key="exec_demo")
    source_key="demo:"+name
    if st.session_state.get("exec_data_key")!=source_key:
        raw=demo(name)
        frame,sha=prepare(raw)
        st.session_state.exec_data=(raw,frame,sha)
        st.session_state.exec_data_key=source_key
else:
    upload=st.sidebar.file_uploader("Pseudonymous telemetry CSV (2 MB maximum)",type=["csv"],key=f"exec_upload_{st.session_state.get('exec_generation',0)}")
    if upload is None:
        discard_data()
        st.info("Local-only mode: timestamp, service, cpu, memory, latency_ms, error_pct.")
        st.stop()
    try:
        blob=upload.getvalue()
        source_key="csv:"+hashlib.sha256(blob).hexdigest()
        if st.session_state.get("exec_data_key")!=source_key:
            raw=read_telemetry(blob)
            frame,sha=prepare(raw)
            st.session_state.exec_data=(raw,frame,sha)
            st.session_state.exec_data_key=source_key
    except ValueError as exc:
        discard_data()
        st.error(str(exc))
        st.stop()
raw,frame,sha=st.session_state.exec_data
if st.session_state.get("exec_source_hash")!=sha:
    for key in ("exec_events","exec_snapshot","exec_decision","exec_pdf","exec_forecast"):
        st.session_state.pop(key,None)
    st.session_state.exec_source_hash=sha
times=frame.time.tolist()
events=st.session_state.get("exec_events",[])
snap=st.session_state.get("exec_snapshot")
decision=st.session_state.get("exec_decision")
cols=st.columns(4)
cols[0].metric("Observed services",raw.service.nunique())
cols[1].metric("Review status",events[-1]["status"] if events else "Not reviewed")
cols[2].metric("Feasible plans",len(snap["feasible"]) if snap else "Not simulated")
cols[3].metric("Recorded decision",decision["decision"] if decision else "Not recorded")
st.caption("Status is expressed in text, not color alone. All amounts are modeled OMR.")
st.progress((1+bool(events and events[-1]["action"]=="investigate")+bool(snap)+bool(decision))/4,text="Workflow progress: observed, reviewed, compared, recorded")
st.subheader("1. Observe and review")
service=st.selectbox("Observed service",sorted(raw.service.unique()),key="exec_observed_service")
sub=raw[raw.service==service].sort_values("timestamp")
st.line_chart(sub.set_index("timestamp")[["cpu","memory"]])
st.caption("CPU and memory utilization (%). Full historical replay, not a live feed.")
with st.expander("Read telemetry as a table"):
    st.dataframe(sub[["timestamp","cpu","memory"]],hide_index=True)
with st.form("exec_review_form"):
    onset=st.selectbox("Observed onset (UTC)",times,index=min(150,len(times)-1),format_func=lambda t:str(pd.to_datetime(t,unit="s",utc=True)),key="exec_onset")
    cutoff=st.selectbox("Evidence cutoff (UTC)",times,index=min(160,len(times)-1),format_func=lambda t:str(pd.to_datetime(t,unit="s",utc=True)),key="exec_cutoff")
    actor=st.text_input("Reviewer alias",max_chars=100,key="exec_actor")
    reason=st.text_area("Review rationale",max_chars=2000,key="exec_reason")
    review_choice=st.radio("Review decision",["confirmed","dismissed","deferred"],key="exec_review_choice")
    submit=st.form_submit_button("Record review and investigate if confirmed")
if submit:
    try:
        st.session_state.exec_events=review(raw,onset,cutoff,actor,reason,review_choice)
        for k in ("exec_snapshot","exec_decision","exec_pdf","exec_forecast"):
            st.session_state.pop(k,None)
        st.rerun()
    except ValueError as exc:
        st.error(str(exc))
if events and events[-1]["action"]=="investigate":
    evidence=events[-1]["payload"]
    recorded_actor=events[-1]["actor"]
    st.caption("Scenario and decision attribution uses the recorded reviewer, not unsaved review edits.")
    st.subheader("2. Explain evidence")
    st.write("Leading hypotheses: "+(", ".join(evidence["ranking"]) or "Abstained"))
    for line in evidence["uncertainty"]:
        st.caption(line)
    st.dataframe(pd.DataFrame(evidence["evidence"]),hide_index=True)
    st.subheader("3. Compare scenario alternatives")
    st.caption("Choose a mapped twin service explicitly; the model does not infer causality or financial loss.")
    with st.form("exec_simulation_form"):
        target=st.selectbox("Assumed twin service",["Database","Network"],key="exec_target")
        severity=st.slider("Assumed lost capability (%)",1,100,30,key="exec_severity")/100
        rate=st.number_input("Business contribution at risk (OMR/hour)",0.,1e7,600.,key="exec_rate")
        budget=st.number_input("Intervention budget (OMR)",0.,1e7,200.,key="exec_budget")
        mode=st.radio("Scenario timing",["Reviewed onset","Forecast paths"],key="exec_mode")
        metric=st.selectbox("Forecast utilization metric",["cpu","memory"],key="exec_metric")
        threshold=st.slider("Capacity threshold (%)",50,100,85,key="exec_threshold")
        mapping=st.text_area("Assumption and service mapping rationale",max_chars=2000,key="exec_mapping")
        sim=st.form_submit_button("Compare conditional plans")
    if sim:
        try:
            ctx=None
            if mode=="Forecast paths":
                lock=json.loads((ROOT/"adaptive_policy_lock.json").read_text())
                ctx=forecast_service(raw,service,metric,evidence["as_of"],Policy(*lock["policy"]),threshold)
            result=scenario(events,target,severity,rate,budget,recorded_actor,mapping,ctx)
            st.session_state.exec_snapshot=result
            st.session_state.exec_forecast=ctx
            st.session_state.pop("exec_decision",None)
            st.session_state.pop("exec_pdf",None)
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    if snap:
        if st.session_state.get("exec_forecast") is not None:
            table,info,w,_=st.session_state.exec_forecast
            st.write(f"Forecast model: {info['selected']} | Signal: {w['status']}")
            st.dataframe(table,hide_index=True)
        st.dataframe(comparison(snap),hide_index=True)
        st.caption("Total modeled OMR by intervention and conditional path; not actual losses.")
        st.bar_chart(comparison(snap),x="Plan",y="Total OMR",color="Path",stack=False)
        st.caption("Recorded scenario inputs are retained until a new comparison is submitted. Options are selectable only when feasible across all compared paths. No probabilities or actual savings.")
        st.subheader("4. Record executive decision")
        with st.form("exec_decision_form"):
            choice=st.selectbox("Decision",["Defer decision",*snap["feasible"]],key="exec_choice")
            justification=st.text_area("Decision rationale",max_chars=2000,key="exec_justification")
            save=st.form_submit_button("Record decision and generate PDF")
        if save:
            try:
                d=decide(events,snap,choice,recorded_actor,justification)
                pdf=render(d)
                st.session_state.exec_decision=d
                st.session_state.exec_pdf=pdf
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        if decision and valid_snapshot(decision):
            st.success("Decision recorded. No intervention executed.")
            st.download_button("Download executive PDF",st.session_state.exec_pdf,"nexora-executive-brief.pdf","application/pdf")
            st.download_button("Download decision evidence JSON",json.dumps(decision,ensure_ascii=False,indent=2),"nexora-decision.json","application/json")
else:
    st.info("Confirm a reviewed incident before running a scenario.")
st.subheader("Research evidence")
p=json.loads((ROOT/"adaptive_holdout_summary.json").read_text())
st.caption("Frozen synthetic forecasting comparison; not operational reliability.")
st.dataframe(pd.DataFrame(p["summary"])[["method","mae","coverage"]],hide_index=True)
st.markdown(f"[Verified forecast experiment](https://github.com/Najla-alazri/nexora-ai/actions/runs/{p['source_run']})")

external=json.loads((ROOT/"phase7_external_summary.json").read_text())
st.caption("External incident research: 120 injected recordings, not production monitoring. Fusion proxy precision below 5% on both cohorts.")
st.dataframe(pd.DataFrame([r for r in external["summary"] if r["method"] in ("Evidence fusion","Fixed Z")])[["dataset","method","detection","top1","alert_precision","false_per_hour"]],hide_index=True)
st.markdown("[Full research evaluation](https://github.com/Najla-alazri/nexora-ai/actions/runs/47091880296)")
