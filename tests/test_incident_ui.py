from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_incident_center():
    path=Path(__file__).resolve().parents[1]/"pages/3_Incident_Center.py"
    app=AppTest.from_file(str(path),default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.metric[0].label=="Detected episodes"
    app.sidebar.radio[0].set_value("Wide telemetry CSV").run()
    assert not app.exception
    assert any("No onset field" in i.value for i in app.info)


def test_measured_e2e_snapshot_and_cohort():
    import json
    import pandas as pd
    root=Path(__file__).resolve().parents[1]
    payload=json.loads((root/"experiments/re1_e2e_summary.json").read_text(encoding="utf-8"))
    assert payload["metadata"]["cases"]==250
    assert sum(row["cases"] for row in payload["summary"])==500
    app=AppTest.from_file(str(root/"pages/3_Incident_Center.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    summary=pd.DataFrame(payload["summary"])
    expected=summary[summary.dataset.eq("RE1-SS") & summary.split.eq("external")].reset_index(drop=True)
    pd.testing.assert_frame_equal(app.dataframe[-1].value.reset_index(drop=True),expected)
    app.selectbox(key="e2e_cohort").select("RE1-OB / test").run()
    assert not app.exception and not app.error
    expected=summary[summary.dataset.eq("RE1-OB") & summary.split.eq("test")].reset_index(drop=True)
    pd.testing.assert_frame_equal(app.dataframe[-1].value.reset_index(drop=True),expected)
    assert any("not operationally reliable" in warning.value for warning in app.warning)
