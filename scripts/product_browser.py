"""Real Chromium smoke test and PDF download; synthetic fixture only."""
from pathlib import Path
from time import perf_counter
from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader
import json

OUT=Path("data/processed/product-browser")
OUT.mkdir(parents=True,exist_ok=True)


def run():
    metrics={}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
        page.set_default_timeout(30000)
        start=perf_counter()
        page.goto("http://127.0.0.1:8501")
        expect(page.get_by_role("heading",name="NEXORA AI | Executive Center")).to_be_visible()
        expect(page.get_by_role("button",name="Record review and investigate if confirmed")).to_be_visible()
        metrics["initial_ready_seconds"]=perf_counter()-start
        assert page.locator('input[type=file]').count()==0
        assert page.get_by_text("Local telemetry CSV",exact=True).count()==0
        page.screenshot(path=str(OUT/"executive-start.png"),full_page=True)
        page.get_by_role("textbox",name="Reviewer alias").fill("browser reviewer")
        page.get_by_role("textbox",name="Review rationale").fill("Synthetic incident observed")
        start=perf_counter()
        page.get_by_role("button",name="Record review and investigate if confirmed").click()
        expect(page.get_by_role("heading",name="2. Explain evidence")).to_be_visible()
        metrics["review_seconds"]=perf_counter()-start
        page.get_by_role("textbox",name="Assumption and service mapping rationale").fill("Illustrative mapping")
        start=perf_counter()
        page.get_by_role("button",name="Compare conditional plans").click()
        expect(page.get_by_role("heading",name="4. Record executive decision")).to_be_visible()
        metrics["simulation_seconds"]=perf_counter()-start
        page.get_by_role("textbox",name="Decision rationale").fill("Defer pending independent evidence")
        start=perf_counter()
        page.get_by_role("button",name="Record decision and generate PDF").click()
        download=page.get_by_role("button",name="Download executive PDF")
        expect(download).to_be_visible()
        metrics["decision_pdf_seconds"]=perf_counter()-start
        download.focus()
        assert page.evaluate("document.activeElement.innerText").strip()=="Download executive PDF"
        with page.expect_download() as handle:
            page.keyboard.press("Enter")
        handle.value.save_as(OUT/"executive-brief.pdf")
        text=" ".join(p.extract_text() for p in PdfReader(OUT/"executive-brief.pdf").pages)
        assert "Defer decision" in text and "Research prototype" in text
        page.screenshot(path=str(OUT/"executive-complete.png"),full_page=True)
        other=browser.new_page()
        other.goto("http://127.0.0.1:8501")
        expect(other.get_by_role("heading",name="NEXORA AI | Executive Center")).to_be_visible()
        expect(other.get_by_role("button",name="Record review and investigate if confirmed")).to_be_visible()
        assert other.get_by_role("button",name="Download executive PDF").count()==0
        assert other.get_by_role("textbox",name="Reviewer alias").input_value()==""
        page.get_by_role("button",name="Clear executive session").click()
        expect(page.get_by_role("button",name="Download executive PDF")).to_have_count(0)
        expect(page.get_by_role("textbox",name="Reviewer alias")).to_have_value("")
        expect(page.get_by_role("textbox",name="Review rationale")).to_have_value("")
        page.screenshot(path=str(OUT/"executive-cleared.png"),full_page=True)
        other.set_viewport_size({"width":390,"height":844})
        expect(other.get_by_role("heading",name="NEXORA AI | Executive Center")).to_be_visible()
        other.screenshot(path=str(OUT/"executive-mobile.png"),full_page=True)
        browser.close()
    (OUT/"metrics.json").write_text(json.dumps(metrics,indent=2))
    print("PRODUCT_BROWSER_METRICS",json.dumps(metrics),flush=True)
    print("PRODUCT_BROWSER_PASS: real Chromium journey, keyboard PDF download, session isolation, clearing",flush=True)


if __name__=="__main__":
    run()
