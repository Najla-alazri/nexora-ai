"""Real Chromium beginner journey, no external deployment."""
from pathlib import Path
import json

from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader
from src.product import valid_snapshot

OUT=Path("data/processed/guide-browser")
OUT.mkdir(parents=True,exist_ok=True)


def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
        page.set_default_timeout(30000)
        page.goto("http://127.0.0.1:8501")
        expect(page.get_by_role("heading",name="1. What is happening?")).to_be_visible()
        assert page.locator('input[type=file]').count()==0
        page.screenshot(path=str(OUT/"01-observe.png"),full_page=True)
        page.get_by_role("button",name="Investigate this example").click()
        expect(page.get_by_role("heading",name="Leading hypothesis: Database")).to_be_visible()
        page.screenshot(path=str(OUT/"02-evidence.png"),full_page=True)
        page.get_by_role("button",name="Continue to compare solutions").click()
        page.get_by_role("button",name="Compare solutions",exact=True).click()
        expect(page.get_by_role("heading",name="Your comparison")).to_be_visible()
        page.screenshot(path=str(OUT/"03-comparison.png"),full_page=True)
        page.get_by_role("button",name="Continue to decision").click()
        page.get_by_role("button",name="Record decision and create report").click()
        pdf=page.get_by_role("button",name="Download decision report (PDF)")
        expect(pdf).to_be_visible()
        with page.expect_download() as handle:
            pdf.click()
        handle.value.save_as(OUT/"decision.pdf")
        assert "Defer decision" in " ".join(p.extract_text() for p in PdfReader(OUT/"decision.pdf").pages)
        with page.expect_download() as handle:
            page.get_by_role("button",name="Download supporting evidence (JSON)").click()
        handle.value.save_as(OUT/"decision.json")
        assert valid_snapshot(json.loads((OUT/"decision.json").read_text()))
        page.screenshot(path=str(OUT/"04-decision.png"),full_page=True)
        page.get_by_role("button",name="Start over").click()
        expect(page.get_by_role("heading",name="1. What is happening?")).to_be_visible()
        expect(page.get_by_role("button",name="Download decision report (PDF)")).to_have_count(0)
        expect(page.get_by_role("button",name="Investigate this example")).to_be_enabled()
        page.get_by_role("link",name="Research Archive").click()
        expect(page.get_by_role("heading",name="NEXORA AI | Research Archive")).to_be_visible()
        other=browser.new_page(viewport={"width":390,"height":844})
        other.goto("http://127.0.0.1:8501")
        expect(other.get_by_role("heading",name="1. What is happening?")).to_be_visible()
        other.screenshot(path=str(OUT/"mobile.png"),full_page=True)
        browser.close()
    print("GUIDE_BROWSER_PASS: four steps, PDF/JSON, reset, research archive, mobile",flush=True)


if __name__=="__main__":
    main()
