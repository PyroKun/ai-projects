"""Dump 侧栏内所有直接文本节点及其几何，按 y 排序，定位重叠/溢出。"""
from playwright.sync_api import sync_playwright

URL = "http://localhost:8599"
OUT = "E:/ai-projects/13-enterprise-rag-doc"


def run(width, height, tag):
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        page = b.new_page(viewport={"width": width, "height": height})
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3500)
        t = page.locator(".st-key-nav_toggle_wrap button")
        if t.count():
            t.first.click()
            page.wait_for_timeout(900)
        rows = page.evaluate("""() => {
          const sb = document.querySelector('[data-testid="stSidebar"]');
          const out = [];
          const walk = sb.querySelectorAll('*');
          for (const el of walk) {
            // 只取直接文本子元素
            let txt = '';
            for (const n of el.childNodes) {
              if (n.nodeType === 3 && n.textContent.trim()) txt += n.textContent.trim();
            }
            if (!txt) continue;
            const r = el.getBoundingClientRect();
            const cs = getComputedStyle(el);
            out.push({
              txt: txt.slice(0, 46),
              tag: el.tagName,
              cls: String(el.className||'').slice(0, 52),
              tid: el.getAttribute('data-testid')||'',
              y: Math.round(r.top), x: Math.round(r.left),
              w: Math.round(r.width), h: Math.round(r.height),
              fs: cs.fontSize, lh: cs.lineHeight, white: cs.whiteSpace,
              ws: el.scrollWidth, cw: el.clientWidth,
            });
          }
          out.sort((a,b) => a.y - b.y);
          return out;
        }""")
        b.close()
        return rows


if __name__ == "__main__":
    import json
    print(json.dumps(run(320, 700, "320"), ensure_ascii=False, indent=1))
