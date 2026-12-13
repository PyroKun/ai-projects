"""截图验证售后 Agent 新样式（桌面 + 侧栏特写）。"""
from playwright.sync_api import sync_playwright

URL = "http://localhost:8598"
OUT = "E:/ai-projects/16-aftersales-agent"

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    page = b.new_page(viewport={"width": 1280, "height": 820})
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(5000)

    # 关掉可能挡住视线的 Streamlit 提示
    page.screenshot(path=f"{OUT}/_style_desktop_1280.png")

    sb = page.locator('[data-testid="stSidebar"]')
    if sb.count():
        sb.screenshot(path=f"{OUT}/_style_sidebar.png")

    # 量测关键元素是否已是亮色
    data = page.evaluate("""() => {
      const pick = sel => {
        const el = document.querySelector(sel);
        if (!el) return null;
        const cs = getComputedStyle(el);
        return {bg: cs.backgroundColor, color: cs.color, border: cs.borderColor};
      };
      return {
        app: pick('.stApp'),
        sidebar: pick('[data-testid="stSidebar"]'),
        chatInput: pick('[data-testid="stChatInput"]'),
        dataframe: pick('[data-testid="stDataFrame"]'),
        expanderSummary: pick('[data-testid="stExpander"] summary'),
        firstQuickBtn: pick('[data-testid="stColumn"] .stButton > button'),
        bodyBg: getComputedStyle(document.body).backgroundColor,
      };
    }""")
    print(data)
    b.close()
