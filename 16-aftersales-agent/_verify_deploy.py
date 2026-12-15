from playwright.sync_api import sync_playwright
import json

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 820})
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto("http://localhost:8598", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(5000)
    info = pg.evaluate("""() => ({
      hasTraceback: document.body.innerText.includes('Traceback'),
      hasError: document.body.innerText.includes('DatabaseError'),
      sidebarText: (document.querySelector('[data-testid="stSidebar"]')||{innerText:''}).innerText.slice(0,260),
      dfRows: document.querySelectorAll('[data-testid="stDataFrame"]').length,
    })""")
    print(json.dumps(info, ensure_ascii=False, indent=1))
    print("console errors:", errs[:5])
    pg.screenshot(path="E:/ai-projects/16-aftersales-agent/_deploy_fixed.png")
    b.close()
