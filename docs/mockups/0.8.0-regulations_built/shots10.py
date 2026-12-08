"""Built screens for 0.8.0 (regulations chooser, edition chip, Change regulations, About with both editions).

    python shots10.py BASE_URL SAMPLE.pdf     e.g. http://127.0.0.1:8080/apps/etd-compliance samples/unza-9016.pdf
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base, sample = sys.argv[1].rstrip("/"), sys.argv[2]
out = Path(__file__).parent
name = lambda n, what: str(out / f"etdcheck-0.8.0-regulations_built-{n}-{what}.png")  # noqa: E731
errors = []

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1366, "height": 900})
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(base + "/")
    pg.set_input_files("input[type=file]", sample)
    pg.get_by_text("March 2015", exact=True).click()
    pg.select_option("select", "masters_monograph")
    pg.screenshot(path=name(1, "upload_2015"), full_page=True)
    pg.get_by_role("button", name="Check").click()
    pg.wait_for_url("**/job/**")
    pg.get_by_text("Change regulations").wait_for(timeout=180000)
    pg.wait_for_timeout(800)
    pg.screenshot(path=name(2, "summary_2015"), full_page=False)
    first = pg.url
    pg.get_by_text("Change regulations").click()
    pg.wait_for_url(lambda u: u != first, timeout=30000)
    pg.get_by_text("February 2024 regulations").wait_for(timeout=180000)
    pg.wait_for_timeout(800)
    pg.screenshot(path=name(3, "summary_2024_after_change"), full_page=False)
    pg.goto(base + "/about/")
    pg.screenshot(path=name(4, "about"), full_page=True)
    ph = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    ph.goto(base + "/")
    ph.get_by_text("March 2015", exact=True).click()
    ph.screenshot(path=name(5, "upload_phone"), full_page=True)
    b.close()
print("console errors:", errors)
