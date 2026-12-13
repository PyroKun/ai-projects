"""窄屏验证：默认收起、无横向溢出、卡片竖排。"""
from playwright.sync_api import sync_playwright
import json

URL = "http://localhost:8598"
OUT = "E:/ai-projects/16-aftersales-agent"


def run(width, height, tag):
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        page = b.new_page(viewport={"width": width, "height": height})
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)

        info = page.evaluate("""() => {
          const sb = document.querySelector('[data-testid="stSidebar"]');
          return {
            docScrollW: document.documentElement.scrollWidth,
            vw: window.innerWidth,
            sidebar: sb ? {
              w: Math.round(sb.getBoundingClientRect().width),
              aria: sb.getAttribute('aria-expanded'),
              vis: getComputedStyle(sb).visibility,
            } : null,
            quickCols: Array.from(document.querySelectorAll('[data-testid="stColumn"]'))
              .map(c => Math.round(c.getBoundingClientRect().width)),
            inputBottom: (() => {
              const el = document.querySelector('[data-testid="stChatInput"]');
              if (!el) return null;
              const r = el.getBoundingClientRect();
              return {top: Math.round(r.top), w: Math.round(r.width), vh: window.innerHeight};
            })(),
          };
        }""")
        page.screenshot(path=f"{OUT}/_mobile_{tag}.png")
        b.close()
        return info


if __name__ == "__main__":
    for w, h, tag in [(375, 812, "375"), (768, 1024, "768")]:
        print(f"\n===== {w}x{h} =====")
        print(json.dumps(run(w, h, tag), ensure_ascii=False, indent=1))
