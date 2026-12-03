"""In-memory executive PDF, no uploaded raw data, no external resources."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from src.product import valid_snapshot, comparison


def safe(value):
    # Built-in PDF fonts: replace unsupported glyphs explicitly, escape markup.
    return escape(str(value).encode("cp1252",errors="replace").decode("cp1252"))


def render(decision):
    if not valid_snapshot(decision) or decision.get("schema")!="nexora-product-decision-v1":
        raise ValueError("Invalid decision snapshot")
    buf=BytesIO()
    doc=SimpleDocTemplate(buf,pagesize=A4,leftMargin=42,rightMargin=42,topMargin=55,bottomMargin=48,
                          title="NEXORA AI | Executive Decision Brief",author="NEXORA AI")
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SmallBody",fontName="Helvetica",fontSize=9,leading=13,textColor=colors.HexColor("#24354B")))
    styles["Title"].textColor=colors.HexColor("#10304A")
    styles["Heading2"].textColor=colors.HexColor("#087F79")
    story=[]
    def p(value,style="SmallBody"):
        story.append(Paragraph(safe(value),styles[style]))
    p("NEXORA AI","Title")
    p("EXECUTIVE DECISION BRIEF","Heading2")
    p("Research prototype | Illustrative financial exposure, not actual losses or savings.")
    story.append(Spacer(1,10))
    s=decision["scenario"]
    investigation=decision["investigation"]
    p("01  Recorded decision","Heading2")
    p("Decision: "+decision["decision"])
    p("Recorded UTC: "+decision["recorded_at"])
    p("Reviewer: "+decision["reviewer"])
    p("Rationale: "+decision["reason"])
    p("02  Investigation evidence","Heading2")
    p("Case: "+s["case_id"])
    p("RCA hypothesis: "+(", ".join(investigation["ranking"]) or "Abstained"))
    for item in investigation["uncertainty"]:
        p(item)
    for e in investigation["evidence"][:3]:
        p(f"{e['service']} | {e['metric']}: baseline {e['baseline_median']:.2f}, observed {e['incident_median']:.2f}, deviation {e['median_abs_z']:.2f} z.")
    p("03  Scenario assumptions","Heading2")
    p("Mapped service: "+s["service"]+" | Explicitly assumed capability loss; not inferred from utilization.")
    c=s["paths"][0]["config"]
    p(f"Horizon {c['horizon']} min; contribution rate {c['streams'][0]['rate_omr_hour']:.3f} OMR/hour; intervention budget {c['constraints']['budget_omr']:.3f} OMR.")
    for path in s["paths"]:
        fault=next(f for f in path["config"]["faults"] if f["service"]==s["service"])
        p(f"{path['path']}: assumed loss {fault['severity']:.1%}; start minute {fault['start']} (zero loss = no assumed crossing).")
    p("Reviewer rationale: "+s["reason"])
    if s["forecast_context"]:
        ctx=s["forecast_context"]
        p("Forecast signal: "+ctx["warning"]["status"]+"; conditional paths are not probabilities.")
        p(f"Observed series: {ctx['model']['observed_service']} / {ctx['model']['metric']}; cutoff Unix seconds {ctx['model']['as_of']}; threshold {ctx['warning']['threshold']:g}%.")
    p("04  Intervention comparison","Heading2")
    header=["Path","Plan","Total OMR","Avoided OMR","Feasible"]
    rows=[header]+[[row["Path"],row["Plan"],f"{row['Total OMR']:.3f}",f"{row['Avoided OMR']:.3f}",row["Feasible"]] for row in comparison(s).to_dict("records")]
    table=Table([[Paragraph(safe(v),styles["SmallBody"]) for v in row] for row in rows],colWidths=[81,135,85,90,70],repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#DCEAEF")),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F1F5F8")]),
        ("VALIGN",(0,0),(-1,-1),"TOP"),("BOTTOMPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),7)]))
    story.append(table)
    p("05  Limitations and provenance","Heading2")
    p("Human-reviewed historical replay. No live action, causal proof, validated financial forecast or authenticated approval. Model assumptions and complete evidence are in the companion JSON.")
    p("PDF uses Western European font encoding; unsupported characters are replaced. JSON preserves Unicode.")
    p("Decision SHA-256: "+decision["sha256"])
    p("Investigation SHA-256: "+s["investigation_hash"])
    def footer(canvas,document):
        canvas.setStrokeColor(colors.HexColor("#DCEAEF"))
        canvas.line(42,36,A4[0]-42,36)
        canvas.setFont("Helvetica",8)
        canvas.setFillColor(colors.HexColor("#24354B"))
        canvas.drawString(42,24,"NEXORA AI  /  RESEARCH PROTOTYPE")
        canvas.drawRightString(A4[0]-42,24,f"Page {document.page}")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buf.getvalue()
