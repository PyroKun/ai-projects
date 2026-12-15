import uuid

import pandas as pd
import sqlite3
import streamlit as st

from agent_core import run_agent
from agent_tools import list_events
from init_db import init_db

st.set_page_config(
    page_title="企业级售后 Agent",
    page_icon="🛠️",
    layout="wide",
    # auto：桌面宽屏展开、手机窄屏自动收起。写死 expanded 会让手机一进页面
    # 就被 340px 侧栏浮层遮掉 86% 屏幕。
    initial_sidebar_state="auto",
)

# 云端 /mount/src 只读、且仓库里的 db 可能缺表缺列：启动即自检建表。
# 与 agent_tools 共用 resolve_db_path 的缓存结果，保证写操作也落在同一个库。
DB_PATH = init_db()

# ================================================================ 主题层（内联）
# 单文件内联，不做独立 ui_theme.py：避免"web_ui 新 / theme 旧"两文件版本错配
# 导致线上白屏或半亮半黑（13-enterprise-rag-doc 已踩过这个坑）。
CSS = """
:root{
  --bg-page:#F7F8F8;
  --bg-card:#FFFFFF;
  --bg-sidebar:#FFFFFF;
  --bg-subtle:#F1F3F3;
  --bg-hover:#EEF2F1;
  --text-primary:#1A1D1C;
  --text-secondary:#565E5C;
  --text-tertiary:#727C79;
  --line:#E6EAE9;
  --line-strong:#D3DAD8;
  --brand-50:#F0FDFA;
  --brand-100:#E0F2EF;
  --brand-500:#0D9488;
  --brand-600:#0F766E;
  --brand-700:#115E59;
  --brand-800:#0B4A45;
  --warn-bg:#FFF8E6; --warn-border:#F0D9A8; --warn-fg:#8A5A00;
  --err-bg:#FEF3F2;  --err-border:#F3C9C5;  --err-fg:#B42318;
  --ok-bg:#F0FDF4;   --ok-border:#BFE6CC;   --ok-fg:#15803D;
  --r-sm:8px; --r-md:10px; --r-lg:14px; --r-pill:999px;
  --shadow-1:0 1px 2px rgba(16,24,22,.05);
  --shadow-2:0 6px 18px rgba(16,24,22,.08);
  --font-sans:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",
              "Microsoft YaHei","Noto Sans CJK SC",sans-serif;
  --font-mono:"SFMono-Regular","JetBrains Mono",Consolas,"Liberation Mono",monospace;
  --w-shell:1020px;
}

/* ---------------- 1. 基座：锁死亮色，清掉框架自带的装饰 ---------------- */
html, body, .stApp{ background:var(--bg-page) !important; }
.stApp{ font-family:var(--font-sans); }
#MainMenu, footer{ visibility:hidden; }
/* header 只做透明化，不隐藏——隐藏会把侧栏收起按钮一起带走 */
header[data-testid="stHeader"]{
  background:transparent;
  box-shadow:none;
  border:none;
}
/* 右上角 Deploy 是开发态工具栏，不该出现在业务界面上 */
[data-testid="stAppDeployButton"]{ display:none !important; }
[data-testid="stToolbarActions"]{ display:none !important; }

/* 侧栏开合按钮：框架默认给白色图标，落在浅色底上等于隐身。
   统一改成主文字色，并给出明确的触控区。 */
[data-testid="stExpandSidebarButton"],
[data-testid="stExpandSidebarButton"] svg,
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarCollapseButton"] button svg{
  color:var(--text-secondary) !important;
  fill:var(--text-secondary) !important;
}
[data-testid="stExpandSidebarButton"]:hover,
[data-testid="stSidebarCollapseButton"] button:hover{
  background:var(--bg-hover) !important;
  color:var(--text-primary) !important;
}
/* 桌面端：收起入口常显（半透明），悬停加实，避免用户找不到 */
@media (min-width:901px){
  [data-testid="stSidebarCollapseButton"]{
    visibility:visible !important;
    opacity:.55;
    transition:opacity .16s ease;
  }
  [data-testid="stSidebar"]:hover [data-testid="stSidebarCollapseButton"],
  [data-testid="stSidebarCollapseButton"]:hover,
  [data-testid="stSidebarCollapseButton"]:focus-within{
    opacity:1;
  }
  [data-testid="stSidebarCollapseButton"] button{
    width:30px;
    height:30px;
    min-height:30px;
    border-radius:8px;
  }
}

/* ---------------- 2. 主内容区：收窄到阅读宽度并居中 ---------------- */
[data-testid="stMainBlockContainer"], .block-container{
  max-width:var(--w-shell);
  padding:28px 32px 140px;
  margin:0 auto;
}

/* ---------------- 3. 侧边栏：白底看板，与主区分层 ---------------- */
[data-testid="stSidebar"]{
  background:var(--bg-sidebar) !important;
  border-right:1px solid var(--line);
}
/* 展开态才加宽：表格 4 列需要 ~304px 内容宽（300px 侧栏扣掉 padding 只剩 244px，
   operator_id 列会被裁掉）。限定 aria-expanded=true，收起时宽度仍交给框架，
   不会出现「收起后残留 340px 空白」的经典事故。 */
[data-testid="stSidebar"][aria-expanded="true"]{
  width:360px !important;
  min-width:360px !important;
}
[data-testid="stSidebar"] > div:first-child{
  padding:20px 16px 28px;
}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{ gap:10px; }
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] [data-testid="stHeading"] h2{
  font-size:13px; line-height:20px; font-weight:600;
  letter-spacing:.01em; color:var(--text-primary);
  margin:2px 0 4px; padding:0;
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
[data-testid="stSidebar"] .stCaption p{
  font-size:12px; line-height:18px; color:var(--text-tertiary);
}

/* ---------------- 4. 行内代码：操作员 ID 用等宽 + 品牌浅底 ---------------- */
code, [data-testid="stCode"]{
  font-family:var(--font-mono);
  font-size:.9em;
  background:var(--brand-100);
  color:var(--brand-700);
  border-radius:6px;
  padding:1px 6px;
  border:none;
}

/* ---------------- 5. 数据表格：白卡 + 细边框 + 圆角 ---------------- */
[data-testid="stDataFrame"]{
  background:var(--bg-card);
  border:1px solid var(--line);
  border-radius:var(--r-md);
  overflow:hidden;
  box-shadow:var(--shadow-1);
}
[data-testid="stDataFrame"] > div{ border-radius:var(--r-md); }
[data-testid="stDataFrame"] [data-testid="stDataFrameResizable"]{ border-radius:var(--r-md); }

/* ---------------- 6. Expander（审计日志）：亮色头部，修掉深色空白块 ---------------- */
[data-testid="stExpander"]{
  background:var(--bg-card);
  border:1px solid var(--line);
  border-radius:var(--r-md);
  box-shadow:var(--shadow-1);
  overflow:hidden;
}
[data-testid="stExpander"] details{ border:none; background:transparent; }
[data-testid="stExpander"] summary{
  background:var(--bg-card);
  padding:10px 12px;
  font-size:13px;
  font-weight:500;
  color:var(--text-primary);
  transition:background-color .15s ease;
}
[data-testid="stExpander"] summary:hover{ background:var(--bg-hover); }
[data-testid="stExpander"] summary p{ font-size:13px; color:var(--text-primary); }
[data-testid="stExpander"] summary svg{ fill:var(--text-tertiary); }
[data-testid="stExpanderDetails"]{ padding:0 12px 12px; background:var(--bg-card); }

/* ---------------- 7. 下拉框：白底 + 边框（治深色控件） ---------------- */
[data-baseweb="select"] > div{
  background:var(--bg-card) !important;
  border:1px solid var(--line-strong) !important;
  border-radius:var(--r-sm) !important;
  min-height:38px;
  box-shadow:none !important;
}
[data-baseweb="select"] > div:hover{ border-color:var(--brand-500) !important; }
[data-baseweb="select"] input,
[data-baseweb="select"] div[data-id]{ color:var(--text-primary) !important; font-size:13px; }
[data-baseweb="select"] svg{ fill:var(--text-tertiary) !important; color:var(--text-tertiary) !important; }
[data-baseweb="popover"] [role="listbox"]{
  background:var(--bg-card) !important;
  border:1px solid var(--line-strong);
  border-radius:var(--r-sm);
  box-shadow:var(--shadow-2);
}
[data-baseweb="popover"] [role="option"]{
  color:var(--text-primary) !important;
  font-size:13px;
}
[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] [aria-selected="true"]{
  background:var(--brand-50) !important;
  color:var(--brand-700) !important;
}

/* ---------------- 8. 按钮分治：次按钮白卡 / 主按钮品牌色 ---------------- */
.stButton > button,
[data-testid="stBaseButton-secondary"],
[data-testid="stDownloadButton"] > button,
button[kind="secondary"]{
  background:var(--bg-card);
  color:var(--text-primary);
  border:1px solid var(--line-strong);
  border-radius:var(--r-md);
  box-shadow:var(--shadow-1);
  font-size:14px;
  line-height:20px;
  font-weight:500;
  min-height:40px;
  padding:8px 14px;
  transition:background-color .15s ease,border-color .15s ease,
             box-shadow .15s ease,transform .15s ease;
}
.stButton > button:hover:not(:disabled),
[data-testid="stBaseButton-secondary"]:hover:not(:disabled),
button[kind="secondary"]:hover:not(:disabled){
  background:var(--brand-50);
  border-color:var(--brand-500);
  color:var(--brand-700);
  box-shadow:var(--shadow-2);
}
[data-testid="stBaseButton-primary"],
button[kind="primary"]{
  background:var(--brand-600);
  color:#FFFFFF;
  border:1px solid var(--brand-600);
  border-radius:var(--r-md);
  box-shadow:var(--shadow-1);
  font-size:14px; font-weight:500; min-height:40px; padding:8px 16px;
}
[data-testid="stBaseButton-primary"]:hover:not(:disabled),
button[kind="primary"]:hover:not(:disabled){
  background:var(--brand-700);
  border-color:var(--brand-700);
  color:#FFFFFF;
}
button:disabled,
[data-testid="stBaseButton-secondary"]:disabled,
[data-testid="stBaseButton-primary"]:disabled{
  background:var(--bg-subtle) !important;
  color:#9AA3A1 !important;
  border-color:var(--line) !important;
  box-shadow:none;
  cursor:not-allowed;
  opacity:1;
}
.stButton > button:focus-visible,
[data-testid="stBaseButton-primary"]:focus-visible,
[data-testid="stBaseButton-secondary"]:focus-visible{
  outline:2px solid var(--brand-500);
  outline-offset:2px;
}

/* ---------------- 9. 快捷动作卡：三列按钮做成等高卡片 ---------------- */
:is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stHorizontalBlock"]{
  gap:12px;
}
:is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"] .stButton > button{
  width:100%;
  height:auto;
  min-height:76px;
  justify-content:flex-start;
  text-align:left;
  white-space:normal;
  line-height:1.55;
  padding:14px 16px;
  border-radius:var(--r-lg);
  border:1px solid var(--line);
  background:var(--bg-card);
  color:var(--text-primary);
  box-shadow:var(--shadow-1);
  font-size:14px;
  font-weight:500;
}
:is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"] .stButton > button:hover:not(:disabled){
  border-color:var(--brand-500);
  background:var(--brand-50);
  color:var(--brand-700);
  box-shadow:var(--shadow-2);
  transform:translateY(-1px);
}

/* ---------------- 10. 标题区：收掉大 emoji，建立层次 ---------------- */
h1, [data-testid="stHeading"] h1{
  font-size:26px;
  line-height:36px;
  font-weight:700;
  letter-spacing:-.01em;
  color:var(--text-primary);
  margin:0 0 2px;
  padding:0;
}
[data-testid="stMainBlockContainer"] > div:first-child [data-testid="stCaptionContainer"] p{
  font-size:14px;
  line-height:22px;
  color:var(--text-tertiary);
}

/* ---------------- 10.5 空态：无消息时的引导卡 ---------------- */
.empty-hint{
  margin:6px 0 0;
  padding:20px 22px;
  border:1px dashed var(--line-strong);
  border-radius:var(--r-lg);
  background:var(--bg-card);
  text-align:center;
}
.empty-hint .empty-hint-title{
  font-size:14px;
  font-weight:600;
  color:var(--text-secondary);
  margin:0 0 4px;
  line-height:20px;
}
.empty-hint .empty-hint-sub{
  font-size:13px;
  color:var(--text-tertiary);
  margin:0;
  line-height:1.6;
}

/* ---------------- 11. 消息气泡：用户浅青 / AI 无底 ---------------- */
[data-testid="stChatMessage"]{
  background:transparent;
  border:none;
  padding:0;
  margin:0 0 18px;
  gap:6px;  /* 头像与气泡间距从 10px 收到 6px */
}
[data-testid="stChatMessageContent"]{
  max-width:760px;
  color:var(--text-primary);
  font-size:15px;
  line-height:1.75;
}
[data-testid="stChatMessageContent"] p,
[data-testid="stChatMessageContent"] li,
[data-testid="stChatMessageContent"] span{
  font-size:15px;
  line-height:1.75;
  color:var(--text-primary);
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){
  flex-direction:row-reverse;
  justify-content:flex-start !important;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"]{
  background:var(--brand-100);
  border-radius:14px 14px 4px 14px;
  padding:10px 14px;
  max-width:640px;
  /* 框架给 content 塞了 margin:0 379px 来居中，导致气泡离头像隔着一大段空白；
     清零 margin 后由 row-reverse + gap 决定位置，气泡才能紧贴头像。 */
  flex:0 1 auto;
  width:fit-content;
  margin:0 !important;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) [data-testid="stChatMessageContent"]{
  padding-left:0;
  /* 同上：框架默认 margin:0 28px，把 AI 正文推开 28px，一并清零 */
  margin:0 !important;
}
/* 头像统一：实心深底 + 白图标。框架默认是 #F1F3F3 浅灰底 + 白图标，
   白图标落在浅灰上几乎不可见，且用户/助手完全同色无法区分。
   这里按角色分色：用户＝品牌青绿，助手＝深墨，图标保持纯白并放大到 20px。 */
[data-testid="stChatMessageAvatarUser"],
[data-testid="stChatMessageAvatarAssistant"],
[data-testid="stMessageAvatar"]{
  flex:0 0 auto;
  width:34px;
  height:34px;
  border-radius:11px;
  display:flex;
  align-items:center;
  justify-content:center;
  color:#FFFFFF !important;
  overflow:hidden;
}
[data-testid="stChatMessageAvatarUser"]{
  background:var(--brand-600);
  box-shadow:0 1px 3px rgba(15,118,110,.35);
}
[data-testid="stChatMessageAvatarAssistant"]{
  background:#1F2A28;
  box-shadow:0 1px 3px rgba(16,24,22,.30);
}
/* Material 图标：白 + 20px，保证小圆内清晰可辨 */
[data-testid="stChatMessageAvatarUser"] [data-testid="stIconMaterial"],
[data-testid="stChatMessageAvatarAssistant"] [data-testid="stIconMaterial"]{
  color:#FFFFFF !important;
  font-size:20px !important;
  line-height:20px !important;
}
[data-testid="stChatMessageAvatarUser"] [data-testid="stIconMaterial"]{ color:#FFFFFF !important; }

/* ---------------- 12. 底部输入条：白卡 + 品牌色发送键 ---------------- */
[data-testid="stBottom"]{
  background:var(--bg-page);
  border:none;
  box-shadow:none;
}
[data-testid="stBottom"] > div,
[data-testid="stBottomBlockContainer"]{
  max-width:var(--w-shell);
  margin:0 auto;
  padding:10px 32px 18px;
}
[data-testid="stChatInput"]{
  background:var(--bg-card) !important;
  border:1px solid var(--line-strong) !important;
  border-radius:var(--r-lg) !important;
  box-shadow:var(--shadow-2);
  padding:6px 6px 6px 8px;
  transition:border-color .15s ease,box-shadow .15s ease;
}
[data-testid="stChatInput"]:focus-within{
  border-color:var(--brand-500) !important;
  box-shadow:0 0 0 3px var(--brand-100),var(--shadow-2);
}
[data-testid="stChatInput"] [data-baseweb="textarea"],
[data-testid="stChatInput"] [data-baseweb="base-input"]{
  background:transparent !important;
  border:none !important;
}
[data-testid="stChatInput"] textarea,
[data-testid="stChatInputTextArea"]{
  background:transparent !important;
  color:var(--text-primary) !important;
  font-size:15px;
  line-height:1.6;
  caret-color:var(--brand-600);
}
[data-testid="stChatInput"] textarea::placeholder{ color:var(--text-tertiary); }
[data-testid="stChatInputSubmitButton"]{
  background:var(--brand-600) !important;
  color:#FFFFFF !important;
  border:none !important;
  border-radius:var(--r-md) !important;
  width:36px !important; height:36px !important;
  min-height:36px !important;
  transition:background-color .15s ease;
}
[data-testid="stChatInputSubmitButton"]:hover{ background:var(--brand-700) !important; }
[data-testid="stChatInputSubmitButton"] svg{ fill:#FFFFFF !important; color:#FFFFFF !important; }
/* 空输入时发送键是 disabled，会被全局 button:disabled 染成灰块；
   这里单独拉回品牌浅色，保持「待输入」的可用暗示 */
[data-testid="stChatInputSubmitButton"]:disabled{
  background:var(--brand-100) !important;
  border:none !important;
  box-shadow:none;
  opacity:1;
}
[data-testid="stChatInputSubmitButton"]:disabled svg{
  fill:var(--brand-500) !important;
  color:var(--brand-500) !important;
}

/* ---------------- 13. 提示条：统一浅底 + 细边框 ---------------- */
[data-testid="stAlert"]{
  border-radius:var(--r-md);
  border:1px solid var(--line);
  background:var(--bg-card);
  padding:12px 14px;
}
[data-testid="stAlert"] p{ font-size:14px; line-height:1.6; }
[data-testid="stAlertContentInfo"]{
  background:var(--brand-50); border-color:var(--brand-100); color:var(--brand-700);
}
[data-testid="stAlertContentWarning"]{
  background:var(--warn-bg); border-color:var(--warn-border); color:var(--warn-fg);
}
[data-testid="stAlertContentError"]{
  background:var(--err-bg); border-color:var(--err-border); color:var(--err-fg);
}
[data-testid="stAlertContentSuccess"]{
  background:var(--ok-bg); border-color:var(--ok-border); color:var(--ok-fg);
}
[data-testid="stAlertContentInfo"] p,
[data-testid="stAlertContentWarning"] p,
[data-testid="stAlertContentError"] p,
[data-testid="stAlertContentSuccess"] p{ color:inherit; }

/* ---------------- 14. 加载 / 分隔 / 滚动条 ---------------- */
[data-testid="stSpinner"] i{
  border-top-color:var(--brand-600) !important;
}
[data-testid="stSpinner"] p,
.stSpinner p{ color:var(--text-secondary); font-size:14px; }
[data-testid="stDivider"], hr{
  border-color:var(--line) !important;
  margin:20px 0;
}
::-webkit-scrollbar{ width:10px; height:10px; }
::-webkit-scrollbar-thumb{
  background:var(--line-strong);
  border-radius:var(--r-pill);
  border:2px solid var(--bg-page);
}
::-webkit-scrollbar-thumb:hover{ background:#B9C4C1; }
::-webkit-scrollbar-track{ background:transparent; }

/* ---------------- 15. 响应式：窄屏卡片竖排、边距收紧 ---------------- */
@media (max-width:900px){
  :root{ --w-shell:100%; }
  /* 移动端侧栏是浮层，360px 会几乎占满屏，改成跟视口走 */
  [data-testid="stSidebar"][aria-expanded="true"]{
    width:min(86vw,340px) !important;
    min-width:0 !important;
  }
  /* 手机端展开入口做成右下角浮动按钮（FAB）。
     原因：header 是浮层、内容顶部又被框架锁死在 y=18，
     按钮留在左上角必然压住标题，横向让位也会被框架吸收。
     挪到右下角既不遮文字，又比小箭头更显眼。 */
  [data-testid="stExpandSidebarButton"]{
    position:fixed !important;
    left:auto !important;
    top:auto !important;
    right:12px !important;
    bottom:104px !important;
    z-index:60 !important;
    width:46px !important;
    height:46px !important;
    min-height:46px !important;
    border-radius:13px !important;
    background:var(--brand-600) !important;
    border:none !important;
    box-shadow:0 6px 18px rgba(15,118,110,.30);
  }
  [data-testid="stExpandSidebarButton"] svg{
    fill:#FFFFFF !important;
    color:#FFFFFF !important;
    width:20px !important;
    height:20px !important;
  }
  [data-testid="stMainBlockContainer"], .block-container{
    padding:20px 16px 132px;
  }
  [data-testid="stBottom"] > div,
  [data-testid="stBottomBlockContainer"]{
    padding:8px 16px 14px;
  }
  :is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stHorizontalBlock"]{
    flex-direction:column;
  }
  :is([data-testid="stMain"],[data-testid="stMainBlockContainer"]) [data-testid="stColumn"]{
    width:100% !important;
    flex:0 0 auto !important;
  }
  h1, [data-testid="stHeading"] h1{
    font-size:22px;
    line-height:30px;
  }
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"]{
    max-width:88%;
  }
}
"""

st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

st.title("企业级智能售后排障与工单系统")
st.caption("RAG 知识问答 · 工具调用 · 二次确认 · 全链路审计")

# ---------------- 初始化状态 ----------------
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_action" not in st.session_state:
    st.session_state.pending_action = None
if "operator_id" not in st.session_state:
    # 会话级操作员身份：工单归属由它决定，模型无法伪造
    st.session_state.operator_id = f"OP-{uuid.uuid4().hex[:6].upper()}"

# ---------------- 侧边栏：工单数据看板 ----------------
with st.sidebar:
    st.caption(f"当前操作员：`{st.session_state.operator_id}`")
    st.header("实时工单看板")
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT id, equipment_model, status, operator_id FROM tickets ORDER BY created_at DESC", conn)
    conn.close()

    if not df.empty:
        # 侧栏内容区约 326px，放不下 12 字符的完整 operator_id（OP-API-SMOKE）。
        # 看板只显示去掉 OP- 前缀的短 ID（API-SMOKE 9 字符），完整值在下方审计日志里。
        df_show = df.copy()
        df_show["operator_id"] = (
            df_show["operator_id"].astype(str).str.replace("^OP-", "", regex=True)
        )
        st.dataframe(
            df_show,
            hide_index=True,
            use_container_width=True,
            column_config={
                "id": st.column_config.TextColumn("工单号", width=82),
                "equipment_model": st.column_config.TextColumn("型号", width=88),
                "status": st.column_config.TextColumn("状态", width=62),
                "operator_id": st.column_config.TextColumn("操作员", width=88),
            },
        )

        # 审计日志：append-only，谁在什么时候改了什么
        with st.expander("工单审计日志"):
            pick = st.selectbox("选择工单", df["id"].tolist())
            events = list_events(pick, limit=10)
            if events:
                # 侧栏只有 ~308px：只留审计四个关键列，其余（operator_id/confirm_id/detail）
                # 放到工单详情里看，避免 7 列挤成不可读
                ev = pd.DataFrame(events)
                keep = [c for c in ["event_type", "from_status", "to_status", "created_at"] if c in ev.columns]
                st.dataframe(
                    ev[keep],
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "event_type": st.column_config.TextColumn("事件", width=82),
                        "from_status": st.column_config.TextColumn("原状态", width=66),
                        "to_status": st.column_config.TextColumn("新状态", width=66),
                        "created_at": st.column_config.TextColumn("时间", width=108),
                    },
                )
            else:
                st.info("该工单暂无事件记录。")
    else:
        st.info("暂无工单。")

    if st.button("清空会话记录", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pending_action = None
        st.rerun()

# ---------------- 主聊天界面 ----------------
st.markdown("**你可以试试对 Agent 说：**")
c1, c2, c3 = st.columns(3)
if c1.button("📝 报修：3号注塑机漏油", use_container_width=True):
    st.session_state.messages.append({"role": "user", "content": "帮我建个单，3号注塑机漏油了，初步建议停机检查密封圈。"})
    st.rerun()
if c2.button("🔍 查手册：E1003 怎么处理", use_container_width=True):
    st.session_state.messages.append({"role": "user", "content": "E1003 液压油泄漏怎么处理？"})
    st.rerun()
if c3.button("🚨 改单：把工单标记为已解决", use_container_width=True):
    st.session_state.messages.append({"role": "user", "content": "修好了，把 TK-E7185A 标记为已解决。"})
    st.rerun()

st.divider()

if not st.session_state.messages:
    st.markdown(
        '<div class="empty-hint">'
        '<p class="empty-hint-title">开始一次售后协作</p>'
        '<p class="empty-hint-sub">左侧可查看实时工单与审计日志；在下方描述问题，或点上方快捷指令。</p>'
        '</div>',
        unsafe_allow_html=True,
    )

# 渲染历史聊天记录
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# 聊天输入框
if prompt := st.chat_input("请输入你的指令..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    st.rerun()  # 刷新页面以显示上面的用户消息

# 处理最后一条用户消息（如果还没被 Agent 回答）
if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
    user_input = st.session_state.messages[-1]["content"]

    with st.chat_message("assistant"):
        with st.spinner("Agent 正在思考..."):
            # 截取最近几轮对话作为上下文
            history_for_api = st.session_state.messages[-5:-1]

            result = run_agent(
                user_input,
                history_for_api,
                operator_id=st.session_state.operator_id,
                session_id=st.session_state.operator_id,
            )

            if result["type"] == "answer":
                st.markdown(result["content"])
                st.session_state.messages.append({"role": "assistant", "content": result["content"]})
                st.rerun()

            elif result["type"] == "degraded":
                # 主备模型都不可用时的末级降级：确定性话术，不编造
                st.error(result["content"])
                st.session_state.messages.append({"role": "assistant", "content": result["content"]})
                st.rerun()

            elif result["type"] == "confirm_needed":
                # 🌟 展示高危操作的二次确认 UI
                st.warning(result["msg"])
                st.session_state.pending_action = result

# ================= 渲染并处理高危操作的确认 =================
if st.session_state.pending_action:
    action = st.session_state.pending_action
    st.info(f"确认单号：`{action['confirm_id'][:8]}…`（10 分钟内有效，过期需重新发起）")
    col1, col2 = st.columns([1, 4])

    if col1.button("✅ 确认执行", type="primary"):
        from agent_core import execute_confirmed
        # 只有用户亲自点了按钮，才真正走「重新业务校验 → 幂等 → 写库 → 审计」
        res = execute_confirmed(action["confirm_id"], st.session_state.operator_id)
        st.session_state.messages.append(
            {"role": "assistant", "content": ("操作已执行：" if res["ok"] else "操作未执行：") + res["msg"]})
        st.session_state.pending_action = None
        st.rerun()

    if col2.button("❌ 取消操作"):
        from agent_core import cancel_confirmed
        res = cancel_confirmed(action["confirm_id"])
        st.session_state.messages.append({"role": "assistant", "content": res["msg"]})
        st.session_state.pending_action = None
        st.rerun()
