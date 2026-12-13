"""定位 Streamlit 1.64 的侧栏收起控件。"""
from playwright.sync_api import sync_playwright
import json

URL = "http://localhost:8598"

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    page = b.new_page(viewport={"width": 1280, "height": 820})
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(4500)

    # hover 侧栏，让收起按钮现身
    page.hover('[data-testid="stSidebar"]')
    page.wait_for_timeout(600)

    data = page.evaluate("""() => {
      const out = [];
      for (const el of document.querySelectorAll('[data-testid*="Sidebar"], [data-testid*="sidebar"]')) {
        const r = el.getBoundingClientRect();
        const cs = getComputedStyle(el);
        out.push({
          tag: el.tagName,
          testid: el.getAttribute('data-testid'),
          cls: String(el.className||'').slice(0,50),
          display: cs.display, vis: cs.visibility, op: cs.opacity,
          rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
        });
      }
      // 所有 button
      const btns = [];
      for (const el of document.querySelectorAll('button')) {
        const r = el.getBoundingClientRect();
        if (r.width < 4) continue;
        btns.push({
          testid: el.getAttribute('data-testid')||'',
          aria: el.getAttribute('aria-label')||'',
          title: el.getAttribute('title')||'',
          kind: el.getAttribute('kind')||'',
          rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
        });
      }
      return {sideEls: out, buttons: btns.slice(0, 20)};
    }""")
    print(json.dumps(data, ensure_ascii=False, indent=1))
    b.close()
