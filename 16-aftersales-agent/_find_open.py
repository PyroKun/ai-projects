from playwright.sync_api import sync_playwright
import json
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    page = b.new_page(viewport={"width": 375, "height": 812})
    page.goto("http://localhost:8598", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(5000)
    data = page.evaluate("""() => {
      const out = [];
      for (const el of document.querySelectorAll('button, [role="button"]')) {
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.width > 200) continue;
        out.push({testid: el.getAttribute('data-testid')||'', aria: el.getAttribute('aria-label')||'',
                  kind: el.getAttribute('kind')||'', rect:[Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)],
                  vis: getComputedStyle(el).visibility});
      }
      const cc = document.querySelector('[data-testid="stSidebarCollapsedControl"]');
      return {buttons: out, collapsedControl: cc ? {display:getComputedStyle(cc).display, rect:[Math.round(cc.getBoundingClientRect().left),Math.round(cc.getBoundingClientRect().top),Math.round(cc.getBoundingClientRect().width)]} : null};
    }""")
    print(json.dumps(data, ensure_ascii=False, indent=1))
    b.close()
