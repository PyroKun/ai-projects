"""发消息后 dump stChatMessage 的完整子结构、flex 属性、margin。"""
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
    for _ in range(7):
        page.wait_for_timeout(5000)
        if page.evaluate("""() => document.querySelectorAll('[data-testid="stChatMessage"]').length""") >= 2:
            break

    data = page.evaluate("""() => {
      const out = [];
      document.querySelectorAll('[data-testid="stChatMessage"]').forEach((m, i) => {
        const cs = getComputedStyle(m);
        const r = m.getBoundingClientRect();
        const kids = [];
        for (const k of m.children) {
          const kr = k.getBoundingClientRect();
          const kcs = getComputedStyle(k);
          kids.push({
            tag: k.tagName,
            testid: k.getAttribute('data-testid') || '',
            cls: String(k.className).slice(0, 46),
            rect: [Math.round(kr.left), Math.round(kr.right), Math.round(kr.width)],
            flex: kcs.flex, margin: kcs.margin, width: kcs.width,
            containsContent: !!k.querySelector('[data-testid="stChatMessageContent"]'),
          });
        }
        out.push({
          idx: i,
          display: cs.display, flexDir: cs.flexDirection, justify: cs.justifyContent, gap: cs.gap,
          msgRect: [Math.round(r.left), Math.round(r.right), Math.round(r.width)],
          kids,
        });
      });
      return out;
    }""")
    print(json.dumps(data, ensure_ascii=False, indent=1))
    b.close()
