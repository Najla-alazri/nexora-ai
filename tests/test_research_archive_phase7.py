import json
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]


def test_archive_frozen_protocol():
    app=AppTest.from_file(str(ROOT/"pages/6_Research_Archive.py"),default_timeout=30).run()
    assert not app.exception and not app.error
    assert any("Phase 7 frozen protocol" in e.label for e in app.expander)
    app.selectbox(key="archive_experiment").select("Phase 7 — external ablations").run()
    app.selectbox(key="phase7_cohort").select("RE3-SS").run()
    app.selectbox(key="phase7_comparator").select("Fixed Z").run()
    assert not app.exception and not app.error
    payload=json.loads((ROOT/"experiments/phase7_external_summary.json").read_text())
    expected=pd.DataFrame(payload["contrasts"])
    expected=expected[expected.dataset.eq("RE3-SS")&expected.comparator.eq("Fixed Z")]
    pd.testing.assert_frame_equal(app.dataframe[-2].value.reset_index(drop=True),expected.reset_index(drop=True))
    assert app.dataframe[-1].value.cases.sum()==210


def test_verified_snapshot_completeness():
    p=json.loads((ROOT/"experiments/phase7_external_summary.json").read_text())
    lock=json.loads((ROOT/"experiments/phase7_protocol.json").read_text())
    assert p["source_run"]==47091880296 and p["reproduction"]["verified"]
    assert p["metadata"]["revision"]==lock["revision"]
    assert p["metadata"]["evaluated"]==lock["cohorts"]
    assert p["metadata"]["quarantined"]==[]
    assert p["metadata"]["case_method_records"]==840
    summary=pd.DataFrame(p["summary"])
    failures=pd.DataFrame(p["failures"])
    contrasts=pd.DataFrame(p["contrasts"])
    assert len(summary)==14 and len(contrasts)==48 and len(failures)==51
    assert not summary.duplicated(["dataset","method"]).any()
    assert not contrasts.duplicated(["dataset","comparator","metric"]).any()
    assert set(summary.method)==set(lock["methods"])
    assert summary.cases.sum()==840 and summary.calibration_overlaps.sum()==0
    assert summary.cases.eq(summary.supported).all()
    assert contrasts.valid_resamples.eq(2000).all()
    for row in summary.itertuples():
        subset=failures[failures.dataset.eq(row.dataset)&failures.method.eq(row.method)]
        assert subset.cases.sum()==row.cases
        assert subset.loc[subset.failure.eq("correct leading service"),"cases"].sum()==row.top1_cases
        assert row.alert_precision==row.matched_cases/row.alerts
