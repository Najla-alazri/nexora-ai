"""Repeatable synthetic demonstration; UUIDs/timestamps differ."""
import json
from pathlib import Path

from src.product import demo,prepare,review,scenario,decide,comparison,valid_snapshot
from src.executive_pdf import render


def main():
    out=Path("data/processed/portfolio-demo")
    out.mkdir(parents=True,exist_ok=True)
    raw=demo("Database saturation")
    frame,source=prepare(raw)
    events=review(raw,int(frame.time.iloc[150]),int(frame.time.iloc[160]),"Demo reviewer",
                  "Synthetic database saturation observed; review bounded evidence.","confirmed")
    s=scenario(events,"Database",.3,600,200,"Demo reviewer","Illustrative mapping and capability-loss assumption.")
    d=decide(events,s,"Defer decision","Demo reviewer","Defer pending independent verification.")
    assert valid_snapshot(d)
    (out/"decision.json").write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"executive-brief.pdf").write_bytes(render(d))
    result={"source_sha256":source,"ranking":events[-1]["payload"]["ranking"],
            "decision":d["decision"],"comparison":comparison(s).to_dict("records")}
    (out/"analytical-summary.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("PORTFOLIO_DEMO",json.dumps(result),flush=True)


if __name__=="__main__":
    main()
