from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_archive_frozen_protocol():
    root=Path(__file__).resolve().parents[1]
    app=AppTest.from_file(str(root/"pages/6_Research_Archive.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    assert any("Phase 7 frozen protocol" in e.label for e in app.expander)
    if (root/"experiments/phase7_external_summary.json").exists():
        app.selectbox(key="archive_experiment").select("Phase 7 — external ablations").run()
        assert not app.exception and not app.error
        assert len(app.dataframe)>=3
