"""Offline research dashboard for generated benchmark outputs."""
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Research Lab | NEXORA AI", layout="wide")
st.title("NEXORA AI | Research Lab")
st.caption("RCAEval RE1-OB • controlled fault experiments • pre/post-injection proxy labels")
path = Path(__file__).resolve().parents[1] / "data/processed/benchmark/case-results.csv"
upload = st.file_uploader("Load benchmark case-results.csv", type=["csv"])
source = upload if upload is not None else path if path.exists() else None
if source is None:
    bundled = Path(__file__).resolve().parents[1] / "experiments/re1ob_verified_summary.json"
    if bundled.exists():
        import json
        payload = json.loads(bundled.read_text(encoding="utf-8"))
        st.info("Verified benchmark snapshot from GitHub Actions. Upload case-results.csv for individual case and fault filters.")
        st.caption(f"Dataset revision: {payload['metadata']['revision']}")
        st.markdown("[View verified execution](https://github.com/Najla-alazri/nexora-ai/actions/runs/47044176147)")
        split = st.selectbox("Case split", ["test","validation","development"])
        summary = pd.DataFrame(payload["summary"])
        view = summary[summary.split.eq(split)]
        st.metric("Unique evaluated cases", int(view.cases.iloc[0]))
        st.plotly_chart(px.bar(view, x="method", y=["f1","fpr"], barmode="group", labels={"value":"Case-macro rate","variable":"Metric"}))
        st.dataframe(view, hide_index=True)
        st.download_button("Download verified summary", view.to_csv(index=False), "verified-summary.csv","text/csv")
        st.caption("Pre/post-injection proxy labels; delay averaged only over detected cases. Full case-level output is available in the workflow artifact.")
    else:
        st.info("No benchmark results loaded. Run python -m scripts.run_full_benchmark or download the benchmark artifact from GitHub Actions and upload case-results.csv.")
    st.stop()
try:
    df = pd.read_csv(source)
    required = {"case","split","fault","method","f1","fpr","precision","recall","delay_seconds","scored_rows"}
    if not required.issubset(df.columns) or df.empty or df.duplicated(["case","method"]).any():
        raise ValueError("Invalid benchmark result schema")
    for col in ["f1","fpr","precision","recall"]:
        df[col] = pd.to_numeric(df[col], errors="raise")
        if not df[col].between(0,1).all():
            raise ValueError(f"Invalid {col}")
    if not df.split.isin(["development","validation","test"]).all():
        raise ValueError("Invalid split")
except (ValueError, TypeError, pd.errors.ParserError) as exc:
    st.error(str(exc))
    st.stop()
st.warning("Results are supplied by a local or uploaded experiment file, not live monitoring. Uploaded files are not independently authenticated.")
split = st.selectbox("Case split", ["test","validation","development"])
faults = st.multiselect("Fault types", sorted(df.fault.unique()), default=sorted(df.fault.unique()))
view = df[df.split.eq(split) & df.fault.isin(faults)]
if view.empty:
    st.warning("No matching cases.")
    st.stop()
st.metric("Unique evaluated cases", view.case.nunique())
summary = view.groupby("method")[["f1","fpr","precision","recall"]].mean().reset_index()
st.plotly_chart(px.bar(summary, x="method", y=["f1","fpr"], barmode="group", labels={"value":"Case-macro rate","variable":"Metric"}))
st.dataframe(summary, hide_index=True)
st.caption("Macro averages give each case equal weight. Delay is conditional on detection; missing means no post-injection alert.")
st.dataframe(view, hide_index=True)
st.download_button("Download selected cases", view.to_csv(index=False), "research-selection.csv","text/csv")
