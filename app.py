"""NEXORA AI navigation — operational workflow first, research preserved separately."""
import streamlit as st
from src.product import local_mode

st.set_page_config(page_title="NEXORA AI",page_icon="◈",layout="wide")
pages={
    "Operations":[
        st.Page("pages/00_Decision_Guide.py",title="Executive Center",default=True),
        st.Page("pages/00_Executive_Center.py",title="Technical Executive Workspace"),
        st.Page("pages/0_Investigation_Workspace.py",title="Investigation Workspace"),
        st.Page("pages/0_Monitoring.py",title="Telemetry Monitoring"),
        st.Page("pages/7_Decision_Lab.py",title="Digital Twin & Decision Lab"),
        st.Page("pages/8_Advanced_Decision_Lab.py",title="Advanced Decision Lab"),
        st.Page("pages/9_Predictive_Intelligence.py",title="Predictive Intelligence"),
        st.Page("pages/10_Adaptive_Forecasting.py",title="Adaptive Forecasting & Risk"),
    ],
    "Research & evidence":[
        st.Page("pages/6_Research_Archive.py",title="Research Archive"),
        st.Page("pages/1_Research_Lab.py",title="Detection Benchmark"),
        st.Page("pages/2_Root_Cause_Intelligence.py",title="Known-onset RCA"),
        st.Page("pages/3_Incident_Center.py",title="Automatic Replay V1"),
        st.Page("pages/4_Incident_Intelligence_V2.py",title="Hybrid V2"),
        st.Page("pages/5_Adaptive_Incident_Intelligence.py",title="Adaptive V3"),
    ],
}
if not local_mode():
    pages={"Operations":[pages["Operations"][0]],"Research & evidence":[pages["Research & evidence"][0]]}
st.navigation(pages).run()
