"""回归验证：桌面端布局不受影响 + 移动端放大字体压力测试（模拟部署环境）。"""
from playwright.sync_api import sync_playwright
import json

URL = "http://localhost:8599"
OUT = "E:/ai-projects/13-enterprise-rag-doc"


def desktop():
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        page = b.new_page(viewport={"width": 1280, "height": 800})
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3500)
        data = page.evaluate("""() => {
          const sb = document.querySelector('[data-testid="stSidebar"]');
          const r = sb.getBoundingClientRect();
          const brand = document.querySelector('.sb-brand-name');
          const name = document.querySelector('.sb-brand-sub');
          const bottom = document.querySelector('[data-testid="stBottom"]');
          const br = bottom ? bottom.getBoundingClientRect() : null;
          return {
            sidebar: {x:Math.round(r.left), w:Math.round(r.width), vis:getComputedStyle(sb).visibility},
            brandNameWhite: brand ? getComputedStyle(brand).whiteSpace : null,
            brandSubWhite: name ? getComputedStyle(name).whiteSpace : null,
            bottom: br ? {x:Math.round(br.left), w:Math.round(br.width)} : null,
          };
        }""")
        page.screenshot(path=f"{OUT}/_verify_desktop_1280.png")
        b.close()
        return data


def mobile_stress(width, height, font_px, tag):
    """注入更大字体模拟部署环境字体变宽，验证侧栏文字仍不溢出容器。"""
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        page = b.new_page(viewport={"width": width, "height": height})
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)
        page.add_style_tag(content=f"""
          [data-testid="stSidebar"] p,
          [data-testid="stSidebar"] span,
          [data-testid="stSidebar"] small,
          [data-testid="stSidebar"] label,
          [data-testid="stSidebar"] button,
          [data-testid="stSidebar"] div {{
            font-size:{font_px}px !important;
            line-height:{font_px + 4}px !important;
          }}
        """)
        t = page.locator(".st-key-nav_toggle_wrap button")
        if t.count():
            t.first.click()
            page.wait_for_timeout(900)
        data = page.evaluate("""() => {
          const sb = document.querySelector('[data-testid="stSidebar"]');
          const sbr = sb.getBoundingClientRect();
          const out = [];
          for (const el of sb.querySelectorAll('*')) {
            const txt = (el.textContent||'').trim();
            if (!txt) continue;
            // 只取直接文本，避免容器误报
            let direct = '';
            for (const n of el.childNodes) if (n.nodeType===3 && n.textContent.trim()) direct += n.textContent.trim();
            if (!direct) continue;
            const r = el.getBoundingClientRect();
            if (r.width === 0) continue;
            const over = Math.round(r.right - sbr.right);
            const own = el.scrollWidth - el.clientWidth;
            if (over > 1 || own > 1) {
              out.push({txt:direct.slice(0,40), over, own, w:Math.round(r.width),
                        cw:el.clientWidth, sw:el.scrollWidth, white:getComputedStyle(el).whiteSpace});
            }
          }
          out.sort((a,b)=>(b.over+b.own)-(a.over+a.own));
          return {sidebarRight:Math.round(sbr.right), textOverflowCount:out.length, top:out.slice(0,10)};
        }""")
        page.screenshot(path=f"{OUT}/_verify_mobile_stress_{tag}.png", full_page=False)
        b.close()
        return data


if __name__ == "__main__":
    print("=== 桌面端 1280x800（应无回归：侧栏 300px、品牌单行省略、输入条让位）===")
    print(json.dumps(desktop(), ensure_ascii=False, indent=1))
    print("\n=== 移动端 320px + 18px 字体压力测试 ===")
    print(json.dumps(mobile_stress(320, 700, 18, "320"), ensure_ascii=False, indent=1))
