"""Configurable multi-fault decision scenarios and executive exports."""
import json
import pandas as pd
import plotly.express as px
import streamlit as st
from src.advanced_twin import default_config,evaluate,sensitivity,record,executive_report,LIMITATIONS

st.title("NEXORA AI | Advanced Decision Lab")
st.warning("Illustrative scenario model. No real financial data, forecast or intervention execution.")
st.caption("Custom topology, simultaneous faults, business streams, operational limits and alternative action plans.")
default=json.dumps(default_config(),indent=2)
st.download_button("Download editable scenario template",default,"nexora-scenario.json","application/json")
config_text=st.text_area("Scenario configuration (JSON)",default,height=420,key="advanced_config")
st.caption("Edit nodes, caller/dependency/weight edges, fault onset and impairment, distinct streams, actions and constraints. Fractions are 0–1; all times are integer minutes. See docs/advanced-twin.md.")
spread=st.slider("Sensitivity spread (%)",0,50,25,5,key="advanced_spread")/100
try:
    if len(config_text)>100_000:
        raise ValueError("Configuration too large")
    c=json.loads(config_text)
    rows=evaluate(c)
    summary,grid=sensitivity(c,spread)
except (ValueError,TypeError,RecursionError) as exc:
    st.error(str(exc))
    st.stop()
st.subheader("1 · Feasibility and trade-offs")
table=pd.DataFrame([{k:r[k] for k in ("name","total_omr","direct_cost_omr","exposure_omr","net_avoided_omr",
    "worst_endpoint_minutes","peak_endpoint_impairment","severe_minutes","completion_minute","feasible","pareto","violations")} for r in rows])
feasible=[r for r in rows if r["feasible"]]
front=[r["name"] for r in rows if r["pareto"]]
cols=st.columns(3)
cols[0].metric("Feasible plans",f"{len(feasible)}/{len(rows)}")
cols[1].metric("Non-dominated feasible plans",len(front))
cols[2].metric("Lowest feasible total (OMR)",f"{min(r['total_omr'] for r in feasible):,.3f}" if feasible else "None")
if not feasible:
    st.warning("No plan satisfies all constraints. Defer or revise explicitly justified assumptions.")
st.caption("Pareto objectives: minimize modeled total cost, worst endpoint equivalent impaired minutes and peak endpoint impairment. No automatic selection.")
st.dataframe(table,hide_index=True)
st.plotly_chart(px.scatter(table,x="total_omr",y="worst_endpoint_minutes",color="feasible",symbol="pareto",hover_name="name",hover_data=["peak_endpoint_impairment"]))
st.subheader("2 · Break-even analysis")
st.caption("Maximum financially neutral direct cost equals modeled exposure avoided. Negative means intervention increases exposure before cost. A common rate multiplier is only reported for positive exposure reduction.")
st.dataframe(pd.DataFrame([{k:r[k] for k in ("name","break_even_intervention_cost_omr","break_even_rate_multiplier","break_even_status")} for r in rows]),hide_index=True)
view=st.selectbox("Inspect plan timeline",[r["name"] for r in rows],key="advanced_view")
selected_row=next(r for r in rows if r["name"]==view)
st.plotly_chart(px.line(pd.DataFrame(selected_row["trace"]),x="minute",y=c["nodes"],labels={"value":"Modeled impairment"}))
st.subheader("3 · Sensitivity and constraint robustness")
st.caption("27 low/base/high combinations. Feasible counts are not probabilities. Worst regret is evaluated only where the plan satisfies constraints; no feasible plan is not a zero-regret result.")
st.dataframe(pd.DataFrame(summary),hide_index=True)
st.download_button("Export sensitivity grid",pd.DataFrame(grid).to_csv(index=False),"advanced-sensitivity.csv","text/csv")
st.subheader("4 · Executive decision")
reviewer=st.text_input("Reviewer",max_chars=100,key="advanced_actor")
choice=st.selectbox("Decision",["Defer decision",*[r["name"] for r in feasible]],key="advanced_choice")
reason=st.text_area("Decision rationale",max_chars=2000,key="advanced_reason")
if st.button("Record executive decision",key="advanced_record"):
    try:
        snapshot=record(c,spread,choice,reviewer,reason)
        st.session_state.advanced_records=[*st.session_state.get("advanced_records",[]),snapshot]
        st.success("Recorded scenario decision only. No intervention executed.")
    except ValueError as exc:
        st.error(str(exc))
records=st.session_state.get("advanced_records",[])
if records:
    idx=st.selectbox("Recorded report",list(range(len(records))),format_func=lambda i:f"{i+1}: {records[i]['selected']} | {records[i]['recorded_at_utc']}",key="advanced_report")
    snapshot=records[idx]
    st.caption("Exported report uses the recorded assumptions, not the current edited configuration.")
    report=executive_report(snapshot)
    st.text(report)
    st.download_button("Download executive report",report,"nexora-executive-report.txt","text/plain")
    st.download_button("Download decision evidence JSON",json.dumps(snapshot,indent=2),"nexora-executive-decision.json","application/json")
for item in LIMITATIONS:
    st.caption(item)
