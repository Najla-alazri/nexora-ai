import json
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest


def test_v2_research_page_and_measured_summary():
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/"pages/4_Incident_Intelligence_V2.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.metric[0].label=="Confirmed episodes"
    expected=json.loads((root/"experiments/v2_development_summary.json").read_text(encoding="utf-8"))
    pd.testing.assert_frame_equal(app.dataframe[-1].value.reset_index(drop=True),pd.DataFrame(expected["summary"]))
    if (root/"experiments/v2_holdout_summary.json").exists():
        app.selectbox(key="v2_cohort").select("Frozen holdout — RE1-TT").run()
        assert not app.exception and not app.error
        expected=json.loads((root/"experiments/v2_holdout_summary.json").read_text(encoding="utf-8"))
        pd.testing.assert_frame_equal(app.dataframe[-1].value.reset_index(drop=True),pd.DataFrame(expected["summary"]))
    app.radio(key="v2_source").set_value("Wide telemetry CSV").run()
    assert not app.exception
    assert any("No injected onset" in i.value for i in app.info)
