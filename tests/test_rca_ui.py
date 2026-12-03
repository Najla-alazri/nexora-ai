from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_rca_page():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"pages/2_Root_Cause_Intelligence.py"),default_timeout=30).run()
    assert not app.exception
    assert not app.error
    assert app.metric[0].value=="Database"
    app.sidebar.selectbox[0].select("Normal").run()
    assert not app.exception
    assert any("Ranking withheld" in w.value for w in app.warning)
