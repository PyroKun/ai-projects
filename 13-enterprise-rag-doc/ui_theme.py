"""企业级 AI 助手 —— 主题层（视觉规范 v1.1 令牌 + v1.2 定稿约束）。

本文件只含两样东西：
1. ``CSS``：一整段样式，取值全部来自 :root 令牌，应用侧禁止裸写色值；
2. ``inject()``：把 CSS 以 <style> 注入当前 Streamlit 页面。

不含任何业务逻辑，也不读写 session_state。
"""

from __future__ import annotations

import streamlit as st

CSS: str = """
/* ============================================================
   企业级 AI 助手 · 亮色主题（锁死 light，不提供 dark 第二套）
   约束：important 声明全文件 <= 12 处；不用视口宽度单位做铺满；
        除输入区上方 24px 遮罩外无渐变；颜色一律走 var(--*)。
   --line（#E1E6E5）只允许出现 2 处装饰位：状态区下边线、侧栏底部上边线。
   其余任何可识别控件/边界的线一律 --line-strong（3:1 门槛）。
   ============================================================ */

:root{
  /* 底色 */
  --bg-page:#F7F8F8; --bg-sidebar:#F1F3F3; --bg-card:#FFFFFF; --bg-subtle:#F3F5F4;
  /* 文字 */
  --text-primary:#1A1D1C; --text-secondary:#565E5C; --text-tertiary:#67716E;
  --text-placeholder:#6A7471; --text-on-brand:#FFFFFF;
  /* 描边：--line 仅装饰，控件边界一律 --line-strong */
  --line:#E1E6E5; --line-soft:#EDF1F0; --line-strong:#828C89;
  /* 品牌 */
  --brand-500:#0D9488; --brand-600:#0F766E; --brand-700:#115E59; --brand-800:#0B4A45;
  --brand-tint:#E7F4F2; --brand-tint-border:#C9E6E1;
  /* 气泡：用户实底青绿不采纳，保持灰白克制 */
  --bubble-user:#E9F3F1; --bubble-user-fg:#1A1D1C;
  --bubble-ai:#FFFFFF; --bubble-ai-bg:#FFFFFF;
  /* 代码 */
  --code-bg:#F2F4F3; --code-fg:#0B5F58;
  /* 语义色 */
  --success-bg:#E9F7F1; --success-border:#B7E4CE; --success-fg:#0F6B4F; --success-dot:#0E8F5C;
  --warn-bg:#FEF6E7; --warn-border:#FBDCA6; --warn-fg:#8A5A0B; --warn-dot:#C07216;
  --error-bg:#FDEDEE; --error-border:#F7C7CA; --error-fg:#B4232F; --error-dot:#C8323F;
  /* 焦点：v1.2 改用 outline 方案，本令牌仅保留声明，不再用于绘制焦点环 */
  --focus-ring:rgba(13,148,136,.16);
  /* 字体 */
  --font-sans:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei","Source Han Sans SC","Noto Sans CJK SC",sans-serif;
  --font-mono:ui-monospace,SFMono-Regular,Menlo,Consolas,"Microsoft YaHei Mono",monospace;
  /* 间距 */
  --sp-1:4px; --sp-2:8px; --sp-3:12px; --sp-4:16px; --sp-5:24px; --sp-6:32px;
  /* 圆角 */
  --r-bubble:14px; --r-card:12px; --r-btn:8px; --r-input:28px; --r-pill:999px; --r-code:4px;
  /* 阴影 */
  --shadow-1:0 1px 2px rgba(16,24,22,.04);
  --shadow-2:0 6px 20px -6px rgba(16,24,22,.10),0 2px 6px rgba(16,24,22,.04);
  /* 尺寸：三档栅格 880 / 720 / 100%-24 */
  --w-sidebar:300px; --w-shell:880px; --w-prose:620px; --gutter:24px;
}

/* ------------------------------------------------------------
   1. 基座：根节点底色 / 文字 / 中文栈
   config.toml 的 font 只作用到 latin 栈，中文会回落到宋体，这里必须补全。
   ------------------------------------------------------------ */
html, body, .stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
.main{
  background:var(--bg-page);
  color:var(--text-primary);
  font-family:var(--font-sans);
  -webkit-font-smoothing:antialiased;
  text-rendering:optimizeLegibility;
}

.stMarkdown, .stMarkdown p, .stMarkdown li,
[data-testid="stMarkdownContainer"],
button, input, textarea, select,
[data-testid="stChatInput"] textarea,
[data-testid="stChatInputTextArea"],
[data-testid="stWidgetLabel"],
[data-testid="stCaptionContainer"]{
  font-family:var(--font-sans);
}

[data-testid="stMarkdownContainer"] p{
  color:var(--text-primary);
}

/* 主内容列：880 骨架，与三区共用同一条左基准线 */
[data-testid="stMainBlockContainer"], .block-container{
  max-width:var(--w-shell);
  margin-inline:auto;
  padding:20px 0 152px;
  box-sizing:border-box;
}

/* ------------------------------------------------------------
   2. 隐藏框架 chrome（侧栏 ▸ 入口保留可见，见 §3）
   ------------------------------------------------------------ */
#MainMenu,
footer,
[data-testid="stToolbar"],
[data-testid="stDecoration"]{
  display:none;
}
header[data-testid="stHeader"]{
  background:transparent;
  box-shadow:none;
}

/* ------------------------------------------------------------
   3. 侧边栏
   ------------------------------------------------------------ */
[data-testid="stSidebar"]{
  width:var(--w-sidebar) !important;
  min-width:var(--w-sidebar) !important;
  background:var(--bg-sidebar);
  border-right:1px solid var(--line-strong);
}
[data-testid="stSidebar"] > div:first-child{
  padding:20px 16px 16px;
}
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapseButton"] svg,
[data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarCollapsedControl"] svg{
  color:var(--text-tertiary);
  fill:var(--text-tertiary);
}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] label{
  font-size:12px;
  line-height:16px;
  font-weight:500;
  color:var(--text-secondary);
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
[data-testid="stSidebar"] .stCaption p{
  font-size:12px;
  line-height:18px;
  color:var(--text-tertiary);
}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{
  gap:8px;
}

/* 品牌区 */
.sb-brand{
  display:flex;
  align-items:center;
  gap:10px;
  padding:2px 0 14px;
}
.sb-brand-mark{
  flex:0 0 auto;
  width:28px; height:28px;
  border-radius:8px;
  background:var(--brand-600);
  color:var(--text-on-brand);
  font:600 12px/28px var(--font-sans);
  letter-spacing:.02em;
  text-align:center;
  display:inline-block;
}
.sb-brand-text{ display:flex; flex-direction:column; min-width:0; }
.sb-brand-name{
  font-size:14px; line-height:20px; font-weight:600;
  color:var(--text-primary);
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
}
.sb-brand-sub{
  font-size:11px; line-height:15px;
  color:var(--text-tertiary);
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
}

/* 分区标题 */
.sb-label{
  font-size:11px;
  line-height:16px;
  font-weight:600;
  letter-spacing:.08em;
  color:var(--text-tertiary);
  padding:2px 0;
}
/* 分区之间的分隔：可识别边界的线 → --line-strong */
.sb-div{
  height:1px;
  background:var(--line-strong);
  margin:16px 0;
}
/* 页脚：--line 允许的 2 处装饰位之一 */
.sb-foot{
  padding-top:14px;
  border-top:1px solid var(--line);
  margin-top:16px;
}
.sb-foot p{ font-size:11px; line-height:16px; color:var(--text-tertiary); }

/* ------------------------------------------------------------
   4. 上传控件：拖拽区 / 文件行 / browse 按钮
   ------------------------------------------------------------ */
[data-testid="stFileUploader"]{ margin-bottom:2px; }
[data-testid="stFileUploaderDropzone"]{
  min-height:120px;
  border-radius:var(--r-card);
  border:1px dashed var(--line-strong) !important;
  background:var(--bg-card) !important;
  padding:16px;
  display:flex;
  flex-direction:column;
  align-items:center;
  justify-content:center;
  text-align:center;
  gap:10px;
  transition:background-color .18s ease,border-color .18s ease;
}
[data-testid="stFileUploaderDropzone"]:hover{
  background:var(--brand-tint) !important;
  border-color:var(--brand-500) !important;
}
[data-testid="stFileUploaderDropzone"] > div{ width:100%; }
[data-testid="stFileUploaderDropzoneInstructions"],
[data-testid="stFileUploaderDropzoneInstructions"] *{
  text-align:center;
}
[data-testid="stFileUploaderDropzone"] [data-testid="stFileUploaderDropzoneInstructions"] > div > span,
[data-testid="stFileUploaderDropzone"] [data-testid="stFileUploaderDropzoneInstructions"] > div > span > span{
  font-size:13px;
  line-height:20px;
  color:var(--text-secondary);
}
[data-testid="stFileUploaderDropzone"] small{
  display:block;
  font-size:12px;
  line-height:18px;
  color:var(--text-tertiary);
}
/* browse 按钮：次按钮样式，绝不能是黑卡 */
[data-testid="stFileUploaderDropzone"] button,
[data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"]{
  background:var(--bg-card) !important;
  color:var(--text-primary) !important;
  border:1px solid var(--line-strong);
  border-radius:var(--r-btn);
  box-shadow:none;
  font-size:13px;
  line-height:20px;
  font-weight:500;
  min-height:36px;
  padding:6px 14px;
}
[data-testid="stFileUploaderDropzone"] button:hover{
  background:var(--bg-subtle) !important;
  border-color:var(--line-strong);
  color:var(--text-primary) !important;
}

/* 已上传文件行：控件边界 → --line-strong */
[data-testid="stFileUploaderFile"]{
  height:44px;
  display:flex;
  align-items:center;
  gap:8px;
  padding:0 10px;
  margin-top:6px;
  background:var(--bg-card);
  border:1px solid var(--line-strong);
  border-radius:var(--r-btn);
}
[data-testid="stFileUploaderFileName"]{
  font-size:13px;
  line-height:20px;
  color:var(--text-primary);
  white-space:nowrap;
  overflow:hidden;
  text-overflow:ellipsis;
  min-width:0;
}
[data-testid="stFileUploaderFile"] small,
[data-testid="stFileUploaderFile"] [data-testid="stFileUploaderFileData"]{
  font-size:11px;
  line-height:16px;
  color:var(--text-tertiary);
}
[data-testid="stFileUploaderFile"] button{ color:var(--text-tertiary); }

/* ------------------------------------------------------------
   5. 按钮分治（严禁无差别覆盖 button）
   ------------------------------------------------------------ */
/* 次按钮 */
.stButton > button,
[data-testid="stBaseButton-secondary"],
[data-testid="stDownloadButton"] > button,
button[kind="secondary"]{
  background:var(--bg-card);
  color:var(--text-primary);
  border:1px solid var(--line-strong);
  border-radius:var(--r-btn);
  box-shadow:none;
  font-size:14px;
  line-height:20px;
  font-weight:500;
  min-height:40px;
  padding:9px 14px;
  transition:background-color .16s ease,border-color .16s ease;
}
.stButton > button:hover:not(:disabled),
[data-testid="stBaseButton-secondary"]:hover:not(:disabled),
button[kind="secondary"]:hover:not(:disabled){
  background:var(--bg-subtle);
  border-color:var(--line-strong);
  color:var(--text-primary);
}
/* 主按钮 */
[data-testid="stBaseButton-primary"],
button[kind="primary"]{
  background:var(--brand-600);
  color:var(--text-on-brand);
  border:none;
  border-radius:var(--r-btn);
  box-shadow:none;
  font-size:14px;
  line-height:20px;
  font-weight:500;
  min-height:40px;
  padding:9px 14px;
  transition:background-color .16s ease;
}
[data-testid="stBaseButton-primary"]:hover:not(:disabled),
button[kind="primary"]:hover:not(:disabled){
  background:var(--brand-700);
  color:var(--text-on-brand);
}
[data-testid="stBaseButton-primary"]:active:not(:disabled),
button[kind="primary"]:active:not(:disabled){
  background:var(--brand-800);
  color:var(--text-on-brand);
}
/* 焦点环：2px brand + offset 2px；深底补 2px 白环成双环 */
.stButton > button:focus-visible,
[data-testid="stBaseButton-secondary"]:focus-visible,
[data-testid="stBaseButton-primary"]:focus-visible,
[data-testid="stDownloadButton"] > button:focus-visible,
[data-testid="stFileUploaderDropzone"] button:focus-visible,
[data-testid="stFileUploaderFile"] button:focus-visible,
[data-testid="stExpander"] summary:focus-visible,
[data-testid="stSidebarCollapseButton"]:focus-visible{
  outline:2px solid var(--brand-500);
  outline-offset:2px;
}
[data-testid="stBaseButton-primary"]:focus-visible,
[data-testid="stChatInputSubmitButton"]:focus-visible{
  outline:2px solid var(--brand-500);
  outline-offset:2px;
  box-shadow:0 0 0 2px #FFFFFF;
}
/* 卡片/插槽/建议卡上的焦点环 */
[data-testid="stMain"] [data-testid="stColumn"] .stButton > button:focus-visible{
  outline:2px solid var(--brand-500);
  outline-offset:2px;
  box-shadow:none;
}
/* 禁用态：放最后，压过前两条 */
button:disabled,
[data-testid="stBaseButton-secondary"]:disabled,
[data-testid="stBaseButton-primary"]:disabled{
  background:#E6EAE9;
  color:#9AA3A1;
  border:1px solid transparent;
  box-shadow:none;
  cursor:not-allowed;
  opacity:1;
}

/* 建议问题卡：作用域 = 主区列内按钮（确认行在侧栏，不受影响），整卡 64px 可点 */
[data-testid="stMain"] [data-testid="stColumn"] .stButton > button{
  height:64px;
  min-height:64px;
  border-radius:10px;
  border:1px solid var(--line-strong);
  background:var(--bg-card);
  color:var(--text-primary);
  font-size:14px;
  line-height:22px;
  font-weight:500;
  justify-content:flex-start;
  padding:0 14px;
  text-align:left;
  white-space:normal;
  box-shadow:none;
  transition:border-color .16s ease,box-shadow .16s ease;
}
[data-testid="stMain"] [data-testid="stColumn"] .stButton > button::before{
  content:"→";
  margin-right:10px;
  color:var(--text-placeholder);
  font-size:14px;
  line-height:22px;
}
[data-testid="stMain"] [data-testid="stColumn"] .stButton > button:hover:not(:disabled){
  border-color:var(--brand-500);
  box-shadow:var(--shadow-1);
  background:var(--bg-card);
  transform:none;
}
[data-testid="stMain"] [data-testid="stColumn"] .stButton > button:hover:not(:disabled)::before{
  color:var(--brand-500);
}

/* ------------------------------------------------------------
   6. 品牌头（64px，不 sticky、无边界线、不承载状态）
   ------------------------------------------------------------ */
[data-testid="stMainBlockContainer"] [data-testid="stHeading"]{
  padding:0;
}
[data-testid="stMainBlockContainer"] h1,
[data-testid="stMainBlockContainer"] [data-testid="stHeading"] h1{
  font-size:26px;
  line-height:34px;
  font-weight:700;
  color:var(--text-primary);
  letter-spacing:-.01em;
  margin:0;
  padding:0;
}
[data-testid="stMainBlockContainer"] > div:first-child [data-testid="stCaptionContainer"] p{
  font-size:14px;
  line-height:22px;
  color:var(--text-secondary);
}

/* ------------------------------------------------------------
   7. 常驻状态条（36px，独占一行，sticky，白底，下边线 --line）
   chip 说常驻态：未上传 / 待建索引 / 索引中 / 就绪 / 失败
   ------------------------------------------------------------ */
.kb-chip-row{
  height:36px;
  min-height:36px;
  display:flex;
  align-items:center;
  gap:8px;
  margin:2px 0 12px;
  padding:0;
  background:var(--bg-card);
  border-bottom:1px solid var(--line);
  position:sticky;
  top:0;
  z-index:20;
}
.kb-chip{
  display:inline-flex;
  align-items:center;
  gap:6px;
  padding:3px 10px;
  border-radius:var(--r-pill);
  border:1px solid var(--line-strong);
  background:var(--bg-subtle);
  color:var(--text-secondary);
  font-size:12px;
  line-height:18px;
  font-weight:500;
  white-space:nowrap;
}
.kb-chip-dot{
  width:7px; height:7px;
  border-radius:var(--r-pill);
  flex:0 0 auto;
  background:var(--text-tertiary);
  display:inline-block;
}
.kb-chip.parsing{
  background:var(--warn-bg);
  border-color:var(--warn-border);
  color:var(--warn-fg);
}
.kb-chip.parsing .kb-chip-dot{ background:var(--warn-dot); }
.kb-chip.ready{
  background:var(--success-bg);
  border-color:var(--success-border);
  color:var(--success-fg);
}
.kb-chip.ready .kb-chip-dot{ background:var(--success-dot); }
.kb-chip.failed{
  background:var(--error-bg);
  border-color:var(--error-border);
  color:var(--error-fg);
}
.kb-chip.failed .kb-chip-dot{ background:var(--error-dot); }

/* ------------------------------------------------------------
   8. 消息气泡
   ------------------------------------------------------------ */
[data-testid="stChatMessage"]{
  display:flex;
  align-items:flex-start;
  gap:10px;
  background:transparent;
  border:none;
  padding:0;
  margin:0 0 20px;
}
[data-testid="stChatMessageContent"]{
  background:transparent;
  border:none;
  padding:0;
  max-width:720px;
  color:var(--text-primary);
  font-size:15px;
  line-height:1.73;
}
[data-testid="stChatMessageContent"] p,
[data-testid="stChatMessageContent"] li,
[data-testid="stChatMessageContent"] span{
  font-size:15px;
  line-height:1.73;
  color:var(--text-primary);
}
/* 用户：右对齐，宽只影响换行，禁止截断/内滚/省略 */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]){
  flex-direction:row-reverse;
  justify-content:flex-start;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"],
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stChatMessageContent"]{
  max-width:640px;
  background:var(--bubble-user);
  border:none;
  border-radius:14px 14px 4px 14px;
  padding:10px 14px;
  color:var(--bubble-user-fg);
  overflow:visible;
  max-height:none;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] p,
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stChatMessageContent"] p{
  color:var(--bubble-user-fg);
  overflow:visible;
  text-overflow:clip;
  display:block;
  -webkit-line-clamp:none;
}
/* AI：无底 + 40px 左缩进 */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) [data-testid="stChatMessageContent"],
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) [data-testid="stChatMessageContent"]{
  padding-left:40px;
  background:transparent;
  max-width:720px;
}
/* 正文段落收窄到 620（≈41 字/行），骨架仍是 880 */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) [data-testid="stChatMessageContent"] p{
  max-width:var(--w-prose);
}
/* 头像统一 28 圆 */
[data-testid="stChatMessageAvatarUser"],
[data-testid="stChatMessageAvatarAssistant"],
[data-testid="stChatMessageAvatarCustom"]{
  width:28px; height:28px; min-width:28px;
  border-radius:var(--r-pill);
  background:var(--bg-subtle);
  border:1px solid var(--line-strong);
  color:var(--text-secondary);
  display:flex;
  align-items:center;
  justify-content:center;
  overflow:hidden;
  margin-top:2px;
  font-size:13px;
  line-height:1;
}
[data-testid="chatAvatarIcon-user"],
[data-testid="chatAvatarIcon-assistant"]{
  color:var(--text-secondary);
  fill:var(--text-secondary);
}
/* 气泡内代码（已移除旧版洋红高亮） */
[data-testid="stChatMessageContent"] code,
[data-testid="stMarkdownContainer"] code{
  background:var(--code-bg);
  color:var(--code-fg);
  border-radius:var(--r-code);
  padding:1px 5px;
  font-family:var(--font-mono);
  font-size:.9em;
}
[data-testid="stChatMessageContent"] pre{
  background:var(--code-bg);
  border:1px solid var(--line-strong);
  border-radius:var(--r-code);
  padding:10px 12px;
}
[data-testid="stChatMessageContent"] pre code{
  background:transparent;
  color:var(--code-fg);
  padding:0;
}

/* 提示徽标：通用回答 · 未依据文档 */
.kb-badge{
  display:inline-block;
  margin:0 0 8px;
  padding:2px 8px;
  border-radius:var(--r-pill);
  background:var(--warn-bg);
  border:1px solid var(--warn-border);
  color:var(--warn-fg);
  font-size:11px;
  line-height:18px;
  font-weight:500;
  letter-spacing:.01em;
}
/* 流式中断标注 */
.kb-note{
  display:block;
  margin-top:6px;
  font-size:12px;
  line-height:18px;
  color:var(--text-tertiary);
}
/* 引用块：白底 + 1px --line-strong 圆角卡 + 14px 左缩进（无竖线） */
[data-testid="stExpanderDetails"]{
  padding-left:14px;
  margin-top:4px;
  border-left:none;
}
.kb-snip{
  background:var(--bg-card);
  border:1px solid var(--line-strong);
  border-radius:8px;
  padding:12px 14px;
  font-size:13px;
  line-height:22px;
  color:var(--text-secondary);
  white-space:pre-wrap;
  margin:0 0 8px;
}

/* ------------------------------------------------------------
   9. 输入区：白卡 + 上方 24px 遮罩 + 40px 动作插槽
   ------------------------------------------------------------ */
[data-testid="stBottom"]{
  position:relative;
  background:var(--bg-page);
  border:none;
}
[data-testid="stBottom"]::before{
  content:"";
  position:absolute;
  left:0;
  right:0;
  top:-24px;
  height:24px;
  background:linear-gradient(to top, var(--bg-page), transparent);
  pointer-events:none;
}
[data-testid="stBottom"] > div,
[data-testid="stBottomBlockContainer"]{
  max-width:var(--w-shell);
  margin-inline:auto;
  padding:0 0 16px;
  background:transparent;
}
/* 本轮动作插槽：有内容才占位（min-height:0，不硬撑 40px 防跳动） */
.kb-slot{
  display:flex;
  align-items:center;
  gap:8px;
  min-height:0;
  padding:0;
  margin:0 0 8px;
  font-size:12px;
  line-height:18px;
  color:var(--text-tertiary);
}
.kb-slot:empty{ display:none; }
.kb-slot-chip{
  display:inline-flex;
  align-items:center;
  padding:4px 10px;
  border-radius:var(--r-pill);
  background:var(--bg-card);
  border:1px solid var(--line-strong);
  color:var(--text-secondary);
  font-size:12px;
  line-height:18px;
  font-weight:500;
  white-space:nowrap;
}
.kb-slot-chip.warn{
  background:var(--warn-bg);
  border-color:var(--warn-border);
  color:var(--warn-fg);
}
/* 本轮状态句：检索中/生成中/超时/额度/密钥/建库失败 */
.kb-slot-msg{
  display:inline-flex;
  align-items:center;
  gap:6px;
  padding:4px 10px;
  border-radius:var(--r-pill);
  border:1px solid var(--line-strong);
  background:var(--bg-card);
  color:var(--text-secondary);
  font-size:12px;
  line-height:18px;
  font-weight:500;
}
.kb-slot-msg.active{
  background:var(--warn-bg);
  border-color:var(--warn-border);
  color:var(--warn-fg);
}
.kb-slot-msg.error{
  background:var(--error-bg);
  border-color:var(--error-border);
  color:var(--error-fg);
}
.kb-slot-msg.done{
  background:var(--success-bg);
  border-color:var(--success-border);
  color:var(--success-fg);
}

[data-testid="stChatInput"]{
  min-height:56px;
  border-radius:var(--r-input);
  background:var(--bg-card) !important;
  border:1px solid var(--line-strong);
  box-shadow:var(--shadow-1);
  padding:8px 8px 8px 20px;
  transition:border-color .16s ease;
}
[data-testid="stChatInput"]:focus-within{
  border-color:var(--brand-500);
  outline:2px solid var(--brand-500);
  outline-offset:2px;
}
[data-testid="stChatInput"] textarea,
[data-testid="stChatInputTextArea"]{
  background:transparent;
  border:none;
  box-shadow:none;
  color:var(--text-primary);
  font-size:15px;
  line-height:24px;
  padding:8px 0;
  resize:none;
}
[data-testid="stChatInput"] textarea:focus,
[data-testid="stChatInput"] textarea:focus-visible,
[data-testid="stChatInputTextArea"]:focus{
  outline:none;
  box-shadow:none;
}
[data-testid="stChatInput"] textarea::placeholder,
[data-testid="stChatInputTextArea"]::placeholder{
  color:var(--text-placeholder);
  opacity:1;
}
[data-testid="stChatInputSubmitButton"]{
  width:40px; height:40px; min-width:40px;
  border-radius:var(--r-pill);
  background:var(--brand-600);
  color:var(--text-on-brand);
  border:none;
  display:flex;
  align-items:center;
  justify-content:center;
}
[data-testid="stChatInputSubmitButton"]:hover{
  background:var(--brand-700);
  color:var(--text-on-brand);
}
[data-testid="stChatInputSubmitButton"]:active{
  background:var(--brand-800);
}
[data-testid="stChatInputSubmitButton"] svg{
  fill:var(--text-on-brand);
  color:var(--text-on-brand);
}

/* ------------------------------------------------------------
   10. 折叠面板（引用触发头 / 技术细节）
   ------------------------------------------------------------ */
[data-testid="stExpander"]{
  border:none;
  box-shadow:none;
  background:transparent;
  margin:0 0 6px;
}
[data-testid="stExpander"] > details,
[data-testid="stExpander"] details{
  border:none;
  background:transparent;
}
[data-testid="stExpander"] summary{
  min-height:32px;
  padding:6px 8px;
  border-radius:6px;
  font-size:13px;
  line-height:20px;
  font-weight:500;
  color:var(--text-secondary);
  transition:background-color .16s ease;
}
[data-testid="stExpander"] summary:hover{
  background:var(--bg-subtle);
}
[data-testid="stExpander"] summary p{
  font-size:13px;
  line-height:20px;
  font-weight:500;
  color:var(--text-secondary);
}
[data-testid="stExpander"] summary svg{
  color:var(--text-tertiary);
  fill:var(--text-tertiary);
}
[data-testid="stExpanderDetails"] p{
  font-size:13px;
  line-height:22px;
  color:var(--text-secondary);
}

/* ------------------------------------------------------------
   11. 提示块（alert / success / info / warning / error）
   ------------------------------------------------------------ */
[data-testid="stAlert"]{
  border:1px solid var(--line-strong);
  border-left:1px solid var(--line-strong);
  border-radius:8px;
  background:var(--bg-card);
  color:var(--text-secondary);
  box-shadow:none;
  padding:10px 12px;
  font-size:13px;
  line-height:20px;
}
[data-testid="stAlert"] > div,
[data-testid="stAlert"] [role="alert"]{
  background:transparent;
  padding:0;
  border:none;
  box-shadow:none;
}
[data-testid="stAlert"] p,
[data-testid="stAlert"] span,
[data-testid="stAlert"] li{
  font-size:13px;
  line-height:20px;
  color:inherit;
}
[data-testid="stAlert"] svg{ fill:currentColor; color:inherit; }
[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]){
  background:var(--success-bg);
  border-color:var(--success-border);
  color:var(--success-fg);
}
[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]){
  background:var(--warn-bg);
  border-color:var(--warn-border);
  color:var(--warn-fg);
}
[data-testid="stAlert"]:has([data-testid="stAlertContentError"]){
  background:var(--error-bg);
  border-color:var(--error-border);
  color:var(--error-fg);
}
[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]){
  background:var(--brand-tint);
  border-color:var(--brand-tint-border);
  color:var(--brand-700);
}

/* ------------------------------------------------------------
   12. 空态
   ------------------------------------------------------------ */
.empty-card{
  display:flex;
  align-items:flex-start;
  gap:16px;
  padding:24px;
  margin:16px 0 24px;
  background:var(--bg-card);
  border:1px solid var(--line-strong);
  border-radius:var(--r-card);
  box-shadow:var(--shadow-1);
}
.empty-icon{
  flex:0 0 auto;
  width:56px; height:56px;
  border-radius:16px;
  background:var(--brand-tint);
  border:1px solid var(--brand-tint-border);
  color:var(--brand-600);
  display:flex;
  align-items:center;
  justify-content:center;
  font-size:22px;
  line-height:1;
}
.empty-copy{ min-width:0; padding-top:2px; }
.empty-title{
  font-size:16px;
  line-height:24px;
  font-weight:600;
  color:var(--text-primary);
  margin-bottom:4px;
}
.empty-desc{
  font-size:13px;
  line-height:21px;
  color:var(--text-secondary);
}
.group-label{
  font-size:11px;
  line-height:16px;
  font-weight:600;
  letter-spacing:.08em;
  color:var(--text-tertiary);
  margin:0 0 10px;
}

/* ------------------------------------------------------------
   13. 滚动条
   ------------------------------------------------------------ */
*{
  scrollbar-width:thin;
  scrollbar-color:#D3D9D8 transparent;
}
::-webkit-scrollbar{ width:8px; height:8px; }
::-webkit-scrollbar-track{ background:transparent; }
::-webkit-scrollbar-thumb{
  background:#D3D9D8;
  border-radius:4px;
}
::-webkit-scrollbar-thumb:hover{ background:var(--line-strong); }

/* ------------------------------------------------------------
   14. 降级动效
   ------------------------------------------------------------ */
@media (prefers-reduced-motion: reduce){
  *, *::before, *::after{
    transition:none;
    animation:none;
    scroll-behavior:auto;
  }
}

/* ------------------------------------------------------------
   15. 三档栅格：>=1200 / 768-1199 / <768
   ------------------------------------------------------------ */
@media (max-width:1199px){
  :root{
    --w-shell:min(calc(100% - 32px), 720px);
    --w-prose:620px;
  }
  [data-testid="stMainBlockContainer"], .block-container{
    padding:16px 16px 148px;
  }
  [data-testid="stBottom"] > div,
  [data-testid="stBottomBlockContainer"]{
    padding:0 16px 16px;
  }
  [data-testid="stChatMessageContent"]{ max-width:640px; }
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"]{
    max-width:560px;
  }
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) [data-testid="stChatMessageContent"]{
    max-width:640px;
  }
}

@media (max-width:768px){
  :root{
    --w-shell:calc(100% - 24px);
    --w-prose:100%;
    --gutter:12px;
  }
  [data-testid="stMainBlockContainer"], .block-container{
    max-width:100%;
    padding:12px 12px 148px;
  }
  [data-testid="stBottom"] > div,
  [data-testid="stBottomBlockContainer"]{
    max-width:100%;
    padding:0 12px 12px;
  }
  /* 常驻状态条在移动端不 sticky（sticky 失效就退普通块，不改滚动容器 overflow） */
  .kb-chip-row{
    position:static;
  }
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"]{
    max-width:85%;
  }
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) [data-testid="stChatMessageContent"]{
    max-width:85%;
    padding-left:12px;
  }
  [data-testid="stFileUploaderDropzone"]{ min-height:96px; }
  .empty-card{ padding:16px; gap:12px; }
  /* 移动端点击目标 44px，间距 12 */
  .stButton > button,
  [data-testid="stBaseButton-secondary"],
  [data-testid="stBaseButton-primary"]{ min-height:44px; }
  /* 建议卡窄屏同步 64px */
  [data-testid="stMain"] [data-testid="stColumn"] .stButton > button{
    height:64px;
    min-height:64px;
  }
}
"""


def inject() -> None:
    """把主题 CSS 注入当前页面。必须在 set_page_config 之后立刻调用。"""
    st.markdown("<style>" + CSS + "</style>", unsafe_allow_html=True)
