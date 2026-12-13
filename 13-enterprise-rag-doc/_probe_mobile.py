"""移动端关闭态几何探针：量侧栏宽度/可见性/内容是否溢出，并截图。"""
import json
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8599"

JS = """() => {
  const sb = document.querySelector('[data-testid="stSidebar"]');
  if (!sb) return {err: 'no sidebar'};
  const cs = getComputedStyle(sb);
  const r = sb.getBoundingClientRect();
  const c = document.querySelector('[data-testid="stSidebarContent"]');
  const cr = c ? c.getBoundingClientRect() : null;
  return {
    vw: window.innerWidth,
    aria: sb.getAttribute('aria-expanded'),
    x: Math.round(r.x), w: Math.round(r.width), h: Math.round(r.height),
    vis: cs.visibility, disp: cs.display, transform: cs.transform,
    overflow: cs.overflow, minW: cs.minWidth, maxW: cs.maxWidth,
    contentW: cr ? Math.round(cr.width) : null,
    contentX: cr ? Math.round(cr.x) : null,
    toggle: !!document.querySelector('.st-key-nav_toggle_wrap button'),
  };
}"""

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(
        viewport={"width": 390, "height": 780},
        is_mobile=True,
        has_touch=True,
        user_agent=(
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        ),
    )
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_selector('[data-testid="stSidebar"]', timeout=40000)
    pg.wait_for_timeout(4500)
    print("关闭态:", json.dumps(pg.evaluate(JS), ensure_ascii=False))
    pg.screenshot(path="_shot_mobile_closed.png")

    if pg.locator(".st-key-nav_toggle_wrap button").count():
        pg.click(".st-key-nav_toggle_wrap button")
        pg.wait_for_timeout(1500)
        print("打开态:", json.dumps(pg.evaluate(JS), ensure_ascii=False))
        pg.screenshot(path="_shot_mobile_open.png")
    b.close()
