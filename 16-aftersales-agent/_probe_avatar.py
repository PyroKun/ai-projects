"""发一条消息，dump 真实头像 DOM 与几何，确认结构与可改属性。"""
from playwright.sync_api import sync_playwright
import json

URL = "http://localhost:8598"

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    page = b.new_page(viewport={"width": 1280, "height": 820})
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(4500)

    ta = page.locator('[data-testid="stChatInputTextArea"]')
    if ta.count():
        ta.first.fill("你好")
        page.keyboard.press("Enter")
    # 等 Agent 回答（API 可能慢）；最多 35s
    for _ in range(7):
        page.wait_for_timeout(5000)
        n = page.evaluate("""() => document.querySelectorAll('[data-testid="stChatMessage"]').length""")
        if n >= 2:
            break

    data = page.evaluate("""() => {
      const out = [];
      const seen = new Set();
      for (const el of document.querySelectorAll('[data-testid*="Avatar"], [data-testid*="avatar"], [data-testid="stMessageAvatar"]')) {
        const r = el.getBoundingClientRect();
        const cs = getComputedStyle(el);
        out.push({
          testid: el.getAttribute('data-testid'),
          tag: el.tagName,
          html: el.outerHTML.slice(0, 320),
          rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
          bg: cs.backgroundColor, color: cs.color, radius: cs.borderRadius,
          display: cs.display, overflow: cs.overflow,
        });
      }
      const msgs = [];
      document.querySelectorAll('[data-testid="stChatMessage"]').forEach(m => {
        const content = m.querySelector('[data-testid="stChatMessageContent"]');
        const r = m.getBoundingClientRect();
        const cr = content ? content.getBoundingClientRect() : null;
        msgs.push({
          gap: getComputedStyle(m).gap,
          msgRect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
          contentRect: cr ? [Math.round(cr.left), Math.round(cr.top), Math.round(cr.width)] : null,
          childCount: m.children.length,
        });
      });
      return {avatars: out, messages: msgs};
    }""")
    print(json.dumps(data, ensure_ascii=False, indent=1))
    page.screenshot(path="E:/ai-projects/16-aftersales-agent/_avatar_before.png")
    b.close()
