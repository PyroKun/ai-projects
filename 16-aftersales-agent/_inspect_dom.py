"""检查侧栏宽度控制方式、表格 DOM、发送按钮状态。"""
from playwright.sync_api import sync_playwright
import json

URL = "http://localhost:8598"

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    page = b.new_page(viewport={"width": 1280, "height": 820})
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(4500)
    data = page.evaluate("""() => {
      const sb = document.querySelector('[data-testid="stSidebar"]');
      const sbCS = getComputedStyle(sb);
      const rootCS = getComputedStyle(document.documentElement);
      // 找侧栏内层
      const inner = sb.firstElementChild;
      // 表格
      const df = document.querySelector('[data-testid="stDataFrame"]');
      const dfCS = df ? getComputedStyle(df) : null;
      // 发送按钮
      const send = document.querySelector('[data-testid="stChatInputSubmitButton"]');
      const sendCS = send ? getComputedStyle(send) : null;
      // 顶部工具栏（Deploy）
      const header = document.querySelector('header[data-testid="stHeader"]');
      const headerCS = header ? getComputedStyle(header) : null;
      return {
        sidebar: {
          width: sbCS.width, minWidth: sbCS.minWidth, maxWidth: sbCS.maxWidth,
          inlineStyle: sb.getAttribute('style') || '',
          ariaExpanded: sb.getAttribute('aria-expanded'),
          classList: sb.className,
        },
        sidebarVar: rootCS.getPropertyValue('--sidebar-width'),
        inner: inner ? {w: getComputedStyle(inner).width, padding: getComputedStyle(inner).padding} : null,
        dataframe: df ? {w: dfCS.width, overflow: dfCS.overflow, h: dfCS.height} : null,
        sendBtn: send ? {
          bg: sendCS.backgroundColor, disabled: send.disabled,
          w: sendCS.width, h: sendCS.height,
        } : null,
        header: header ? {h: headerCS.height, bg: headerCS.backgroundColor, display: headerCS.display} : null,
        headerHTML: header ? header.outerHTML.slice(0, 600) : '',
      };
    }""")
    print(json.dumps(data, ensure_ascii=False, indent=1))
    b.close()
