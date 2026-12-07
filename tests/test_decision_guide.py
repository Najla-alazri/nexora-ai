from pathlib import Path

from streamlit.testing.v1 import AppTest
from src.product import valid_snapshot

ROOT=Path(__file__).resolve().parents[1]


def click(app,label):
    next(b for b in app.button if b.label==label).click().run()
    assert not app.exception and not app.error


def test_complete_beginner_journey():
    app=AppTest.from_file(str(ROOT/"pages/00_Decision_Guide.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    click(app,"Investigate this example")
    assert app.session_state["guide_events"][-1]["payload"]["ranking"][0]=="Database"
    assert any("Typical " in m.label for m in app.metric)
    click(app,"Continue to compare solutions")
    click(app,"Compare solutions")
    s=app.session_state["guide_snapshot"]
    assert valid_snapshot(s)
    assert s["service"]=="Database"
    click(app,"Continue to decision")
    click(app,"Record decision and create report")
    assert app.session_state["guide_pdf"].startswith(b"%PDF")
    assert valid_snapshot(app.session_state["guide_decision"])
    app.selectbox(key="guide_example").select("Network slowdown").run()
    assert not app.exception and "guide_decision" not in app.session_state
    assert "guide_events" not in app.session_state


def test_normal_operation_abstains():
    app=AppTest.from_file(str(ROOT/"pages/00_Decision_Guide.py"),default_timeout=30).run()
    app.selectbox(key="guide_example").select("Normal operation").run()
    click(app,"Investigate this example")
    assert not app.session_state["guide_events"][-1]["payload"]["ranking"]
    assert not any(b.label=="Continue to compare solutions" for b in app.button)


def test_forecast_and_arabic_help():
    app=AppTest.from_file(str(ROOT/"pages/00_Decision_Guide.py"),default_timeout=30).run()
    app.checkbox(key="guide_ar").check().run()
    assert any("تخيلي" in i.value for i in app.info)
    app.selectbox(key="guide_example").select("Network slowdown").run()
    click(app,"Investigate this example")
    click(app,"Continue to compare solutions")
    app.radio(key="guide_timing").set_value("Use forecast threshold paths")
    click(app,"Compare solutions")
    assert len(app.session_state["guide_snapshot"]["paths"])==3
    click(app,"Start over")
    assert "guide_snapshot" not in app.session_state


def test_reset_after_recorded_report():
    app=AppTest.from_file(str(ROOT/"pages/00_Decision_Guide.py"),default_timeout=30).run()
    for label in ("Investigate this example","Continue to compare solutions","Compare solutions",
                  "Continue to decision","Record decision and create report"):
        click(app,label)
    assert app.session_state["guide_pdf"].startswith(b"%PDF")
    click(app,"Start over")
    for key in ("guide_pdf","guide_decision","guide_events","guide_snapshot","guide_step"):
        assert key not in app.session_state
    assert any(b.label=="Investigate this example" for b in app.button)
