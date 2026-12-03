from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_adaptive_page_and_bridge():
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/"pages/10_Adaptive_Forecasting.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.metric[0].label=="Selected model"
    app.text_input(key="adapt_actor").set_value("operator")
    app.text_area(key="adapt_reason").set_value("Illustrative assumptions")
    app.button(key="adapt_bridge").click().run()
    assert not app.exception and not app.error
    assert len(app.session_state["adaptive_scenario"]["cases"])==3
    app.selectbox(key="adapt_eval_horizon").select(10).run()
    assert not app.exception and not app.error
    assert app.dataframe[-1].value.horizon.eq(10).all()


def test_holdout_snapshot_and_regime_switch():
    import json
    import pandas as pd
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/"pages/10_Adaptive_Forecasting.py"),default_timeout=30).run()
    app.selectbox(key="adapt_cohort").select("Frozen holdout").run()
    app.selectbox(key="adapt_eval_regime").select("Reversal").run()
    assert not app.exception and not app.error
    expected=json.loads((root/"experiments/adaptive_holdout_summary.json").read_text())
    assert expected["metadata"]["points"]==99000
    pd.testing.assert_frame_equal(app.dataframe[-3].value,pd.DataFrame(expected["summary"]))
    assert app.dataframe[-2].value.regime.eq("Reversal").all()
