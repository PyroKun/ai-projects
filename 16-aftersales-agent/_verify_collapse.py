"""验证侧栏收起：::aria-expanded 限定加宽后，收起仍能归零且主区伸展。"""
from playwright.sync_api import sync_playwright
import json

URL = "http://localhost:8598"
OUT = "E:/ai-projects/16-aftersales-agent"

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    page = b.new_page(viewport={"width": 1280, "height": 820})
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(4500)

    before = page.evaluate("""() => {
      const sb = document.querySelector('[data-testid="stSidebar"]');
      const main = document.querySelector('[data-testid="stMainBlockContainer"]');
      return {
        sbW: sb ? Math.round(sb.getBoundingClientRect().width) : null,
        aria: sb ? sb.getAttribute('aria-expanded') : null,
        mainL: main ? Math.round(main.getBoundingClientRect().left) : null,
        mainW: main ? Math.round(main.getBoundingClientRect().width) : null,
      };
    }""")
    print("before:", json.dumps(before, ensure_ascii=False))

    # 找收起按钮并点击（1.64 是 stSidebarCollapseButton 内的 headerNoPadding 按钮）
    clicked = None
    page.hover('[data-testid="stSidebar"]')
    page.wait_for_timeout(500)
    btn = page.locator('[data-testid="stSidebarCollapseButton"] button')
    if btn.count():
        btn.first.click(force=True)
        clicked = "stSidebarCollapseButton"
    page.wait_for_timeout(1600)

    after = page.evaluate("""() => {
      const sb = document.querySelector('[data-testid="stSidebar"]');
      const main = document.querySelector('[data-testid="stMainBlockContainer"]');
      return {
        sbW: sb ? Math.round(sb.getBoundingClientRect().width) : null,
        aria: sb ? sb.getAttribute('aria-expanded') : null,
        sbStyle: sb ? (sb.getAttribute('style')||'').slice(0,120) : null,
        mainL: main ? Math.round(main.getBoundingClientRect().left) : null,
        mainW: main ? Math.round(main.getBoundingClientRect().width) : null,
      };
    }""")
    print("after (clicked=%s):" % clicked, json.dumps(after, ensure_ascii=False))
    page.screenshot(path=f"{OUT}/_style_collapsed.png")
    b.close()
