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
    next(b for b in app.button if b.label=="Record review and investigate if confirmed").click().run()
    assert not app.exception and not app.error
    assert app.session_state["exec_events"][-1]["action"]=="investigate"
    app.text_area(key="exec_mapping").set_value("Assumed database mapping")
    next(b for b in app.button if b.label=="Compare conditional plans").click().run()
    assert not app.exception and not app.error
    app.text_area(key="exec_justification").set_value("Defer for verification")
    next(b for b in app.button if b.label=="Record decision and generate PDF").click().run()
    assert not app.exception and not app.error
    assert app.session_state["exec_pdf"].startswith(b"%PDF")
    app.selectbox(key="exec_demo").select("Normal").run()
    assert not app.exception and "exec_decision" not in app.session_state


def test_clear_exec_session(monkeypatch):
    monkeypatch.delenv("NEXORA_LOCAL_DATA",raising=False)
    app=AppTest.from_file(str(ROOT/"pages/00_Executive_Center.py"),default_timeout=30).run()
    app.text_input(key="exec_actor").set_value("operator")
    app.text_area(key="exec_reason").set_value("review")
    next(b for b in app.button if b.label=="Record review and investigate if confirmed").click().run()
    app.button(key="exec_clear").click().run()
    assert not app.exception and not app.error
    assert app.text_input(key="exec_actor").value==""
    assert "exec_events" not in app.session_state


def test_guided_demo_and_recorded_reviewer(monkeypatch):
    monkeypatch.delenv("NEXORA_LOCAL_DATA",raising=False)
    app=AppTest.from_file(str(ROOT/"pages/00_Executive_Center.py"),default_timeout=30).run()
    app.button(key="exec_example").click().run()
    assert not app.exception and not app.error
    assert app.text_input(key="exec_actor").value=="Demo reviewer"
    next(b for b in app.button if b.label=="Record review and investigate if confirmed").click().run()
    app.text_input(key="exec_actor").set_value("Unsaved edit")
    next(b for b in app.button if b.label=="Compare conditional plans").click().run()
    assert not app.exception and not app.error
    assert app.session_state["exec_snapshot"]["reviewer"]=="Demo reviewer"
    next(b for b in app.button if b.label=="Record decision and generate PDF").click().run()
    assert not app.exception and not app.error
    assert app.session_state["exec_decision"]["reviewer"]=="Demo reviewer"
