from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_incident_center():
    path=Path(__file__).resolve().parents[1]/"pages/3_Incident_Center.py"
    app=AppTest.from_file(str(path),default_timeout=30).run()
    assert not app.exception and not app.error
    assert app.metric[0].label=="Detected episodes"
    app.sidebar.radio[0].set_value("Wide telemetry CSV").run()
    assert not app.exception
    assert any("No onset field" in i.value for i in app.info)
