from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / 'pages/0_Monitoring.py'


@pytest.mark.parametrize('method', ['Robust Z-score', 'Threshold', 'Isolation Forest'])
def test_app(method):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    app.sidebar.selectbox[0].select(method).run()
    assert not app.exception
    assert not app.error
    metrics = {metric.label: metric.value for metric in app.metric}
    assert int(metrics['Flagged observations']) > 0
    assert 'F1' in metrics


def test_empty_filter_and_csv_prompt():
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    app.sidebar.multiselect[0].set_value([]).run()
    assert not app.exception
    assert any('No observations' in warning.value for warning in app.warning)
    app.sidebar.radio[0].set_value('CSV historical replay').run()
    assert not app.exception
    assert any('Upload timestamp' in info.value for info in app.info)
