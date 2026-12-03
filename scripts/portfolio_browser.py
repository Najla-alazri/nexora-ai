"""Additional real-browser release checks; no network deployment."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from src.product import valid_snapshot
from scripts.product_browser import run

OUT=Path("data/processed/product-browser")


def main():
    run()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
        page.set_default_timeout(30000)
        page.goto("http://127.0.0.1:8501")
        expect(page.get_by_role("heading",name="NEXORA AI | Executive Center")).to_be_visible()
        page.get_by_role("button",name="Load guided demo").click()
        expect(page.get_by_role("textbox",name="Reviewer alias")).to_have_value("Demo reviewer")
        page.get_by_role("button",name="Record review and investigate if confirmed").click()
        expect(page.get_by_role("heading",name="2. Explain evidence")).to_be_visible()
        page.get_by_role("button",name="Compare conditional plans").click()
        expect(page.get_by_role("heading",name="4. Record executive decision")).to_be_visible()
        page.get_by_role("button",name="Record decision and generate PDF").click()
        download=page.get_by_role("button",name="Download decision evidence JSON")
        expect(download).to_be_visible()
        with page.expect_download() as handle:
            download.click()
        handle.value.save_as(OUT/"guided-decision.json")
        d=json.loads((OUT/"guided-decision.json").read_text())
        assert valid_snapshot(d) and d["reviewer"]=="Demo reviewer"
        assert "raw" not in d and d["decision"]=="Defer decision"
        page.screenshot(path=str(OUT/"guided-demo.png"),full_page=True)
        page.get_by_role("link",name="Research Archive").click()
        expect(page.get_by_role("heading",name="NEXORA AI | Research Archive")).to_be_visible()
        assert page.locator('input[type=file]').count()==0
        page.get_by_role("link",name="Executive Center").click()
        expect(page.get_by_role("heading",name="NEXORA AI | Executive Center")).to_be_visible()
        page.goto("http://127.0.0.1:8501/Monitoring")
        expect(page.get_by_role("heading",name="NEXORA AI | Executive Center")).to_be_visible()
        assert page.locator('input[type=file]').count()==0
        browser.close()
    print("PORTFOLIO_BROWSER_PASS: guided journey, verified JSON, archive navigation, hidden legacy route",flush=True)


if __name__=="__main__":
    main()
