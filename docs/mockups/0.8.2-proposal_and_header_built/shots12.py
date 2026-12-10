"""Built screens for 0.8.2 (research proposals FR-52, phone header NFR-18, page names without "p. p.").

    python shots12.py BASE_URL PROPOSAL.pdf THESIS.pdf
    e.g. https://datalab.unza.zm/apps/etd-compliance synthetic_proposal.pdf samples/unza-9382.pdf
The proposal is the synthetic one from tests/test_proposal.py (test_compliant_proposal); sends no messages.
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base, proposal, thesis = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3]
out = Path(__file__).parent
name = lambda n, what: str(out / f"etdcheck-0.8.2-proposal_and_header_built-{n}-{what}.png")  # noqa: E731
errors = []

with sync_playwright() as p:
    b = p.chromium.launch()
    ph = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    ph.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    ph.goto(base + "/")
    ph.screenshot(path=name(1, "header_phone"))
    pg = b.new_page(viewport={"width": 1366, "height": 900})
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(base + "/")
    pg.get_by_text("Research proposal", exact=True).click()
    pg.set_input_files("input[type=file]", proposal)
    pg.select_option("select", "taught_masters")
    pg.get_by_text("Which regulations?").scroll_into_view_if_needed()
    pg.screenshot(path=name(2, "upload_research_proposal"))
    pg.get_by_role("button", name="Check").click()
    pg.wait_for_url("**/job/**")
    pg.get_by_text("Research proposal format").first.wait_for(timeout=180000)
    pg.wait_for_timeout(800)
    pg.screenshot(path=name(3, "proposal_summary"), full_page=True)
    pg.goto(base + "/")
    pg.set_input_files("input[type=file]", thesis)
    pg.select_option("select", "taught_masters")
    pg.get_by_role("button", name="Check").click()
    pg.wait_for_url("**/job/**")
    row = pg.get_by_text("PAG-01").first
    row.wait_for(timeout=240000)
    row.scroll_into_view_if_needed()
    row.click()
    pg.wait_for_timeout(800)
    pg.screenshot(path=name(4, "unnumbered_page_names"))
    b.close()
print("console errors:", errors)
