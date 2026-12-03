from pathlib import Path
import json
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]


def test_manual_workflow_ui():
    app=AppTest.from_file(str(ROOT/"pages/0_Investigation_Workspace.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    app.sidebar.text_input(key="hitl_actor").set_value("demo operator")
    app.radio(key="hitl_origin").set_value("Monitoring flag").run()
    app.button(key="hitl_create").click().run()
    assert not app.exception
    assert not any(b.key=="hitl_investigate" for b in app.button)
    app.text_area(key="hitl_reason").set_value("Operator confirmed anomalous observation")
    app.button(key="hitl_review").click().run()
    assert not app.exception and not app.error
    app.text_area(key="hitl_note").set_value("Review available telemetry")
    app.button(key="hitl_investigate").click().run()
    assert not app.exception and not app.error
    app.text_area(key="hitl_disposition_note").set_value("Escalate for independent verification")
    app.button(key="hitl_close").click().run()
    assert not app.exception and not app.error
    events=app.session_state["hitl_events"]
    assert [e["action"] for e in events]==["review","investigate","disposition"]
    assert events[-1]["status"]=="closed"


def test_archive_snapshot():
    app=AppTest.from_file(str(ROOT/"pages/6_Research_Archive.py"),default_timeout=30).run()
    assert not app.exception
    app.selectbox(key="archive_experiment").select("Evidence fusion frozen holdout").run()
    assert not app.exception and not app.error
    expected=json.loads((ROOT/"experiments/fusion_holdout_summary.json").read_text())
    assert app.dataframe[0].value.cases.tolist()==[r["cases"] for r in expected["summary"]]


def test_navigation_default():
    app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30).run()
    assert not app.exception
    assert any("Investigation Workspace" in t.value for t in app.title)


def test_review_preview_tracks_selected_candidate():
    app=AppTest.from_file(str(ROOT/"pages/0_Investigation_Workspace.py"),default_timeout=30).run()
    onset=app.selectbox(key="hitl_onset")
    onset.select_index(40).run()
    first=app.selectbox(key="hitl_onset").value
    app.button(key="hitl_create").click().run()
    app.selectbox(key="hitl_onset").select_index(160).run()
    app.button(key="hitl_create").click().run()
    assert not app.exception and not app.error
    cases=app.session_state["hitl_cases"]
    assert len(cases)==2
    app.selectbox(key="hitl_case").select(cases[0]["id"]).run()
    assert not app.exception and not app.error
    assert int(app.dataframe[1].value.time.max())==first
    app.selectbox(key="hitl_scenario").select("Normal").run()
    assert not app.exception and not app.error
    assert not any(b.key=="hitl_review" for b in app.button)
