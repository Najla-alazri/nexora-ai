from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_research_lab_launch():
    path=Path(__file__).resolve().parents[1]/"pages/1_Research_Lab.py"
    app=AppTest.from_file(str(path),default_timeout=30).run()
    assert not app.exception
    assert not app.error
    assert app.metric[0].value == "25"
    app.selectbox[0].select("development").run()
    assert not app.exception
    assert app.metric[0].value == "75"
