"""Plain-language synthetic walkthrough; existing research engines are unchanged."""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.adaptive_forecast import Policy
from src.executive_pdf import render
from src.product import demo, prepare, review, scenario, forecast_service, decide, valid_snapshot

ROOT=Path(__file__).resolve().parents[1]/"experiments"
EXAMPLES={
    "Database slowdown":("Database saturation","Database","Online orders are taking longer than usual."),
    "Network slowdown":("Network latency","Network","Users are waiting longer for responses."),
    "Normal operation":("Normal","Database","A routine check: no fault has been injected."),
}
ACTOR="Demo reviewer"


def reset():
    for key in list(st.session_state):
        if key.startswith("guide_") and key not in ("guide_example","guide_ar"):
            del st.session_state[key]


def help_ar(message):
    if arabic:
        st.info(message)


def next_step(number):
    st.session_state.guide_step=number
    st.rerun()


def cost_rows(selected_path):
    return pd.DataFrame([
        {"Option":r["name"],"Business impact (OMR)":r["exposure_omr"],
         "Action cost (OMR)":r["direct_cost_omr"],"Total (OMR)":r["total_omr"],
         "Within limits":"Yes" if r["feasible"] else "No","Reason":"; ".join(r["violations"]) or "Within modeled limits"}
        for r in selected_path["comparison"]
    ])


st.title("NEXORA AI | Executive Center")
st.caption("From a service problem to an informed decision.")
st.sidebar.header("Your demonstration")
name=st.sidebar.selectbox("Choose a story",list(EXAMPLES),key="guide_example",on_change=reset)
arabic=st.sidebar.checkbox("Arabic explanations | شرح بالعربي",key="guide_ar")
st.sidebar.button("Start over",key="guide_reset",on_click=reset)
st.sidebar.caption("Fictional data only. No company data, uploads, or real actions.")
scenario_name,observed_service,story=EXAMPLES[name]
if st.session_state.get("guide_source")!=name:
    raw=demo(scenario_name)
    frame,_=prepare(raw)
    st.session_state.guide_data=(raw,frame)
    st.session_state.guide_source=name
raw,frame=st.session_state.guide_data
onset=int(frame.time.iloc[150])
cutoff=int(frame.time.iloc[160])
step=st.session_state.get("guide_step",1)
events=st.session_state.get("guide_events")
snapshot=st.session_state.get("guide_snapshot")
st.progress(step/4,text=f"Step {step} of 4 · "+["Observe the problem","Understand the evidence","Compare solutions","Record a decision"][step-1])
st.warning("Research demonstration. All financial amounts are hypothetical. Nothing is executed in a real system.")

if step==1:
    st.header("1. What is happening?")
    st.markdown(f"**{story}**")
    st.write("Imagine you are reviewing a company's online service. Look at the response times and failed requests before deciding whether to investigate.")
    help_ar("تخيلي أنك تراجعين نظام شركة. الرسم يوضح سرعة الرد ونسبة الطلبات الفاشلة قبل وبعد بداية الفترة التي نراجعها.")
    data=raw[raw.service.eq(observed_service)].sort_values("timestamp").iloc[:161].copy()
    baseline=data.iloc[:150]
    recent=data.iloc[150:]
    a,b,c=st.columns(3)
    a.metric("Service being observed",observed_service)
    b.metric("Typical response time",f"{baseline.latency_ms.median():.0f} ms")
    c.metric("Response time in review",f"{recent.latency_ms.median():.0f} ms",
             f"{recent.latency_ms.median()-baseline.latency_ms.median():+.0f} ms",delta_color="off")
    fig=px.line(data,x="timestamp",y="latency_ms",labels={"timestamp":"Replay time (UTC)","latency_ms":"Response time (ms)"})
    fig.add_vline(x=pd.to_datetime(onset,unit="s",utc=True).timestamp()*1000,line_dash="dash")
    fig.update_layout(height=280,margin=dict(l=10,r=10,t=10,b=10))
    st.plotly_chart(fig)
    st.caption("Dashed line = selected review start. Only observations through the review cutoff are shown; the example start is predefined.")
    with st.expander("See the actual measurements"):
        st.dataframe(data[["timestamp","latency_ms","error_pct"]],hide_index=True)
    if st.button("Investigate this example",type="primary",key="guide_investigate"):
        try:
            st.session_state.guide_events=review(raw,onset,cutoff,ACTOR,
                "Viewer requested review of the predefined fictional observation.","confirmed")
            next_step(2)
        except ValueError as exc:
            st.error(str(exc))
    st.caption("You are explicitly confirming a fictional observation for review, not certifying that a fault exists.")

elif step==2:
    st.header("2. What might be causing it?")
    evidence=events[-1]["payload"]
    ranking=evidence["ranking"]
    if ranking:
        st.subheader(f"Leading hypothesis: {ranking[0]}")
        st.write("The service has the strongest sustained abnormal measurements under the research rules. This is a hypothesis, not proof.")
        help_ar(f"التحليل يرجّح خدمة {ranking[0]} كسبب محتمل. هذا ترجيح مبني على البيانات، وليس تأكيدًا للسبب الحقيقي.")
        st.write("Other candidates: "+(", ".join(ranking[1:]) or "None meet the evidence rules"))
    else:
        st.info("No sufficiently supported leading cause. The model abstained.")
        help_ar("النظام ما حصل دليل كافٍ لتحديد السبب. الأفضل ما نخترع تشخيصًا.")
    rows=pd.DataFrame(evidence["evidence"])
    if not rows.empty:
        if ranking:
            lead=rows[rows.service.eq(ranking[0])].iloc[0]
            suffix=lead.metric.split("_",1)[-1]
            labels={"cpu":("CPU utilization","%"),"memory":("Memory utilization","%"),"latency_ms":("Response time"," ms"),"error_pct":("Failed requests","%")}
            metric,unit=labels.get(suffix,(str(lead.metric),""))
            st.markdown(f"**Why this service?** Its strongest unusual measurement was {metric.lower()}.")
            a,b=st.columns(2)
            a.metric("Typical "+metric.lower(),f"{lead.baseline_median:.2f}{unit}")
            b.metric("During review",f"{lead.incident_median:.2f}{unit}")
            st.caption("These are historical medians, not a prediction or a confirmed causal relationship.")
        rows=rows.sort_values("median_abs_z",ascending=False)
        chart=px.bar(rows,x="median_abs_z",y="service",orientation="h",
                     labels={"median_abs_z":"Deviation score (higher = more unusual)","service":"Service"})
        chart.update_layout(height=320,yaxis={"categoryorder":"total ascending"},margin=dict(l=10,r=10,t=10,b=10))
        st.plotly_chart(chart)
        st.caption("Scores measure abnormality relative to historical readings, not probability of failure.")
        with st.expander("Evidence and technical details"):
            st.dataframe(rows[["service","metric","baseline_median","incident_median","median_abs_z","observed_fraction"]].rename(columns={
                "service":"Service","metric":"Strongest unusual metric","baseline_median":"Typical value",
                "incident_median":"Review value","median_abs_z":"Deviation score","observed_fraction":"Observed fraction"}),hide_index=True)
            for note in evidence["uncertainty"]:
                st.caption(note)
    if ranking:
        st.write("Next, choose assumptions and compare possible responses to this example. The available illustrative twin covers Database and Network only.")
        if st.button("Continue to compare solutions",type="primary",key="guide_to_compare"):
            next_step(3)
    else:
        st.write("There is no defensible reason to simulate a repair based on this investigation. Start another example to explore interventions.")
    st.button("Try another example",key="guide_again",on_click=reset)

elif step==3:
    st.header("3. Which response makes sense?")
    st.write("A simulation estimates what could happen under the assumptions you choose. It does not predict actual company losses.")
    help_ar("نجرب الحلول افتراضيًا ونقارن تكلفة كل حل مع تأثير المشكلة على الشركة. الأرقام افتراضية وليست خسائر حقيقية.")
    with st.form("guide_assumptions"):
        st.caption("These editable assumptions describe a fictional two-hour business scenario. Capability lost is a human assumption, not CPU usage. The budget limits the direct intervention cost, not the total business impact.")
        target=st.selectbox("Service to simulate",["Database","Network"],index=0 if observed_service=="Database" else 1,key="guide_target")
        severity=st.slider("Assumed service capability lost (%)",1,100,30,key="guide_severity")/100
        rate=st.number_input("Business contribution exposed per hour (OMR)",0.,1e7,600.,key="guide_rate")
        budget=st.number_input("Maximum intervention budget (OMR)",0.,1e7,200.,key="guide_budget")
        with st.expander("Optional forecast-based timing"):
            timing=st.radio("When should the assumed problem begin?",["At the reviewed onset","Use forecast threshold paths"],key="guide_timing")
            threshold=st.slider("CPU warning threshold (%)",50,100,85,key="guide_threshold")
            st.caption("Forecast paths are conditional scenarios, not probabilities. The selected service's past CPU is forecast.")
        compare=st.form_submit_button("Compare solutions",type="primary")
    if compare:
        try:
            ctx=None
            if timing=="Use forecast threshold paths":
                lock=json.loads((ROOT/"adaptive_policy_lock.json").read_text())
                ctx=forecast_service(raw,target,"cpu",cutoff,Policy(*lock["policy"]),threshold)
            result=scenario(events,target,severity,rate,budget,ACTOR,
                "Viewer selected the displayed fictional service mapping and assumptions; capability loss is not inferred from telemetry.",ctx)
            st.session_state.guide_snapshot=result
            st.session_state.pop("guide_decision",None)
            st.session_state.pop("guide_pdf",None)
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    if snapshot:
        st.subheader("Your comparison")
        c=snapshot["paths"][0]["config"]
        st.caption(f"Recorded assumptions: {snapshot['service']}; {c['streams'][0]['rate_omr_hour']:,.2f} OMR/hour; {c['constraints']['budget_omr']:,.2f} OMR intervention budget. Re-submit after editing.")
        context=snapshot["forecast_context"]
        if context:
            st.write("Forecast signal: "+context["warning"]["status"])
            f=pd.DataFrame(context["forecast"])
            st.line_chart(f.set_index("lead")[["lower","point","upper"]])
            st.caption("Empirical utilization interval, not a financial confidence interval.")
        labels=[p["path"] for p in snapshot["paths"]]
        path=st.selectbox("Scenario path to view",labels,key="guide_path")
        selected_path=next(p for p in snapshot["paths"] if p["path"]==path)
        rows=cost_rows(selected_path)
        ref=next(r for r in selected_path["comparison"] if r["name"]=="No action")
        eligible=[r for r in selected_path["comparison"] if r["name"] in snapshot["feasible"]]
        cols=st.columns(3)
        cols[0].metric("Modeled cost without action",f"{ref['total_omr']:,.3f} OMR")
        if eligible:
            best=min(eligible,key=lambda r:(r["total_omr"],r["name"]))
            cols[1].metric("Lowest cost among selectable plans",f"{best['total_omr']:,.3f} OMR")
            cols[2].metric("Difference from no action",f"{ref['total_omr']-best['total_omr']:,.3f} OMR")
            st.write(f"**{best['name']}** has the lowest modeled cost on this path among plans feasible across all paths. This is not an automatic recommendation.")
        else:
            cols[1].metric("Selectable plans","None")
            cols[2].metric("Difference","Not applicable")
            st.info("No plan meets all modeled constraints across the compared paths. You can defer.")
        chart=px.bar(rows,x="Option",y=["Business impact (OMR)","Action cost (OMR)"],
                     labels={"value":"Modeled total cost (OMR)","variable":"Cost component"},barmode="stack")
        chart.update_layout(height=320,margin=dict(l=10,r=10,t=10,b=10),legend_title_text="")
        st.plotly_chart(chart)
        st.dataframe(rows[["Option","Total (OMR)","Within limits","Reason"]],hide_index=True)
        st.caption("Within limits refers to this displayed path; the decision menu requires feasibility across every compared path.")
        with st.expander("What do the options mean?"):
            st.write("No action: leave the fictional impairment unchanged. Restart: briefly interrupt and then partially restore the database. Repair: assume a corrective intervention. Redistribute: shift part of the workload. All effects, durations and direct costs come from the illustrative twin, not measured real interventions.")
        if st.button("Continue to decision",type="primary",key="guide_to_decision"):
            next_step(4)

else:
    st.header("4. Make and document your decision")
    st.write("Choose a plan that meets the modeled constraints, or defer until you have better evidence. Nothing is executed.")
    help_ar("اختاري حلًا من الخيارات المتاحة أو أجّلي القرار. التقرير يسجل قرارك فقط ولا ينفذ أي إجراء.")
    with st.form("guide_decision_form"):
        choice=st.selectbox("Your decision",["Defer decision",*snapshot["feasible"]],key="guide_choice")
        rationale=st.text_area("Why did you choose this?",value="Defer pending independent verification of the fictional assumptions.",max_chars=2000,key="guide_reason")
        save=st.form_submit_button("Record decision and create report",type="primary")
    if save:
        try:
            result=decide(events,snapshot,choice,ACTOR,rationale)
            st.session_state.guide_pdf=render(result)
            st.session_state.guide_decision=result
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    recorded=st.session_state.get("guide_decision")
    if recorded and valid_snapshot(recorded):
        st.success("Recorded decision: "+recorded["decision"]+". No intervention executed.")
        st.download_button("Download decision report (PDF)",st.session_state.guide_pdf,"nexora-decision.pdf","application/pdf")
        st.download_button("Download supporting evidence (JSON)",json.dumps(recorded,ensure_ascii=False,indent=2),"nexora-evidence.json","application/json")
        st.caption("The report uses recorded inputs, not unsaved changes. PDF is English/Western encoding; JSON preserves Unicode.")
    if st.button("Back to comparison",key="guide_back"):
        next_step(3)

st.divider()
with st.expander("How was this research tested?"):
    st.write("120 previously unused RCAEval recordings were evaluated in Phase 7. Automated alert precision was below 5% for evidence fusion on both cohorts, which is why this workflow requires human review.")
    st.write("Adaptive forecasting reduced aggregate MAE by 16.08% against persistence on a separate synthetic cohort, but its interval coverage was below the 90% target.")
    st.markdown("[Full research report](https://github.com/Najla-alazri/nexora-ai/blob/main/docs/phase7-research-report.md). Open Research Archive for complete results.")
