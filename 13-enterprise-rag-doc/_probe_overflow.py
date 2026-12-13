"""诊断移动端侧栏文字溢出：量测所有元素的边界与自身滚动宽度，按溢出量排序。"""
from playwright.sync_api import sync_playwright

URL = "http://localhost:8599"
OUT = "E:/ai-projects/13-enterprise-rag-doc"


def probe(width: int, height: int, tag: str):
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3500)

        toggle = page.locator(".st-key-nav_toggle_wrap button")
        if toggle.count():
            toggle.first.click()
            page.wait_for_timeout(900)

        data = page.evaluate("""() => {
          const sb = document.querySelector('[data-testid="stSidebar"]');
          if (!sb) return {error:'no sidebar'};
          const sbr = sb.getBoundingClientRect();
          const rows = [];
          const all = sb.querySelectorAll('*');
          for (const el of all) {
            const r = el.getBoundingClientRect();
            const cs = getComputedStyle(el);
            const own = el.scrollWidth - el.clientWidth;
            const overRight = Math.round(r.right - sbr.right);
            const overLeft = Math.round(sbr.left - r.left);
            if (own > 1 || overRight > 1 || overLeft > 1) {
              rows.push({
                tag: el.tagName,
                cls: String(el.className||'').slice(0, 80),
                testid: el.getAttribute('data-testid')||'',
                txt: (el.textContent||'').trim().slice(0, 40),
                overRight, overLeft, own,
                cw: el.clientWidth, sw: el.scrollWidth,
                rect: [Math.round(r.left), Math.round(r.right), Math.round(r.width)],
                white: cs.whiteSpace,
                overflow: cs.overflow,
                display: cs.display,
              });
            }
          }
          rows.sort((a,b) => (b.overRight + b.own) - (a.overRight + a.own));
          return {
            sidebar: [Math.round(sbr.left), Math.round(sbr.right), Math.round(sbr.width)],
            innerScrollW: sb.scrollWidth,
            docScrollW: document.documentElement.scrollWidth,
            rows: rows.slice(0, 18),
          };
        }""")

        page.screenshot(path=f"{OUT}/_overflow_{tag}.png")
        browser.close()
        return data


if __name__ == "__main__":
    import json
    for w, h, tag in [(320, 700, "320"), (360, 740, "360"), (375, 812, "375")]:
        print(f"\n===== viewport {w}x{h} =====")
        print(json.dumps(probe(w, h, tag), ensure_ascii=False, indent=1))
