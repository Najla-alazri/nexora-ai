import pytest


def test_app():
    pytest.importorskip('streamlit')
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file('app.py', default_timeout=30).run()
    assert not app.exception
