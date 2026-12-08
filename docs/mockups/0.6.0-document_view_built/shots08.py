# Playwright walk-through used to capture these screens (session 08). Args: job/file ids of a local trial.
import sys, json
from playwright.sync_api import sync_playwright
B="http://localhost:8765/apps/etd-compliance"
J1,F1,J2,F2,J3,F3=sys.argv[1:7]
out="/home/claude/shots"
errs=[]
with sync_playwright() as p:
    br=p.chromium.launch()
    pg=br.new_page(viewport={"width":1440,"height":900})
    pg.on("console", lambda m: errs.append(m.text) if m.type=="error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"{B}/job/?id={J1}"); pg.wait_for_selector("text=View in document")
    pg.screenshot(path=f"{out}/01-summary.png")
    pg.click("text=View in document"); pg.wait_for_selector("[data-page='0'] img")
    pg.wait_for_timeout(1500); pg.screenshot(path=f"{out}/02-document.png")
    # click issue in panel -> document scrolls to page
    item=pg.locator("[data-testid=issue-panel] [data-issue]").nth(4); n=item.get_attribute("data-issue")
    item.locator("button").first.click(); pg.wait_for_timeout(1500)
    st=pg.eval_on_selector("[data-testid=pages]","e=>e.scrollTop")
    print("issue",n,"scrollTop",st)
    pg.screenshot(path=f"{out}/03-issue-click.png")
    # click a flag on a page -> panel selects, popover
    pg.locator("[data-testid=pages]").evaluate("e=>e.scrollTo(0,0)"); pg.wait_for_timeout(800)
    flag=pg.locator("[data-page='3'] [data-flag]").first; fn=flag.get_attribute("data-flag")
    flag.click(); pg.wait_for_timeout(800)
    print("flag",fn,"popover",pg.locator("[data-testid=popover]").count(), "selected bg", pg.locator(f"[data-testid=issue-panel] [data-issue='{fn}']").get_attribute("class"))
    pg.screenshot(path=f"{out}/04-flag-click.png")
    # layers: only PRD (margins)
    pg.click("text=Layers"); pg.wait_for_selector("[data-testid=layers]")
    labels=pg.locator("[data-testid=layers] label")
    names=[labels.nth(i).inner_text() for i in range(labels.count())]
    print(names)
    for i in range(2,labels.count()):
        if "Typography" not in names[i] and "layout" not in names[i].lower(): labels.nth(i).locator("input").click()
    pg.screenshot(path=f"{out}/05-layers.png")
    pg.keyboard.press("Escape")
    cnt=pg.locator("[data-testid=issue-panel] [data-issue]").count()
    href=pg.locator("text=Download annotated PDF").get_attribute("href")
    print("visible issues",cnt,"href",href)
    pg.keyboard.press("j"); pg.wait_for_timeout(1200); pg.screenshot(path=f"{out}/06-filtered-j.png")
    # phone
    ph=br.new_page(viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
    ph.on("pageerror", lambda e: errs.append(str(e)))
    ph.goto(f"{B}/job/?id={J1}&view=document"); ph.wait_for_selector("[data-page='0'] img"); ph.wait_for_timeout(1000)
    ph.screenshot(path=f"{out}/07-phone.png")
    ph.click("[data-testid=sheet] > button"); ph.wait_for_timeout(600)
    ph.screenshot(path=f"{out}/08-phone-sheet.png")
    # batch with PDF links, and DOCX document view
    pg.goto(f"{B}/job/?id={J2}"); pg.wait_for_selector("text=Marked PDF"); pg.screenshot(path=f"{out}/09-batch.png")
    pg.goto(f"{B}/job/?id={J2}&file={F2}&view=document"); pg.wait_for_selector("[data-page='0'] img"); pg.wait_for_timeout(1500); pg.screenshot(path=f"{out}/10-phd-document.png")
    pg.goto(f"{B}/job/?id={J3}&view=document"); pg.wait_for_selector("[data-page='0'] img"); pg.wait_for_timeout(1500); pg.screenshot(path=f"{out}/11-docx-document.png")
    # lazy loading: how many images loaded at top
    pg.goto(f"{B}/job/?id={J1}&view=document"); pg.wait_for_selector("[data-page='0'] img"); pg.wait_for_timeout(1000)
    print("imgs loaded at top", pg.locator("[data-page] img").count(), "of", pg.locator("[data-page]").count())
    br.close()
print("errors", errs)
