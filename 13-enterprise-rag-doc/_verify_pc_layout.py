"""PC 端侧栏开合的真实浏览器验证（本机 Edge + playwright）。"""
import json
import sys

from playwright.sync_api import sync_playwright

URL = "http://localhost:8599"
SEL_COLLAPSE = ".st-key-pc_nav_collapse button"
SEL_EXPAND = ".st-key-pc_nav_expand button"
ROWS = []


def geo(page, tag):
    d = page.evaluate(
        """() => {
            const q = s => document.querySelector(s);
            const r = el => { if(!el) return null; const b = el.getBoundingClientRect();
                return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), right: Math.round(b.right)}; };
            const sb = q('[data-testid="stSidebar"]');
            const cs = sb ? getComputedStyle(sb) : null;
            return {
                vw: window.innerWidth,
                sidebar: r(sb),
                sidebarVis: cs ? cs.visibility : null,
                container: r(q('[data-testid="stMainBlockContainer"]')),
                bottom: r(q('[data-testid="stBottomBlockContainer"]')),
                toggle: r(q(".st-key-pc_nav_expand button")),
                label: ((q(".st-key-pc_nav_expand button") || q(".st-key-pc_nav_collapse button")) || {}).innerText || '',
            };
        }"""
    )
    ROWS.append((tag, d))
    return d


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    page = b.new_page(viewport={"width": 1080, "height": 600})
    page.goto(URL, wait_until="domcontentloaded")
    page.wait_for_selector('[data-testid="stSidebar"]', timeout=40000)
    page.wait_for_timeout(4000)

    d0 = geo(page, "1 初始（展开）")
    page.screenshot(path="_shot_1_open.png")

    page.click(SEL_COLLAPSE)
    page.wait_for_timeout(1500)
    d1 = geo(page, "2 点收起")
    page.screenshot(path="_shot_2_collapsed.png")

    page.click(SEL_EXPAND)
    page.wait_for_timeout(1500)
    d2 = geo(page, "3 再点展开")
    page.screenshot(path="_shot_3_reopened.png")

    # 1440 宽再看一遍收起态
    page.set_viewport_size({"width": 1440, "height": 800})
    page.wait_for_timeout(1200)
    page.click(SEL_COLLAPSE)
    page.wait_for_timeout(1500)
    d3 = geo(page, "4 1440 收起")
    page.screenshot(path="_shot_4_1440_collapsed.png")

    b.close()

for tag, d in ROWS:
    print(tag, json.dumps(d, ensure_ascii=False))

fails = []


def chk(cond, msg):
    if not cond:
        fails.append(msg)


chk(d0["sidebar"] and d0["sidebar"]["w"] >= 250, f"初始侧栏宽度异常 {d0['sidebar']}")
chk(d0["container"] and d0["container"]["x"] > d0["sidebar"]["right"] - 5, "初始内容区被侧栏压住")
chk(d1["sidebar"] and d1["sidebar"]["w"] <= 2, f"收起后侧栏仍占位 {d1['sidebar']['w']}px")
chk(d1["sidebarVis"] == "hidden", f"收起后侧栏仍可见 {d1['sidebarVis']}")
if d0["container"] and d1["container"]:
    chk(d1["container"]["x"] < d0["container"]["x"], "收起后内容区没有左移")
    left = d1["container"]["x"]
    right = d1["vw"] - d1["container"]["right"]
    chk(abs(left - right) <= 6, f"收起后内容区没居中（左 {left} / 右 {right}），仍残留空白")
if d1["bottom"] and d1["container"]:
    chk(abs((d1["bottom"]["x"] + d1["bottom"]["w"] / 2) - (d1["container"]["x"] + d1["container"]["w"] / 2)) <= 12,
        "收起后输入框与内容区不对齐")
chk(d1["toggle"] is not None, "收起后没有展开入口")
chk(d2["sidebar"] and d2["sidebar"]["w"] >= 250, "再次展开失败")
chk(d2["container"] and abs(d2["container"]["x"] - d0["container"]["x"]) <= 6, "展开后位置与初始态不一致")
chk(d3["sidebar"] and d3["sidebar"]["w"] <= 2, "1440 宽收起失败")
if d3["container"]:
    lft = d3["container"]["x"]
    rgt = d3["vw"] - d3["container"]["right"]
    chk(abs(lft - rgt) <= 6, f"1440 收起后不居中（左 {lft} / 右 {rgt}）")

print("\n结果：", "全绿" if not fails else "问题 -> " + "；".join(fails))
sys.exit(1 if fails else 0)
