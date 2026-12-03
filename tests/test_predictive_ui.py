from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_predictive_page():
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/"pages/9_Predictive_Intelligence.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.metric[0].label=="Last observed utilization"
    app.slider(key="predict_threshold").set_value(50).run()
    app.text_input(key="predict_actor").set_value("operator")
    app.text_area(key="predict_reason").set_value("Illustrative assumption")
    app.button(key="predict_bridge").click().run()
    assert not app.exception and not app.error
    assert app.session_state["predict_snapshot"]["assumed_impairment"]==.3
    app.radio(key="predict_source").set_value("CSV").run()
    assert not app.exception and any("regularly sampled" in i.value for i in app.info)


def test_measured_snapshot_cohort():
    import json
    import pandas as pd
    root=Path(__file__).resolve().parents[1]
    expected=json.loads((root/"experiments/predictive_summary.json").read_text(encoding="utf-8"))
    assert expected["metadata"]["forecast_points"]==72000
    app=AppTest.from_file(str(root/"pages/9_Predictive_Intelligence.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    app.selectbox(key="predict_eval").select("Rising demand").run()
    assert not app.exception and not app.error
    expected_rows=pd.DataFrame(expected["summary"])
    expected_rows=expected_rows[expected_rows.regime.eq("Rising demand")].reset_index(drop=True)
    pd.testing.assert_frame_equal(app.dataframe[-1].value.reset_index(drop=True),expected_rows)
