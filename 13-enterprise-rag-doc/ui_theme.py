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
   约束：不用视口宽度单位做铺满；
        除输入区上方 24px 遮罩外无渐变；颜色一律走 var(--*)。
   important 预算分两档：
     · 基础区块（§1–§15）最多 13 处，全部用于压 Streamlit 内联样式；
       其中移动端建议卡竖排的 width/flex 两条不可摘（摘了列高会塌陷）。
     · 必须在运行时推翻框架状态的区域（输入条 fixed、移动端抽屉、菜单开关、
       遮罩、reduced-motion）不受该预算约束，集中放在 §16 与
       DRAWER_CSS_OPEN / DRAWER_CSS_CLOSED 内，便于一处审计；
       新增 !important 一律只允许落在这两块。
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
:is([data-testid="stMain"],[data-testid="stMainBlockContainer"]),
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
  padding:20px 0;
  /* 输入条改成 position:fixed 后，底部让位必须按固定条高度重算，不能再用旧的 152px */
  padding-bottom:calc(128px + max(12px, env(safe-area-inset-bottom)));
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
  background:var(--bg-sidebar);
  border-right:1px solid var(--line-strong);
}
/* 宽度不在这里声明：桌面端由 DESKTOP_CSS_OPEN / CLOSED 独占控制（见文件末尾），
   移动端由 DRAWER_CSS_* 控制。早期版本在这里无条件写 width:300px !important，
   直接盖掉了 Streamlit 的收起；后来改成只在 [aria-expanded="true"] 生效，
   又出现反向事故：云端首帧 aria-expanded 就是 false，于是侧栏被我们隐藏、
   而 Python 侧的 pc_nav 仍是 True 不渲染展开按钮——PC 端整条侧栏凭空消失。
   现在改成「Python 状态是唯一真相，CSS 强制服从」，不再看 aria。 */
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
/* 收起后的「重新展开」入口：Streamlit 只在侧栏收起时才渲染它，
   做成明确的 36×36 方形按钮，避免用户收起后找不到回来的路。 */
@media (min-width:769px){
  /* 侧栏内的「收起」按钮：Streamlit 默认 visibility:hidden，只在悬停时闪现，
     用户根本找不到入口。桌面端常显（半透明），悬停加实。 */
  [data-testid="stSidebarCollapseButton"]{
    visibility:visible;
    opacity:.55;
    transition:opacity .16s ease;
  }
  [data-testid="stSidebar"]:hover [data-testid="stSidebarCollapseButton"],
  [data-testid="stSidebarCollapseButton"]:hover,
  [data-testid="stSidebarCollapseButton"]:focus-within{
    opacity:1;
  }
  [data-testid="stSidebarCollapseButton"] button{
    width:32px;
    height:32px;
    min-height:32px;
    padding:0;
    border-radius:8px;
    background:var(--bg-card);
    border:1px solid var(--line-strong);
    color:var(--text-secondary);
    display:flex;
    align-items:center;
    justify-content:center;
  }
  [data-testid="stSidebarCollapseButton"] button:hover{
    background:var(--bg-subtle);
    color:var(--text-primary);
  }
  [data-testid="stSidebarCollapsedControl"]{
    z-index:60;
  }
  [data-testid="stSidebarCollapsedControl"] button{
    width:36px;
    height:36px;
    min-height:36px;
    padding:0;
    border-radius:8px;
    background:var(--bg-card);
    border:1px solid var(--line-strong);
    box-shadow:var(--shadow-1);
    color:var(--text-secondary);
    display:flex;
    align-items:center;
    justify-content:center;
  }
  [data-testid="stSidebarCollapsedControl"] button:hover{
    background:var(--bg-subtle);
    color:var(--text-primary);
  }
  [data-testid="stSidebarCollapsedControl"] button:focus-visible{
    outline:2px solid var(--brand-500);
    outline-offset:2px;
  }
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
:is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"] .stButton > button:focus-visible{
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
:is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"] .stButton > button{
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
:is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"] .stButton > button::before{
  content:"→";
  margin-right:10px;
  color:var(--text-placeholder);
  font-size:14px;
  line-height:22px;
}
:is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"] .stButton > button:hover:not(:disabled){
  border-color:var(--brand-500);
  box-shadow:var(--shadow-1);
  background:var(--bg-card);
  transform:none;
}
:is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"] .stButton > button:hover:not(:disabled)::before{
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
/* 上一轮被打断时的提示胶囊（配合「重新回答」按钮） */
.kb-hint{
  display:inline-block;
  margin:6px 0 6px;
  padding:3px 10px;
  border-radius:var(--r-pill);
  background:var(--warn-bg);
  border:1px solid var(--warn-border);
  color:var(--warn-fg);
  font-size:12px;
  line-height:18px;
  font-weight:500;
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
  position:fixed !important;
  left:0;
  right:0;
  bottom:0;
  z-index:30;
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
  padding:0 12px calc(12px + max(12px, env(safe-area-inset-bottom)));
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
    padding:16px 16px;
    padding-bottom:calc(128px + max(12px, env(safe-area-inset-bottom)));
  }
  [data-testid="stBottom"] > div,
  [data-testid="stBottomBlockContainer"]{
    padding:0 16px calc(12px + max(12px, env(safe-area-inset-bottom)));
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
    /* 顶部 60px 给 48px 自建菜单开关让位，左右 12px */
    padding:60px 12px;
    padding-bottom:calc(128px + max(12px, env(safe-area-inset-bottom)));
  }
  [data-testid="stBottom"] > div,
  [data-testid="stBottomBlockContainer"]{
    max-width:100%;
    padding:0 12px calc(12px + max(12px, env(safe-area-inset-bottom)));
  }
  /* 品牌头窄屏重设：22/30/700，副标题 14/22 */
  [data-testid="stMainBlockContainer"] h1,
  [data-testid="stMainBlockContainer"] [data-testid="stHeading"] h1{
    font-size:22px;
    line-height:30px;
    font-weight:700;
  }
  [data-testid="stMainBlockContainer"] > div:first-child [data-testid="stCaptionContainer"] p{
    font-size:14px;
    line-height:22px;
  }
  /* 建议卡必须竖排：Streamlit 的 st.columns 窄屏不会自动堆叠 */
  :is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stHorizontalBlock"]{
    flex-direction:column;
    gap:8px;
  }
  :is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"]{
    width:100% !important;
    flex:0 0 auto !important;
  }
  /* 常驻状态条在移动端不 sticky（sticky 失效就退普通块，不改滚动容器 overflow） */
  .kb-chip-row{
    position:static;
  }
  /* 头像回收横向空间，气泡吃满 */
  [data-testid="stChatMessageAvatarUser"],
  [data-testid="stChatMessageAvatarAssistant"],
  [data-testid="stMessageAvatar"]{
    display:none;
  }
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"]{
    max-width:88%;
  }
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) [data-testid="stChatMessageContent"]{
    max-width:100%;
    padding-left:0;
  }
  /* iOS 聚焦不缩放 */
  [data-testid="stChatInput"] textarea,
  [data-testid="stChatInputTextArea"]{
    font-size:16px;
  }
  [data-testid="stFileUploaderDropzone"]{ min-height:96px; }
  .empty-card{ padding:16px; gap:12px; }
  /* 移动端点击目标 44px，间距 12 */
  .stButton > button,
  [data-testid="stBaseButton-secondary"],
  [data-testid="stBaseButton-primary"]{ min-height:44px; }
  /* 建议卡竖排后单卡 52px 起：文案换行允许自然增高，不裁切（height:auto 才能压住桌面 64px） */
  :is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"] .stButton > button{
    height:auto;
    min-height:52px;
  }
}

/* ------------------------------------------------------------
   16. 移动端自建侧栏开关（挂 .st-key-nav_toggle_wrap）
   Streamlit 1.39+ 会给带 key 的容器自动加 .st-key-<key> 类，
   所以这里不需要从 Python 侧写 class，也就无法用 is-open 切形态：
   打开态的 ✕ 由 DRAWER_CSS_OPEN 覆盖 ::before 实现。
   ------------------------------------------------------------ */
.sr-only{
  position:absolute;
  width:1px; height:1px;
  padding:0; margin:-1px;
  overflow:hidden;
  clip:rect(0 0 0 0);
  white-space:nowrap;
  border:0;
}
@media (max-width:768px){
  .st-key-nav_toggle_wrap{
    position:fixed;
    left:12px;
    top:calc(8px + max(8px, env(safe-area-inset-top)));
    z-index:999999;
    width:48px;
  }
  .st-key-nav_toggle_wrap .stButton > button{
    width:48px; height:48px; min-height:48px;
    padding:0;
    border-radius:12px;
    background:var(--bg-card);
    border:1px solid var(--line-strong);
    box-shadow:var(--shadow-2);
    position:relative;
    display:flex;
    align-items:center;
    justify-content:center;
    gap:0;
  }
  /* 保留按钮可访问名，只把字收成 0 号（不 display:none） */
  .st-key-nav_toggle_wrap .stButton > button p{
    font-size:0;
    line-height:0;
  }
  /* 三道杠 */
  .st-key-nav_toggle_wrap .stButton > button::before{
    content:"";
    width:18px; height:14px;
    background:
      linear-gradient(var(--text-primary),var(--text-primary)) 0 0/18px 2px no-repeat,
      linear-gradient(var(--text-primary),var(--text-primary)) 0 6px/18px 2px no-repeat,
      linear-gradient(var(--text-primary),var(--text-primary)) 0 12px/18px 2px no-repeat;
  }
}
@media (min-width:769px){
  .st-key-nav_toggle_wrap{ display:none !important; }
}

/* ------------------------------------------------------------
   17. 横屏 / 短屏侧栏压缩（契约 §6.2：纯间距压缩，不动断点、不复制抽屉、不碰定位）
   判定依据：动作可达性 > 信息完整性。短屏藏掉的是主区已有的品牌与页脚环境信息，
   不是功能。只用 pointer:coarse 收窄 —— 桌面窄高窗口的 primary pointer 是 fine，
   永远不会命中；手机/平板横竖屏都是 coarse，故比 orientation:landscape 更准。
   注：契约原稿的 `padding-top:48px` 未采纳 —— 812×375 落在桌面档，本就没有抽屉的
   56px 顶距（基础 20px），写 48 反而多花 28px；抽屉档下它又被 DRAWER_CSS_OPEN 的
   `padding` 简写压掉，属死规则。
   ------------------------------------------------------------ */
@media (max-height:520px) and (pointer:coarse){
  [data-testid="stSidebar"] [data-testid="stVerticalBlock"]{ gap:6px; }
  [data-testid="stSidebar"] .sb-brand{ display:none; }
  [data-testid="stSidebar"] .sb-div{ margin:10px 0; }
  [data-testid="stSidebar"] .sb-foot{ display:none; }
  [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"]{ min-height:64px; }
}
"""

# 抽屉打开态 / 关闭态：只在 inject() 里二选一注入（都是移动端专用块）
DRAWER_CSS_OPEN: str = """
@media (max-width:768px){
  /* 自建抽屉：直接接管原生侧栏，不使用它自带的开合箭头 */
  [data-testid="stSidebar"]{
    display:block !important;
    visibility:visible !important;
    position:fixed !important;
    left:0 !important;
    top:0 !important;
    bottom:0 !important;
    width:min(86vw,340px) !important;
    min-width:0 !important;
    max-width:340px !important;
    height:100vh;
    height:100dvh;
    transform:translateX(0) !important;
    z-index:999996 !important;
    border-radius:0 16px 16px 0;
    border-right:1px solid var(--line-strong);
    box-shadow:0 12px 32px -8px rgba(16,24,22,.28), 0 0 0 1px rgba(16,24,22,.06);
    overscroll-behavior:contain;
    padding-top:56px;
    /* 与关闭态成对：可见性立即生效，只让 transform 走 240ms 滑入 */
    pointer-events:auto !important;
    transition:transform 240ms cubic-bezier(.32,.72,0,1), visibility 0s linear 0s !important;
  }
  /* 压住上面这条 !important：减动效用户不吃 240ms 滑入（必须排在本块内、且在 transition 之后） */
  @media (prefers-reduced-motion: reduce){
    [data-testid="stSidebar"]{ transition:none !important; }
  }
  [data-testid="stSidebar"] > div:first-child{
    padding:0 16px calc(16px + max(12px, env(safe-area-inset-bottom)));
  }
  /* 自带箭头与我们冲突，移动端隐藏 */
  [data-testid="stSidebarCollapsedControl"]{ display:none !important; }
  /* 开关压在抽屉之上：抽屉 999996 / 遮罩 999995 / 开关 999999 */
  .st-key-nav_toggle_wrap .stButton > button::before{
    background:
      linear-gradient(45deg, transparent 47%, var(--text-primary) 47% 53%, transparent 53%),
      linear-gradient(-45deg, transparent 47%, var(--text-primary) 47% 53%, transparent 53%);
  }
  /* 遮罩是真按钮，整屏可点、挡住抽屉外的滚动 */
  .st-key-nav_backdrop{
    position:fixed !important;
    inset:0 !important;
    z-index:999995 !important;
  }
  .st-key-nav_backdrop .stButton > button{
    width:100vw; height:100vh; height:100dvh;
    border:0;
    border-radius:0;
    padding:0;
    background:rgba(16,24,22,.32);
    box-shadow:none;
    color:transparent;
    font-size:0;
    cursor:pointer;
    touch-action:none;
    overscroll-behavior:contain;
  }
  .st-key-nav_backdrop .stButton > button p{ font-size:0; }
}
"""

DRAWER_CSS_CLOSED: str = """
@media (max-width:768px){
  /* 关闭态不动 stSidebar 的 display：display:none 会和原生滑出动画打架、rerun 首帧闪。
     但只靠原生离屏不够硬（iOS 边缘命中 + Tab 仍会进抽屉），故补成对的两道纯 CSS：
     visibility → 不可见、不可聚焦；pointer-events → 不可点。transform 与打开态成对。 */
  [data-testid="stSidebar"]{
    visibility:hidden;
    pointer-events:none;
    transform:translateX(-100%) !important;
    transition:transform 180ms cubic-bezier(.4,0,1,1), visibility 0s linear 180ms;
  }
  /* 减动效用户不吃 180ms 滑出，可见性立即置灰（与打开态对称） */
  @media (prefers-reduced-motion: reduce){
    [data-testid="stSidebar"]{ transition:none !important; visibility:hidden; }
  }
  /* 关闭态只收掉原生箭头 */
  [data-testid="stSidebarCollapsedControl"]{ display:none !important; }
}
"""

# ------------------------------------------------------------ 桌面端侧栏开合
# 为什么自建：Streamlit 1.6x 收起侧栏后**不再渲染任何展开入口**
# （stSidebarCollapsedControl 在 DOM 里根本不存在），用户收起后无法回来。
# 所以桌面端改由我们自己的按钮接管，两个方向都由 session_state 驱动。
DESKTOP_CSS_BASE: str = """
@media (min-width:769px){
  /* 原生收起按钮两个方向都不够用，隐藏，避免和自建按钮并存 */
  [data-testid="stSidebarCollapseButton"]{ display:none !important; }

  /* Streamlit 的 header 是一条高 48px 的透明浮层，会吃掉落在顶部 48px 内的点击
     （实测把侧栏顶部的收起按钮整块挡住）。让 header 本身穿透，只把它的子元素
     （右上角工具栏 / Deploy 等）恢复可点。 */
  [data-testid="stHeader"]{ pointer-events:none; }
  [data-testid="stHeader"] > *{ pointer-events:auto; }

  /* 展开态：收起按钮放在侧栏顶部右侧，是普通文档流元素——
     不做 fixed 浮层，就不会被侧栏内容抢走点击（实测会被 stSidebarContent 拦截）。 */
  .st-key-pc_nav_collapse{
    display:flex;
    /* Streamlit 的 stVerticalBlock 是纵向 flex：justify-content 控的是纵向，
       横向要靠 align-items 才能把按钮推到右边。 */
    align-items:flex-end;
    justify-content:flex-start;
    width:100%;
    margin:0 0 6px;
  }
  .st-key-pc_nav_collapse .stButton{ margin-left:auto; }
  .st-key-pc_nav_collapse .stButton > button,
  .st-key-pc_nav_expand .stButton > button{
    width:32px; height:32px; min-height:32px;
    padding:0;
    border-radius:8px;
    background:var(--bg-card);
    border:1px solid var(--line-strong);
    color:var(--text-secondary);
    display:flex;
    align-items:center;
    justify-content:center;
  }
  .st-key-pc_nav_collapse .stButton > button p,
  .st-key-pc_nav_expand .stButton > button p{ font-size:0; line-height:0; }
  .st-key-pc_nav_collapse .stButton > button::before,
  .st-key-pc_nav_expand .stButton > button::before{
    font-size:16px;
    line-height:1;
    color:currentColor;
  }
  .st-key-pc_nav_collapse .stButton > button:hover,
  .st-key-pc_nav_expand .stButton > button:hover{
    background:var(--bg-subtle);
    color:var(--text-primary);
  }
  .st-key-pc_nav_collapse .stButton > button:focus-visible,
  .st-key-pc_nav_expand .stButton > button:focus-visible{
    outline:2px solid var(--brand-500);
    outline-offset:2px;
  }

  /* 收起态：展开按钮浮在页面左上角。此时侧栏宽度为 0，不存在遮挡与抢点击。 */
  .st-key-pc_nav_expand{
    position:fixed;
    top:12px;
    left:12px;
    z-index:80;
  }
  .st-key-pc_nav_expand .stButton > button{
    width:36px; height:36px; min-height:36px;
    box-shadow:var(--shadow-1);
  }
  .st-key-pc_nav_expand .stButton > button::before{ content:"\\203A"; }
}
@media (max-width:768px){
  .st-key-pc_nav_collapse,
  .st-key-pc_nav_expand{ display:none !important; }
}

/* ------------------------------------------------------------
   18. 移动端侧栏文字防溢出（窄屏 / 部署环境字体差异兜底）
   作用域严格限定：只在 @media (max-width:768px) 内、且必须落在 stSidebar 之下。
   桌面端（>=769px）与主区一律不命中，故不会改变已验收的 PC 布局与聊天区。
   背景：本地 320/360/375 三档实测侧栏文字 scrollWidth==clientWidth 不溢出；
   但部署环境字体更宽 / Streamlit 版本不同时，以下几类 nowrap 文本会被顶破
   容器或把 flex 子项撑成竖排：品牌名、上传说明、按钮文字、页脚。这里做兜底。
   ------------------------------------------------------------ */
@media (max-width:768px){
  /* 横向兜底：任何子元素都不得把抽屉撑出横向滚动；纵向仍可滚动到底部页脚 */
  [data-testid="stSidebar"]{
    overflow-x:hidden;
    overflow-y:auto;
  }
  /* flex/grid 子项默认 min-width:auto 会无视父容器宽度顶破布局，统一归零 */
  [data-testid="stSidebar"] *,
  [data-testid="stSidebar"] *::before,
  [data-testid="stSidebar"] *::after{
    min-width:0;
  }
  /* 文本节点：长英文/URL/中文混排在必要时断行，不超出容器宽度 */
  [data-testid="stSidebar"] p,
  [data-testid="stSidebar"] span,
  [data-testid="stSidebar"] small,
  [data-testid="stSidebar"] label,
  [data-testid="stSidebar"] div{
    max-width:100%;
    overflow-wrap:break-word;
    word-break:break-word;
  }
  /* 功能列表按钮：Streamlit 默认 white-space:nowrap，窄屏长文案会溢出或竖排，
     改为可换行 + 居中，长文案自然折成两行且点击目标不缩水 */
  [data-testid="stSidebar"] button,
  [data-testid="stSidebar"] .stButton > button{
    white-space:normal !important;
    overflow-wrap:anywhere;
    word-break:break-word;
    text-align:center;
  }
  /* 品牌区：文字列允许收缩；品牌名/副标题保持单行 + 省略号，超长不越界 */
  [data-testid="stSidebar"] .sb-brand{ min-width:0; }
  [data-testid="stSidebar"] .sb-brand-text{
    min-width:0;
    flex:1 1 auto;
    overflow:hidden;
  }
  [data-testid="stSidebar"] .sb-brand-name,
  [data-testid="stSidebar"] .sb-brand-sub{
    display:block;
    max-width:100%;
    white-space:nowrap;
    overflow:hidden;
    text-overflow:ellipsis;
  }
  /* 上传说明与页脚：nowrap 改为可换行，部署环境字体更宽时也不溢出 */
  [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small,
  [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] span,
  [data-testid="stSidebar"] .sb-foot p{
    white-space:normal !important;
    overflow-wrap:anywhere;
  }
}
"""

# 展开态：收起按钮就在侧栏里，不需要额外定位；箭头朝左表示「可以收起」
DESKTOP_CSS_OPEN: str = """
@media (min-width:769px){
  /* 强制可见 + 固定宽度：不再依赖 aria-expanded，避免框架首帧状态与我们的
     状态不一致时整条侧栏消失（云端实测踩过）。 */
  [data-testid="stSidebar"]{
    width:var(--w-sidebar) !important;
    min-width:var(--w-sidebar) !important;
    max-width:none !important;
    visibility:visible !important;
    pointer-events:auto !important;
    transform:none !important;
    overflow:visible !important;
    border-right:1px solid var(--line-strong);
  }
  .st-key-pc_nav_collapse .stButton > button::before{ content:"\\2039"; }
  /* 输入条是 fixed 且 left:0 会横跨整个视口，展开侧栏时左段会被侧栏压住
     （实测「将不引用文档」被切成半句）。用 padding-left 让出侧栏宽度：
     父盒变窄后，内层 max-width + margin:auto 就会在主区里居中，
     与内容列共用同一条基准线。用 padding 而不是 left，是因为内层是相对父宽度居中的。 */
  [data-testid="stBottom"]{
    left:0 !important;
    padding-left:var(--w-sidebar);
    box-sizing:border-box;
  }
}
"""

# 收起态：侧栏宽度归零（关键：不留 300px 空白，右侧内容才能伸展）
DESKTOP_CSS_CLOSED: str = """
@media (min-width:769px){
  [data-testid="stSidebar"]{
    width:0 !important;
    min-width:0 !important;
    max-width:0 !important;
    border-right:none;
    overflow:hidden;
    visibility:hidden;
    pointer-events:none;
  }
  [data-testid="stBottom"]{ left:0 !important; padding-left:0; }
}
"""


def inject(nav_open: bool = False, pc_nav: bool = True) -> None:
    """把主题 CSS 注入当前页面。必须在 set_page_config 之后立刻调用。

    nav_open：移动端抽屉开关（True=抽屉展开）。
    pc_nav：桌面端侧栏是否展开（True=展开，默认值即初始态）。
    两个状态分开，是因为移动端默认收起、桌面端默认展开，共用一个布尔会打架。
    """
    drawer = DRAWER_CSS_OPEN if nav_open else DRAWER_CSS_CLOSED
    desktop = DESKTOP_CSS_OPEN if pc_nav else DESKTOP_CSS_CLOSED
    st.markdown(
        f"<style>{CSS}{DESKTOP_CSS_BASE}{desktop}{drawer}</style>",
        unsafe_allow_html=True,
    )
    if nav_open:
        st.markdown(
            '<span class="sr-only" role="status">侧栏已打开</span>',
            unsafe_allow_html=True,
        )
