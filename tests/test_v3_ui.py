import json
from pathlib import Path
import pandas as pd
from streamlit.testing.v1 import AppTest


def test_v3_page_and_measured_cohorts():
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/"pages/5_Adaptive_Incident_Intelligence.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.metric[0].label=="Service episodes"
    expected=json.loads((root/"experiments/v3_holdout_summary.json").read_text(encoding="utf-8"))
    pd.testing.assert_frame_equal(app.dataframe[-1].value.reset_index(drop=True),pd.DataFrame(expected["summary"]))
    app.selectbox(key="v3_cohort").select("Development — RE1-OB").run()
    assert not app.exception and not app.error
    expected=json.loads((root/"experiments/v3_development_summary.json").read_text(encoding="utf-8"))
    pd.testing.assert_frame_equal(app.dataframe[-1].value.reset_index(drop=True),pd.DataFrame(expected["summary"]))
    app.radio(key="v3_source").set_value("Wide telemetry CSV").run()
    assert not app.exception
    assert any("no ground truth" in i.value for i in app.info)
