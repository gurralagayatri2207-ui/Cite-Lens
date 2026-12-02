"""Browser smoke test (Python Playwright). Needs API on :8000 (demo users on) and UI on :5173.
   uv run python e2e/smoke.py <path-to-pdf> [screenshots-dir]
This is a smoke test of the main journey, not a full E2E suite."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

pdf = sys.argv[1]
out = Path(sys.argv[2] if len(sys.argv) > 2 else "e2e/screens")
out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 1280, "height": 800})
    page.goto("http://localhost:5173")
    page.get_by_label("Email").fill("analyst@atlasrag.local")
    page.get_by_label("Password").fill("atlasrag-demo-1")
    page.get_by_role("button", name="Sign in").click()
    page.get_by_role("link", name="Collections").click()
    page.get_by_label("Name").fill("E2E Filings")
    page.get_by_role("button", name="Create collection").click()
    page.get_by_text("E2E Filings").wait_for()
    page.screenshot(path=str(out / "1-collections.png"))
    page.get_by_role("link", name="Document Library").click()
    page.get_by_label("Collection filter").select_option(label="E2E Filings")
    page.set_input_files("input[type=file]", pdf)
    page.get_by_text("INDEXED").wait_for(timeout=120000)
    page.screenshot(path=str(out / "2-documents.png"))
    page.get_by_role("link", name="AI Chat").click()
    page.get_by_label("Question").fill("What was capital spending in 2018?")
    page.get_by_role("button", name="Send").click()
    page.get_by_label("Citations").wait_for(timeout=60000)
    page.screenshot(path=str(out / "3-chat.png"))
    assert "page" in page.get_by_label("Citations").inner_text()
    page.get_by_role("link", name="Evaluation").click()
    page.screenshot(path=str(out / "4-evaluation.png"))
    b.close()
print("E2E smoke OK")
