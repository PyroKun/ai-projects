from playwright.sync_api import sync_playwright
import json
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    page = b.new_page(viewport={"width": 375, "height": 812})
    page.goto("http://localhost:8598", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(5000)
    data = page.evaluate("""() => {
      const q = s => document.querySelector(s);
      const rect = el => el ? (() => { const r = el.getBoundingClientRect(); return [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)]; })() : null;
      const h1 = q('h1');
      const bc = q('[data-testid="stMainBlockContainer"]') || q('.block-container');
      const main = q('[data-testid="stMain"]');
      const exp = q('[data-testid="stExpandSidebarButton"]');
      return {
        h1: rect(h1),
        h1Text: h1 ? h1.textContent.slice(0,20) : null,
        h1Margin: h1 ? getComputedStyle(h1).marginTop : null,
        blockContainer: rect(bc),
        bcPadding: bc ? getComputedStyle(bc).padding : null,
        bcSelector: bc ? bc.getAttribute('data-testid') + '|' + bc.className.slice(0,40) : null,
        main: rect(main),
        mainPadding: main ? getComputedStyle(main).padding : null,
        expandBtn: rect(exp),
        scrollY: window.scrollY,
      };
    }""")
    print(json.dumps(data, ensure_ascii=False, indent=1))
    b.close()
