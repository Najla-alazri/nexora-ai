"""Editable, local scenario comparison and manual decision record."""
import json
import pandas as pd
import plotly.express as px
import streamlit as st
from src.digital_twin import NODES,EDGES,DEFAULTS,Intervention,compare,sensitivity,investigation_links,decision_record

st.title("NEXORA AI | Digital Twin & Decision Lab")
st.warning("Illustrative scenario model — not a calibrated digital twin, forecast, actual financial loss or execution tool.")
st.caption("Compare alternatives under the same assumptions; the human reviewer retains the decision.")
events=st.session_state.get("hitl_events",[])
try:
    links=investigation_links(events)
except ValueError as exc:
    st.error(str(exc))
    st.stop()
link=st.selectbox("Investigation reference",["Independent scenario",*links],format_func=lambda x:x if x=="Independent scenario" else f"{links[x]['case_id'][:8]} | {links[x]['outcome']} | {x[:8]}",key="twin_link")
linked=links.get(link)
if linked:
    st.write("Recorded RCA hypotheses: "+(", ".join(linked["ranking"]) or "Abstained"))
    st.caption("Reference only: RCA association edges are not causal dependencies. Choose the simulated fault service independently.")
st.subheader("1 · Scenario assumptions")
root=st.selectbox("Assumed impaired service",NODES,index=3,key="twin_root")
severity=st.slider("Initial impairment (%)",0,100,60,key="twin_severity")/100
horizon=st.slider("Analysis horizon (minutes)",15,240,120,15,key="twin_horizon")
st.caption("Impairment represents an assumed fraction of lost service capability, not measured CPU or outage probability.")
with st.expander("Editable dependency weights",expanded=True):
    st.caption("Caller depends on dependency. Impairment flows from dependency to caller; max path avoids additive double counting.")
    weights=[]
    for i,(caller,dep,w) in enumerate(EDGES):
        weights.append((caller,dep,st.slider(f"{caller} ← {dep}",0.,1.,w,.05,key=f"twin_edge_{i}")))
rate=st.number_input("Business contribution at risk (OMR/hour)",min_value=0.,max_value=1e7,value=600.,step=50.,key="twin_rate")
endpoint=st.selectbox("Business stream endpoint",NODES,key="twin_endpoint")
streams=[("Illustrative business stream",endpoint,rate)]
st.caption("One distinct stream only in this interface. Use contribution at risk, not gross revenue; no service-by-service revenue summation.")
st.subheader("2 · Compare intervention assumptions")
options=[DEFAULTS[0]]
for i,o in enumerate(DEFAULTS[1:]):
    with st.expander(o.name,expanded=False):
        delay=st.number_input("Delay before intervention (min)",0,240,o.delay_minutes,key=f"twin_delay_{i}")
        duration=st.number_input("Disruption duration (min)",0,240,o.disruption_minutes,key=f"twin_duration_{i}")
        disruption=st.slider("Impairment during disruption (%)",0,100,int(o.disruption_fraction*100),key=f"twin_disruption_{i}")/100
        reduction=st.slider("Assumed impairment reduction after completion (%)",0,100,round((1-o.residual_fraction)*100),key=f"twin_effect_{i}")/100
        cost=st.number_input("Direct intervention cost (OMR)",0.,1e7,float(o.direct_cost_omr),step=5.,key=f"twin_cost_{i}")
        options.append(Intervention(o.name,delay,duration,disruption,1-reduction,cost))
spread=st.slider("Sensitivity variation (%)",0,50,25,5,key="twin_spread")/100
try:
    results=compare(NODES,weights,root,severity,horizon,streams,options)
    ranges,grid=sensitivity(NODES,weights,root,severity,horizon,streams,options,spread)
except ValueError as exc:
    st.error(str(exc))
    st.stop()
table=pd.DataFrame([{k:r[k] for k in ("name","exposure_omr","direct_cost_omr","total_omr","net_avoided_omr","completion_within_horizon")} for r in results])
st.subheader("3 · Modeled business impact")
best=table.loc[table.total_omr.idxmin()]
c=st.columns(3)
c[0].metric("No-action exposure (OMR)",f"{table.iloc[0].total_omr:,.3f}")
c[1].metric("Lowest modeled total (OMR)",f"{best.total_omr:,.3f}")
c[2].metric("Lowest-cost scenario",best["name"])
st.caption("Lowest modeled cost is not a recommendation. Totals are contribution exposure plus intervention cost, not confirmed loss.")
st.dataframe(table,hide_index=True)
st.plotly_chart(px.bar(table,x="name",y=["exposure_omr","direct_cost_omr"],barmode="stack",labels={"value":"Modeled OMR","name":"Intervention"}))
selected_view=st.selectbox("Inspect simulated timeline",table.name.tolist(),key="twin_view")
row=next(r for r in results if r["name"]==selected_view)
st.plotly_chart(px.line(pd.DataFrame(row["trace"]),x="minute",y=list(NODES),labels={"value":"Impairment fraction"}))
st.dataframe(pd.DataFrame([{"service":s,"equivalent_impaired_minutes":v} for s,v in row["service_equivalent_minutes"].items()]),hide_index=True)
st.subheader("4 · Sensitivity and uncertainty")
st.caption("27 combinations of low/base/high rate, effectiveness and delay. Scenario counts are not probabilities; ties can count for multiple options. Worst regret is relative to the lowest cost in each scenario.")
st.dataframe(pd.DataFrame(ranges),hide_index=True)
st.download_button("Export sensitivity grid",pd.DataFrame(grid).to_csv(index=False),"nexora-sensitivity.csv","text/csv")
st.subheader("5 · Human decision")
actor=st.text_input("Decision reviewer",max_chars=100,key="twin_actor")
selected=st.radio("Selected option",["Defer decision",*table.name.tolist()],key="twin_decision")
reason=st.text_area("Decision rationale and constraints",max_chars=2000,key="twin_reason")
if st.button("Record decision (no execution)",key="twin_record"):
    try:
        record=decision_record(NODES,weights,root,severity,horizon,streams,options,spread,selected,actor,reason,events,link if linked else None)
        st.session_state.twin_records=[*st.session_state.get("twin_records",[]),record]
        st.success("Decision recorded in this session. No intervention executed.")
    except ValueError as exc:
        st.error(str(exc))
records=st.session_state.get("twin_records",[])
if records:
    st.caption("Records are immutable snapshots of the inputs at recording time, independent of current widget values. Export before leaving; self-reported identity and digest are not authentication.")
    st.dataframe(pd.DataFrame([{k:r[k] for k in ("recorded_at_utc","actor","selected","reason","sha256")} for r in records]),hide_index=True)
    st.download_button("Export decision records",json.dumps(records,indent=2),"nexora-decisions.json","application/json")
