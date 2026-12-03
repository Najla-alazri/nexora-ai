"""NEXORA AI Phase 1 operations center."""
from datetime import timedelta
import pandas as pd
import plotly.express as px
import streamlit as st
from src.telemetry import generate, METRICS
from src.detection import detect, evaluate

st.set_page_config(page_title='NEXORA AI', page_icon='◈', layout='wide')
st.title('NEXORA AI | Telemetry Monitoring')
st.caption('Predict. Investigate. Simulate. Decide. • Historical monitoring preview')
mode = st.sidebar.radio('Data source', ['Synthetic replay', 'CSV historical replay'])
method = st.sidebar.selectbox('Detector', ['Robust Z-score', 'Threshold', 'Isolation Forest'])
sensitivity = st.sidebar.slider('Detection threshold (not used by fixed Threshold)', 2.0, 6.0, 4.0, .5)
if mode == 'Synthetic replay':
    scenario = st.sidebar.selectbox('Scenario', ['Database saturation', 'CPU overload', 'Memory pressure', 'Network latency', 'Normal'])
    raw = generate(scenario=scenario)
    st.info('Synthetic demonstration — not live monitoring or real company data.')
else:
    upload = st.sidebar.file_uploader('Telemetry CSV', type=['csv'])
    if upload is None:
        st.info('Upload timestamp, service, cpu, memory, latency_ms, error_pct; at least 60 rows per service.')
        st.stop()
    if upload.size > 10_000_000:
        st.error('CSV exceeds 10 MB limit.')
        st.stop()
    try:
        raw = pd.read_csv(upload)
    except Exception as exc:
        st.error(f'Cannot parse CSV: {exc}')
        st.stop()
    st.info('Historical CSV replay — not live monitoring.')
try:
    scored = detect(raw, method, sensitivity)
except (ValueError, TypeError) as exc:
    st.error(str(exc))
    st.stop()
services = st.sidebar.multiselect('Services', sorted(scored.service.unique()), default=sorted(scored.service.unique()))
minutes = st.sidebar.slider('Recent replay minutes', 1, 240, 240)
view = scored[scored.service.isin(services) & (scored.timestamp >= scored.timestamp.max() - timedelta(minutes=int(minutes)-1))]
if view.empty:
    st.warning('No observations match the filters.')
    st.stop()
cols = st.columns(4)
cols[0].metric('Flagged observations', int(view.anomaly.sum()))
cols[1].metric('Mean CPU', f'{view.cpu.mean():.1f}%')
cols[2].metric('Mean latency', f'{view.latency_ms.mean():.1f} ms')
cols[3].metric('Mean error rate', f'{view.error_pct.mean():.2f}%')
st.caption(f'Last replay timestamp: {view.timestamp.max()} | First third per service reserved for calibration.')
metric = st.selectbox('Telemetry metric', METRICS)
st.plotly_chart(px.line(view, x='timestamp', y=metric, color='service'), use_container_width=True)
st.subheader('Anomaly evidence')
severity = st.multiselect('Severity', ['Warning', 'Critical'], default=['Warning', 'Critical'])
alerts = view[view.anomaly & view.severity.isin(severity)]
st.dataframe(alerts, hide_index=True, use_container_width=True)
st.caption('Evidence is the largest metric deviation (or threshold ratio); for Isolation Forest it is a supporting proxy, not a model attribution. Flags are not proven incidents.')
st.download_button('Export filtered alerts', alerts.to_csv(index=False), 'nexora-alerts.csv', 'text/csv')
if mode == 'Synthetic replay':
    st.subheader('Synthetic evaluation — full scored window')
    for col, (label, val) in zip(st.columns(4), evaluate(scored, raw).items()):
        col.metric(label, f'{val:.1%}')
    st.caption('Scenario-specific demonstration metrics; not real-world benchmark performance.')
