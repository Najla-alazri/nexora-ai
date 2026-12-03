"""Manual review and explainable investigation; session-isolated audit export."""
import json
import pandas as pd
import streamlit as st

from src.telemetry import generate, validate
from src.detection import detect
from src.benchmark import validate_metrics
from src.investigation import (wide_from_long,fingerprint,candidate,status,append,analyze,export,verify)

st.title("NEXORA AI | Investigation Workspace")
st.caption("Observe → human review → explain → record decision")
st.warning("Research prototype. No live monitoring, automatic remediation or verified causal diagnosis.")
if "hitl_events" not in st.session_state:
    st.session_state.hitl_events=[]
    st.session_state.hitl_cases=[]
events=st.session_state.hitl_events
st.sidebar.caption("Audit is session-local. Export before closing the browser; actor names are self-reported.")
actor=st.sidebar.text_input("Reviewer identifier",max_chars=100,key="hitl_actor")
source=st.sidebar.radio("Source",["Synthetic replay","Long telemetry CSV","Wide telemetry CSV"],key="hitl_source")
st.subheader("1 · Observe telemetry")
try:
    if source=="Synthetic replay":
        scenario=st.sidebar.selectbox("Scenario",["Database saturation","CPU overload","Memory pressure","Network latency","Normal"],key="hitl_scenario")
        raw=generate(scenario=scenario).drop(columns="ground_truth")
        frame=wide_from_long(raw)
        st.info("Synthetic data; fault labels are not used for review or investigation.")
    else:
        upload=st.sidebar.file_uploader("Telemetry CSV",type=["csv"],key="hitl_upload")
        if upload is None:
            st.info("Upload long timestamp/service/cpu/memory/latency_ms/error_pct or wide time/service_metric CSV, according to the selected source.")
            st.download_button("Export current session audit",export(events),"nexora-audit.json","application/json",key="hitl_export_empty")
            st.stop()
        if upload.size>10_000_000:
            raise ValueError("CSV exceeds 10 MB")
        raw=pd.read_csv(upload)
        frame=wide_from_long(raw) if source=="Long telemetry CSV" else raw
    values=validate_metrics(frame)
    sha=fingerprint(frame)
    if source!="Wide telemetry CSV":
        scored=detect(validate(raw),"Robust Z-score",4.)
        flags=scored[scored.anomaly].sort_values(["timestamp","service"])
        st.metric("Monitoring flags (not incidents)",len(flags))
        st.dataframe(flags[["timestamp","service","evidence_metric","evidence_score"]],hide_index=True)
    else:
        flags=pd.DataFrame()
        st.info("Wide replay supports manual onset review; no automatic flag generation in this workspace.")
except (ValueError,TypeError,pd.errors.ParserError) as exc:
    st.error(str(exc))
    st.stop()

def fmt(t):
    return str(pd.to_datetime(t,unit="s",utc=True))

mode=st.radio("Candidate origin",["Manual observation"]+(["Monitoring flag"] if not flags.empty else []),key="hitl_origin")
if mode=="Monitoring flag":
    choices=list(range(len(flags)))
    selected=st.selectbox("Review flag",choices,format_func=lambda i:f"{flags.iloc[i].timestamp} | {flags.iloc[i].service}",key="hitl_flag")
    selected_flag=flags.iloc[selected]
    onset=int(selected_flag.timestamp.timestamp())
    service=str(selected_flag.service)
    origin="monitoring flag"
else:
    onset=st.selectbox("Observed incident start (UTC)",list(values.index),format_func=fmt,key="hitl_onset")
    service=None
    origin="manual"
st.subheader("2 · Human confirmation")
if st.button("Create review candidate",key="hitl_create"):
    c=candidate(sha,onset,origin,service)
    st.session_state.hitl_cases=[*st.session_state.hitl_cases,c]
    st.session_state.hitl_selected=c["id"]
    st.session_state.hitl_case=c["id"]
cases=[c for c in st.session_state.hitl_cases if c["source_sha256"]==sha]
if cases:
    lookup={c["id"]:c for c in cases}
    ids=list(lookup)
    if st.session_state.get("hitl_case") not in ids:
        st.session_state.hitl_case=ids[-1]
    selected=st.selectbox("Review candidate",ids,
                          format_func=lambda k:f"{fmt(lookup[k]['onset'])} | {lookup[k]['origin']} | {k[:8]}",key="hitl_case")
    case=lookup[selected]
    with st.expander("Inspect selected candidate telemetry before review",expanded=True):
        before=values.loc[values.index<=case["onset"]].tail(20)
        st.dataframe(before.reset_index(),hide_index=True)
        st.caption("This preview belongs to the selected review candidate. Later RCA evidence uses a separately recorded cutoff.")
    current=status(events,case["id"])
    st.metric("Review status",current or "unreviewed")
    if current in (None,"deferred"):
        decision=st.radio("Human review decision",["confirmed","dismissed","deferred"],key="hitl_decision")
        reason=st.text_area("Review reason",max_chars=2000,key="hitl_reason")
        if st.button("Record review",key="hitl_review"):
            try:
                st.session_state.hitl_events=append(events,case,"review",actor,reason,{"decision":decision})
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    if current in ("confirmed","investigated"):
        st.subheader("3 · Explainable investigation")
        cutoffs=[int(t) for t in values.index if case["onset"]<=t<case["onset"]+7200]
        cutoff=st.selectbox("Evidence available through (UTC)",cutoffs,index=min(10,len(cutoffs)-1),format_func=fmt,key="hitl_cutoff")
        rationale=st.text_area("Investigation note",max_chars=2000,key="hitl_note")
        if st.button("Run and record RCA",key="hitl_investigate"):
            try:
                result=analyze(frame,case,cutoff)
                st.session_state.hitl_events=append(events,case,"investigate",actor,rationale,result)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    records=[e for e in events if e["case_id"]==case["id"] and e["action"]=="investigate"]
    if records:
        result=records[-1]["payload"]
        st.caption(f"Recorded evidence window: {fmt(result['onset'])} through {fmt(result['as_of'])}. Policy {result['policy']}.")
        if result["ranking"]:
            st.metric("Top suspected service",result["ranking"][0])
            st.write("Ranked hypotheses: "+", ".join(result["ranking"]))
        else:
            st.warning("RCA abstained — no defensible leading hypothesis.")
        for item in result["uncertainty"]:
            st.caption(item)
        if result["evidence"]:
            st.dataframe(pd.DataFrame(result["evidence"]),hide_index=True)
        if result["associations"]:
            with st.expander("Baseline associations (not verified dependencies)"):
                st.dataframe(pd.DataFrame(result["associations"]),hide_index=True)
        if current=="investigated":
            st.subheader("4 · Record next action")
            disposition=st.radio("Human disposition",["escalate","monitor","close review"],key="hitl_disposition")
            note=st.text_area("Decision justification",max_chars=2000,key="hitl_disposition_note")
            if st.button("Record disposition",key="hitl_close"):
                try:
                    st.session_state.hitl_events=append(events,case,"disposition",actor,note,{"decision":disposition})
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
else:
    st.info("Create a candidate before confirming or investigating an incident.")
st.subheader("5 · Investigation audit")
st.caption("Session-only, hash-chained history; not an authenticated or tamper-proof enterprise log. No raw telemetry is included in the export.")
st.metric("Recorded audit events",len(events))
if events:
    st.dataframe(pd.DataFrame(events)[["sequence","recorded_at_utc","case_id","action","status","actor","reason"]],hide_index=True)
    if verify(events):
        st.success("Audit chain internally consistent.")
    else:
        st.error("Audit chain invalid.")
    with st.expander("Inspect full recorded events"):
        st.json(json.loads(export(events)))
st.download_button("Export session audit JSON",export(events),"nexora-audit.json","application/json",key="hitl_export")
