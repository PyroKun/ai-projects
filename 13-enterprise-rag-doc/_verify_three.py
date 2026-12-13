"""三问题回归：PC 侧栏可见性 / 移动抽屉宽度 / 参考问题连点。"""
import json
import sys

from playwright.sync_api import sync_playwright

URL = "http://localhost:8599"
FAILS = []


def box(page, sel):
    return page.evaluate(
        """(s) => { const el = document.querySelector(s); if(!el) return null;
            const b = el.getBoundingClientRect(); const cs = getComputedStyle(el);
            return {x:Math.round(b.x), y:Math.round(b.y), w:Math.round(b.width), h:Math.round(b.height),
                    vis:cs.visibility, disp:cs.display, ov:cs.overflow}; }""",
        sel,
    )


def chk(cond, msg):
    print(("[PASS] " if cond else "[FAIL] ") + msg)
    if not cond:
        FAILS.append(msg)


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)

    # ---------- A. PC 展开 / 收起 / 刷新 ----------
    pc = b.new_page(viewport={"width": 1200, "height": 800})
    pc.goto(URL, wait_until="domcontentloaded")
    pc.wait_for_timeout(4500)
    d = box(pc, '[data-testid="stSidebar"]')
    print("A 初始:", json.dumps(d, ensure_ascii=False))
    chk(d and d["w"] >= 250 and d["vis"] == "visible", "PC 初始侧栏可见且宽 >=250")
    chk(box(pc, ".st-key-pc_nav_collapse button") is not None, "PC 有收起入口")

    pc.click(".st-key-pc_nav_collapse button")
    pc.wait_for_timeout(1300)
    d2 = box(pc, '[data-testid="stSidebar"]')
    chk(d2 and d2["w"] <= 2, f"PC 收起后宽度归零（实测 {d2 and d2['w']}）")
    chk(box(pc, ".st-key-pc_nav_expand button") is not None, "PC 收起后有展开入口")
    pc.screenshot(path="_fix_A1_collapsed.png")

    # 刷新：session 重置回展开态，且侧栏必须真的可见（不被 aria 状态坑掉）
    pc.reload(wait_until="domcontentloaded")
    pc.wait_for_timeout(4500)
    d3 = box(pc, '[data-testid="stSidebar"]')
    print("A3 刷新后:", json.dumps(d3, ensure_ascii=False))
    chk(d3 and d3["w"] >= 250 and d3["vis"] == "visible", "刷新后侧栏仍可见（不再凭空消失）")
    chk(box(pc, ".st-key-pc_nav_collapse button") is not None, "刷新后收起入口仍在")
    pc.screenshot(path="_fix_A2_after_reload.png")

    # ---------- B. 移动端抽屉 ----------
    m = b.new_page(viewport={"width": 375, "height": 812}, device_scale_factor=2)
    m.goto(URL, wait_until="domcontentloaded")
    m.wait_for_timeout(4500)
    m.click(".st-key-nav_toggle_wrap button")
    m.wait_for_timeout(1600)
    dm = box(m, '[data-testid="stSidebar"]')
    print("B 抽屉:", json.dumps(dm, ensure_ascii=False))
    chk(dm and dm["w"] >= 280, f"移动端抽屉宽度正常（实测 {dm and dm['w']}，期望 >=280）")
    chk(dm and dm["x"] >= -2, "抽屉从左侧展开到位")
    over = m.evaluate(
        """() => { const sb=document.querySelector('[data-testid="stSidebar"]');
            const sbw=sb.getBoundingClientRect().width;
            const wide=[...sb.querySelectorAll('div,span,p,button')]
              .filter(e=>e.getBoundingClientRect().width>sbw+2)
              .slice(0,4).map(e=>e.tagName+'.'+(e.className||'').toString().slice(0,24));
            return {sbw:Math.round(sbw), wider:wide}; }"""
    )
    print("B2 溢出:", json.dumps(over, ensure_ascii=False))
    chk(not over["wider"], "侧栏内无元素横向溢出（不再竖排挤压）")
    m.screenshot(path="_fix_B_mobile_drawer.png")

    # ---------- C. 参考问题连点 ----------
    c = b.new_page(viewport={"width": 1200, "height": 800})
    c.goto(URL, wait_until="domcontentloaded")
    c.wait_for_timeout(4500)
    sel = '[data-testid="stMainBlockContainer"] [data-testid="stColumn"] .stButton > button'
    n = c.locator(sel).count()
    chk(n == 3, f"首屏 3 张参考问题卡（实测 {n}）")
    c.locator(sel).nth(0).click()
    c.wait_for_timeout(400)
    # 立刻再点一次（模拟连点/卡住场景）——卡片若已消失，改点输入框重发
    still = c.locator(sel).count()
    print("C2 第一次点击后卡片数:", still)
    if still:
        try:
            c.locator(sel).nth(0).click(timeout=3000)
        except Exception as e:
            print("C3 二次点击异常:", type(e).__name__)
    c.wait_for_timeout(9000)
    body = c.evaluate("""() => (document.querySelector('[data-testid="stMain"]')||{}).innerText || ''""")
    stuck = "正在生成回答" in body or "正在检索" in body
    unanswered = c.evaluate("""() => {
        const pills=[...document.querySelectorAll('button')].map(b=>b.innerText||'');
        return pills.includes('重新回答');
    }""")
    print("C4 仍显示进行中:", stuck, "| 出现重新回答:", unanswered)
    chk(not stuck or unanswered, "连点后不残留「正在生成回答」死状态（要么答完，要么给重试入口）")
    if unanswered:
        c.get_by_text("重新回答", exact=True).click()
        c.wait_for_timeout(9000)
        body2 = c.evaluate("""() => (document.querySelector('[data-testid="stMain"]')||{}).innerText || ''""")
        chk("重新回答" not in body2, "点「重新回答」后进入正常回答流程")
        c.screenshot(path="_fix_C_retry.png")
    else:
        c.screenshot(path="_fix_C_answered.png")

    b.close()

print("\n结果：", "全绿" if not FAILS else "问题 -> " + "；".join(FAILS))
sys.exit(1 if FAILS else 0)
