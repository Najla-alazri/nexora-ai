from pathlib import Path
import json
from streamlit.testing.v1 import AppTest
from src.advanced_twin import default_config


def test_advanced_lab_and_report():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"pages/8_Advanced_Decision_Lab.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.metric[0].label=="Feasible plans"
    app.text_input(key="advanced_actor").set_value("operator")
    app.text_area(key="advanced_reason").set_value("Verify cost assumptions")
    app.button(key="advanced_record").click().run()
    assert not app.exception and not app.error
    assert app.session_state["advanced_records"][0]["selected"]=="Defer decision"
    c=default_config()
    c["edges"].append(["Database","Gateway",1.])
    app.text_area(key="advanced_config").set_value(json.dumps(c)).run()
    assert not app.exception and any("cycles" in e.value for e in app.error)
