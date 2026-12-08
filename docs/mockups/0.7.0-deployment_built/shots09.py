# Playwright capture of the live deployment (session 09). Args: single job, batch job, batch file, DOCX job.
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

B = "https://datalab.unza.zm/apps/etd-compliance"
J1, J2, F2, J3 = sys.argv[1:5]
out = Path(__file__).parent
name = lambda n, what: str(out / f"etdcheck-0.7.0-deployment_built-{n}-{what}.png")
errs = []
with sync_playwright() as p:
    br = p.chromium.launch()
    pg = br.new_page(viewport={"width": 1440, "height": 900})
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"{B}/"); pg.wait_for_selector("text=Drop PDF or Word files"); pg.screenshot(path=name(1, "upload"))
    pg.click("nav >> text=About"); pg.wait_for_selector("text=About the checker"); pg.wait_for_timeout(500)
    pg.screenshot(path=name(2, "about"), full_page=True)
    pg.goto(f"{B}/job/?id={J1}"); pg.wait_for_selector("text=View in document"); pg.wait_for_timeout(800)
    pg.screenshot(path=name(3, "summary"))
    pg.click("text=View in document"); pg.wait_for_selector("[data-page='0'] img"); pg.wait_for_timeout(1500)
    item = pg.locator("[data-testid=issue-panel] [data-issue]").nth(4)
    item.locator("button").first.click(); pg.wait_for_timeout(1500)
    pg.screenshot(path=name(4, "document_view"))
    href = pg.locator("text=Download annotated PDF").first.get_attribute("href")
    r = pg.request.get(href if href.startswith("http") else "https://datalab.unza.zm" + href)
    print("annotated", r.status, r.headers.get("content-type"), len(r.body()))
    (out.parent.parent.parent / "annotated-live.pdf").write_bytes(r.body())
    pg.goto(f"{B}/job/?id={J2}"); pg.wait_for_selector("text=Marked PDF"); pg.wait_for_timeout(800)
    pg.screenshot(path=name(5, "batch"))
    pg.goto(f"{B}/job/?id={J3}&view=document"); pg.wait_for_selector("[data-page='0'] img"); pg.wait_for_timeout(1500)
    pg.screenshot(path=name(6, "docx_document_view"))
    ph = br.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    ph.on("pageerror", lambda e: errs.append(str(e)))
    ph.goto(f"{B}/about/"); ph.wait_for_selector("text=About the checker"); ph.screenshot(path=name(7, "about_phone"))
    br.close()
print("errors", errs)
