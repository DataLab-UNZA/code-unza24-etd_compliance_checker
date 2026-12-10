"""Built screens for 0.8.3 (proposal wording on the upload page, FR-55) and a live proposal check (FR-56).

    python shots13.py BASE_URL PROPOSAL.pdf
    e.g. https://datalab.unza.zm/apps/etd-compliance synthetic_proposal.pdf
The proposal is the synthetic one from tests/test_proposal.py (test_compliant_proposal); sends no messages.
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base, proposal = sys.argv[1].rstrip("/"), sys.argv[2]
out = Path(__file__).parent
name = lambda n, what: str(out / f"etdcheck-0.8.3-proposal_upload_built-{n}-{what}.png")  # noqa: E731
errors = []

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1366, "height": 900})
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(base + "/")
    pg.get_by_text("Research proposal", exact=True).click()
    assert pg.get_by_role("heading", name="Check your research proposal").is_visible()
    pg.screenshot(path=name(1, "upload_research_proposal"), full_page=True)
    pg.get_by_text("February 2024 (current)").click()
    assert pg.get_by_role("heading", name="Check your thesis or dissertation").is_visible()
    pg.screenshot(path=name(2, "upload_thesis_unchanged"), full_page=True)
    ph = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    ph.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    ph.goto(base + "/")
    ph.get_by_text("Research proposal", exact=True).click()
    ph.screenshot(path=name(3, "upload_research_proposal_phone"), full_page=True)
    pg.get_by_text("Research proposal", exact=True).click()
    pg.set_input_files("input[type=file]", proposal)
    pg.select_option("select", "taught_masters")
    pg.get_by_role("button", name="Check").click()
    pg.wait_for_url("**/job/**")
    pg.get_by_text("Research proposal format").first.wait_for(timeout=180000)
    pg.wait_for_timeout(800)
    pg.screenshot(path=name(4, "proposal_summary"), full_page=True)
    b.close()
print("console errors:", errors)
