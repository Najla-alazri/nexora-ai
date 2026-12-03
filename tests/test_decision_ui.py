from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_decision_lab_ui():
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/"pages/7_Decision_Lab.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.metric[0].label=="No-action exposure (OMR)"
    assert float(app.metric[0].value.replace(",",""))==583.2
    app.number_input(key="twin_rate").set_value(0.).run()
    assert not app.exception and not app.error
    assert float(app.metric[0].value.replace(",",""))==0
    app.text_input(key="twin_actor").set_value("operator")
    app.text_area(key="twin_reason").set_value("No verified costs")
    app.button(key="twin_record").click().run()
    assert not app.exception and not app.error
    record=app.session_state["twin_records"][0]
    assert record["selected"]=="Defer decision" and record["assumptions"]["streams"][0][2]==0
