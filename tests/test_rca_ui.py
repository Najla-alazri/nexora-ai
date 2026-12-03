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


def test_verified_rca_snapshot():
    import json
    import pandas as pd
    root=Path(__file__).resolve().parents[1]
    payload=json.loads((root/"experiments/re1ob_rca_summary.json").read_text(encoding="utf-8"))
    assert payload["metadata"]["cases"]==125
    assert sum(row["cases"] for row in payload["summary"])==250
    app=AppTest.from_file(str(root/"pages/2_Root_Cause_Intelligence.py"),default_timeout=30).run()
    assert not app.exception
    table=app.dataframe[-1].value.reset_index(drop=True)
    expected=pd.DataFrame(payload["summary"])
    pd.testing.assert_frame_equal(table,expected[expected.split.eq("test")].reset_index(drop=True))
    app.selectbox(key="rca_benchmark_split").select("development").run()
    assert not app.exception
    assert app.dataframe[-1].value.cases.eq(75).all()
