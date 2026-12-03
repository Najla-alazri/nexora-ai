from io import BytesIO
import pytest
from pypdf import PdfReader

from src.product import demo,read_telemetry,prepare,review,scenario,decide,valid_snapshot,comparison
from src.executive_pdf import render


def test_integrated_decision_and_pdf():
    f=demo("Database saturation")
    wide,_=prepare(f)
    events=review(f,int(wide.time.iloc[150]),int(wide.time.iloc[160]),"operator","Observed","confirmed")
    assert events[-1]["action"]=="investigate"
    s=scenario(events,"Database",.6,600,200,"operator","Explicit mapping")
    d=decide(events,s,"Defer decision","operator","Review & <verify>")
    assert valid_snapshot(d) and len(comparison(s))>=2
    pdf=render(d)
    reader=PdfReader(BytesIO(pdf))
    text=" ".join(p.extract_text() for p in reader.pages)
    assert "Defer decision" in text and "Research prototype" in text and d["sha256"] in text.replace("\n","")
    assert "Review & <verify>" in text
    d["reason"]="tampered"
    with pytest.raises(ValueError):
        render(d)


def test_confirmation_and_stale_scenario():
    f=demo("Normal")
    wide,_=prepare(f)
    args=(f,int(wide.time.iloc[150]),int(wide.time.iloc[160]),"operator","Observed")
    e=review(*args,"dismissed")
    with pytest.raises(ValueError):
        scenario(e,"Database",.3,600,200,"operator","mapping")
    e=review(*args,"confirmed")
    s=scenario(e,"Database",.3,600,0,"operator","mapping")
    with pytest.raises(ValueError):
        decide(e,s,"Repair both","operator","reason")
    with pytest.raises(ValueError):
        decide(review(*args,"confirmed"),s,"Defer decision","operator","reason")


def test_upload_bounds_and_schema():
    f=demo("Normal")
    raw=f.to_csv(index=False).encode()
    assert len(read_telemetry(raw))==len(f)
    for bad in [b"x"*2000001,b"timestamp,service,secret\n1,x,y",b"\xff",f.assign(service="=malicious").to_csv(index=False).encode(),
                f.assign(secret="private").to_csv(index=False).encode()]:
        with pytest.raises(ValueError):
            read_telemetry(bad)


def test_forecast_context_and_conditional_paths():
    from src.product import forecast_service
    from src.adaptive_forecast import Policy
    f=demo("Database saturation")
    wide,_=prepare(f)
    onset,cutoff=int(wide.time.iloc[150]),int(wide.time.iloc[160])
    e=review(f,onset,cutoff,"operator","observed","confirmed")
    ctx=forecast_service(f,"Database","cpu",cutoff,Policy(60,2),85)
    s=scenario(e,"Database",.3,600,200,"operator","mapping",ctx)
    assert len(s["paths"])==3 and s["forecast_context"]["model"]["as_of"]==cutoff
    assert s["forecast_context"]["model"]["observed_service"]=="Database"
    d=decide(e,s,"Defer decision","operator","review")
    assert render(d).startswith(b"%PDF")


def test_malformed_csv_row_rejected():
    raw=b"timestamp,service,cpu,memory,latency_ms,error_pct\n2026-01-01T00:00:00Z,a,2,3,4,5,extra\n"
    with pytest.raises(ValueError):
        read_telemetry(raw)


def test_scoped_plan_labels_and_reviewer_binding():
    f=demo("Normal")
    wide,_=prepare(f)
    e=review(f,int(wide.time.iloc[150]),int(wide.time.iloc[160]),"operator","Observed","confirmed")
    with pytest.raises(ValueError):
        scenario(e,"Network",.3,600,200,"other","mapping")
    s=scenario(e,"Network",.3,600,200,"operator","mapping")
    names=[r["name"] for r in s["paths"][0]["comparison"]]
    assert names==["No action","Repair Network","Redistribute Network workload"]
    with pytest.raises(ValueError):
        decide(e,s,"Defer decision","other","reason")
