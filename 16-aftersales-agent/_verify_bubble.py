"""注入模拟消息节点，验证用户/AI 气泡配色与排版。"""
from playwright.sync_api import sync_playwright
import json

URL = "http://localhost:8598"
OUT = "E:/ai-projects/16-aftersales-agent"

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    page = b.new_page(viewport={"width": 1280, "height": 820})
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(4500)

    page.evaluate("""() => {
      const host = document.querySelector('[data-testid="stMainBlockContainer"]');
      const wrap = document.createElement('div');
      wrap.innerHTML = `
        <div data-testid="stChatMessage">
          <div data-testid="stChatMessageAvatarUser">U</div>
          <div data-testid="stChatMessageContent"><p>3号注塑机漏油了，帮我建个单。</p></div>
        </div>
        <div data-testid="stChatMessage">
          <div data-testid="stChatMessageAvatarAssistant">A</div>
          <div data-testid="stChatMessageContent">
            <p>已为 3号注塑机 创建工单 TK-DEMO01，当前状态【待处理】。建议先停机检查密封圈，参考《注塑机维护手册》第 4.2 节。</p>
            <p>如需升级处理，可回复「升级」。</p>
          </div>
        </div>`;
      host.appendChild(wrap);
    }""")
    page.wait_for_timeout(600)

    data = page.evaluate("""() => {
      const msgs = document.querySelectorAll('[data-testid="stChatMessage"]');
      const out = [];
      msgs.forEach(m => {
        const c = m.querySelector('[data-testid="stChatMessageContent"]');
        const cs = getComputedStyle(c);
        const r = c.getBoundingClientRect();
        out.push({bg: cs.backgroundColor, radius: cs.borderRadius, pad: cs.padding,
                  w: Math.round(r.width), right: Math.round(r.right), align: cs.textAlign});
      });
      return out;
    }""")
    print(json.dumps(data, ensure_ascii=False, indent=1))
    page.screenshot(path=f"{OUT}/_style_bubble.png")
    b.close()
