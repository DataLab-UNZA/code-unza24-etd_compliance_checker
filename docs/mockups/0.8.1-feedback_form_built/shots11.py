"""Built screens for 0.8.1 ("Report a wrong result", FR-51).

    python shots11.py BASE_URL SAMPLE.pdf     e.g. https://datalab.unza.zm/apps/etd-compliance samples/unza-9016.pdf

Sends one real test message through the form (it arrives at both addresses).
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base, sample = sys.argv[1].rstrip("/"), sys.argv[2]
out = Path(__file__).parent
name = lambda n, what: str(out / f"etdcheck-0.8.1-feedback_form_built-{n}-{what}.png")  # noqa: E731
errors = []

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1366, "height": 900})
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(base + "/")
    pg.set_input_files("input[type=file]", sample)
    pg.select_option("select", "phd")
    pg.get_by_role("button", name="Check").click()
    pg.wait_for_url("**/job/**")
    tell = pg.get_by_text("Is this wrong? Tell us").first
    tell.wait_for(timeout=180000)
    tell.scroll_into_view_if_needed()
    pg.wait_for_timeout(600)
    pg.screenshot(path=name(1, "summary_tell_us"))
    tell.click()
    dlg = pg.get_by_test_id("feedback-dialog")
    dlg.get_by_role("textbox").first.fill("Session 11 smoke test of the Report a wrong result form. Please ignore.")
    pg.screenshot(path=name(2, "form_from_finding"))
    dlg.get_by_role("button", name="Send").click()
    dlg.get_by_text("Thank you").wait_for(timeout=30000)
    pg.screenshot(path=name(3, "sent"))
    dlg.get_by_role("button", name="Close").first.click()
    pg.get_by_text("Document view").click()
    pg.locator("[data-issue]").first.click()
    pg.wait_for_timeout(800)
    pg.screenshot(path=name(4, "document_view_tell_us"))
    pg.get_by_role("button", name="Report a problem", exact=True).click()
    pg.wait_for_timeout(300)
    pg.screenshot(path=name(5, "header_report_a_problem"))
    pg.keyboard.press("Escape")
    pg.goto(base + "/about/")
    pg.get_by_text("Source code").scroll_into_view_if_needed()
    pg.screenshot(path=name(6, "about_source_code"))
    ph = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    ph.goto(pg.url.replace("/about/", "/"))
    ph.get_by_role("button", name="Report a problem", exact=True).click()
    ph.wait_for_timeout(300)
    ph.screenshot(path=name(7, "form_phone"))
    b.close()
print("console errors:", errors)
