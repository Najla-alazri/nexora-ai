from pathlib import Path
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]


def test_executive_journey(monkeypatch):
    monkeypatch.delenv("NEXORA_LOCAL_DATA",raising=False)
    app=AppTest.from_file(str(ROOT/"pages/00_Executive_Center.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.radio(key="exec_source").options==["Synthetic demonstration"]
    app.text_input(key="exec_actor").set_value("operator")
    app.text_area(key="exec_reason").set_value("Review observed telemetry")
    app.button[1].click().run()
    assert not app.exception and not app.error
    assert app.session_state["exec_events"][-1]["action"]=="investigate"
    app.text_area(key="exec_mapping").set_value("Assumed database mapping")
    app.button[2].click().run()
    assert not app.exception and not app.error
    app.text_area(key="exec_justification").set_value("Defer for verification")
    app.button[3].click().run()
    assert not app.exception and not app.error
    assert app.session_state["exec_pdf"].startswith(b"%PDF")
    app.selectbox(key="exec_demo").select("Normal").run()
    assert not app.exception and "exec_decision" not in app.session_state
