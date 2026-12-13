"""企业级 AI 助手 —— Streamlit 单页应用（本地知识库 · 向量 + BM25 混合检索）。

项目：13-enterprise-rag-doc
运行：streamlit run web_ui.py
依赖：ui_theme.py（同目录，主题层）+ .streamlit/config.toml（锁死亮色基座）
      后两者缺任何一个，界面都会退回 Streamlit 默认样式或暗色基线。

能力与旧版一一对应：
    · 多文件上传（PDF / TXT / DOCX）→ 解析 → 切分 → 向量化 → FAISS + BM25
    · DeepSeek 流式对话（SSE，data: 前缀）
    · 有资料时严格依据资料作答；无资料时走通用聊天并显式标注
    · 每轮可展开查看本次召回原文

区域约定（上到下）：
    品牌头（64px，不 sticky、无边界）→ 常驻状态条（36px，sticky）→ 空态 / 消息流
    → 本轮动作插槽（有内容才占位）→ 输入条。

常驻状态条（chip）说"知识库长期态"：未上传 / 待建索引 / 建立索引中 / 就绪 / 索引失败。
插槽说"本轮发生了什么"：检索中 / 生成回答 / 超时 / 额度 / 密钥 / 建库失败。
两者禁止说同一句话。
"""

from __future__ import annotations

import inspect
import io
import json
import os
import re
from html import escape
from typing import Iterator

import requests
import streamlit as st
from dotenv import load_dotenv

import ui_theme

load_dotenv()

# ---------------------------------------------------------------- 页面基座
st.set_page_config(
    page_title="企业级 AI 助手",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------- 状态初始化
def init_state() -> None:
    """只补缺失的键，绝不 clear()——clear() 会连对话一起清掉且清不掉 cache_resource。

    必须先于 ui_theme.inject() 调用：inject 要读 nav_open 决定注入哪套抽屉样式。
    """
    fresh = {
        "messages": [],
        "pending_prompt": None,
        "kb_sig": None,
        "vectorstore": None,
        "bm25": None,
        "chunks": [],
        "kb_status": "idle",  # idle | building | ready | failed
        "kb_error": "",
        "pending_clear_confirm": False,
        "last_transcript_backup": [],
        "flash_cleared": False,
        "turn_msg": "",
        "turn_tone": "idle",
        "uploader_epoch": 0,
        "nav_open": False,
        "pc_nav": True,
    }
    for key, value in fresh.items():
        st.session_state.setdefault(key, value)


init_state()


# ---------------------------------------------------------------- 主题注入（带版本兼容）
def _theme_params() -> set:
    """ui_theme.inject 支持哪些参数，用来判断主题层版本。"""
    try:
        return set(inspect.signature(ui_theme.inject).parameters)
    except (TypeError, ValueError):
        return set()


THEME_PARAMS = _theme_params()
HAS_DRAWER = "nav_open" in THEME_PARAMS  # 移动端抽屉样式
HAS_PC_NAV = "pc_nav" in THEME_PARAMS  # 桌面端自建开合


def _inject_theme() -> None:
    kwargs = {}
    if HAS_DRAWER:
        kwargs["nav_open"] = st.session_state.nav_open
    if HAS_PC_NAV:
        kwargs["pc_nav"] = st.session_state.pc_nav
    ui_theme.inject(**kwargs)


# 第一步：注入主题（config.toml 只负责亮色基座，中文栈与组件细节全部在这里）
_inject_theme()

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"

SYSTEM_RAG = "请严格根据以下资料回答。如果资料中没有，请直接回答'资料未提及'，绝不编造。"
SYSTEM_GENERAL = "你是一名严谨的企业内部助手。回答简洁、分点、可执行；不确定时明确说明不知道，不要编造。"

# 常驻状态条文案（知识库长期态）
CHIP_NO_DOCS = "未上传文档"
CHIP_PENDING = "待建索引 · {n} 个文档"
CHIP_PARSING = "建立索引中"
CHIP_READY = "就绪 · {n} 个片段"
CHIP_FAILED = "索引失败"

# 本轮插槽文案（本轮发生了什么，逐字口径见体验规范 §3/§4）
SLOT_RETRIEVING = "正在检索…"
SLOT_GENERATING = "正在生成回答"
SLOT_BUILD_FAILED = "建库失败，请检查文件后重试"
SLOT_CLEARED = "对话已清空，可恢复"

# 调用失败只允许这 4 条固定文案
ERROR_TIMEOUT = "请求超时，请重试"
ERROR_AUTH = "密钥无效，请联系管理员"
ERROR_QUOTA = "调用额度不足，请稍后再试"
ERROR_GENERIC = "调用失败，请稍后重试"

SUGGESTIONS = ("年假怎么申请与审批", "报销单需要哪些材料", "产品保修期是多久")

BADGE_HTML = '<span class="kb-badge">通用回答 · 未依据文档</span>'
NOTE_INCOMPLETE = '<span class="kb-note">回答可能不完整</span>'

BRAND_HTML = (
    '<div class="sb-brand">'
    '<span class="sb-brand-mark">AI</span>'
    '<span class="sb-brand-text">'
    '<span class="sb-brand-name">企业级 AI 助手</span>'
    '<span class="sb-brand-sub">本地知识库 · 混合检索</span>'
    "</span></div>"
)

EMPTY_HTML = (
    '<div class="empty-card">'
    '<div class="empty-icon">◆</div>'
    '<div class="empty-copy">'
    '<div class="empty-title">从你的文档里找答案</div>'
    '<div class="empty-desc">上传企业文档并建立索引，回答将紧贴原文；'
    "未上传时提供通用回答，并明确标注未依据文档。</div>"
    "</div></div>"
)


class ApiError(RuntimeError):
    """模型接口返回非 200。只携带状态码，不携带原始报文。"""

    def __init__(self, status: int) -> None:
        super().__init__(f"http {status}")
        self.status = status


# ---------------------------------------------------------------- 状态初始化
# （定义已上移到 set_page_config 之后：inject 依赖 nav_open，必须更早就位）


# ---------------------------------------------------------------- 文档解析与建库
_WS_RE = re.compile(r"[ \t\u3000]+")
_BLANK_RE = re.compile(r"\n{3,}")


def _clean(text: str) -> str:
    text = text.replace("\x00", "")
    text = _WS_RE.sub(" ", text)
    text = _BLANK_RE.sub("\n\n", text)
    return text.strip()


def _extract(name: str, blob: bytes) -> str:
    lower = name.lower()
    if lower.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(blob))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if lower.endswith(".docx"):
        from docx import Document

        document = Document(io.BytesIO(blob))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
    return blob.decode("utf-8", errors="ignore")


def _split(texts: list[str]) -> list[str]:
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(chunk_size=300, chunk_overlap=50)
    chunks: list[str] = []
    for text in texts:
        chunks.extend(splitter.split_text(text))
    return [chunk for chunk in (c.strip() for c in chunks) if chunk]


@st.cache_resource(show_spinner=False)
def _jieba():
    import jieba

    jieba.setLogLevel(60)
    return jieba


def _tokenize(text: str) -> list[str]:
    return [token for token in _jieba().lcut(text) if token.strip()]


@st.cache_resource(show_spinner=False)
def build_index(sig: tuple, files_data: tuple):
    """以文件签名做 cache key：签名变即视为未建库，天然失效、不会与新文件串味。

    只有 cache miss 时才会渲染 st.status（命中缓存时秒回，不闪进度条）。
    """
    # 重依赖延迟到此函数内导入：首屏不为建库付出启动时间，且进度条能先出现。
    with st.status("正在解析文档…", expanded=True) as box:
        from langchain_community.embeddings import FastEmbedEmbeddings
        from langchain_community.vectorstores import FAISS
        from rank_bm25 import BM25Okapi

        texts = [_clean(_extract(name, blob)) for name, blob in files_data]
        texts = [text for text in texts if text]
        if not texts:
            box.update(label="索引建立失败", state="error", expanded=False)
            return [], None, None

        box.update(label="正在切分与向量化…", expanded=True)
        chunks = _split(texts)
        if not chunks:
            box.update(label="索引建立失败", state="error", expanded=False)
            return [], None, None

        embeddings = FastEmbedEmbeddings()
        vectorstore = FAISS.from_texts(chunks, embeddings)

        tokenized = [_tokenize(chunk) for chunk in chunks]
        bm25 = BM25Okapi(tokenized)

        box.update(label="知识库已就绪", state="complete", expanded=False)

    return chunks, vectorstore, bm25


def hybrid_retrieve(query: str, vectorstore, bm25, chunks: list[str], k: int = 2):
    """向量 top-k + BM25 top-k，dict.fromkeys 去重合并。返回 (context, 命中数)。"""
    merged: list[str] = []

    try:
        docs = vectorstore.similarity_search(query, k=k)
        merged.extend(doc.page_content for doc in docs)
    except Exception:
        pass

    try:
        tokens = _tokenize(query)
        if tokens:
            scores = bm25.get_scores(tokens)
            order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
            merged.extend(chunks[i] for i in order if 0 <= i < len(chunks))
    except Exception:
        pass

    merged = list(dict.fromkeys(item for item in merged if item and item.strip()))
    return "\n---\n".join(merged), len(merged)


# ---------------------------------------------------------------- 模型调用
def api_key() -> str:
    key = os.getenv("DEEPSEEK_API_KEY")
    if key:
        return key
    try:
        return str(st.secrets["DEEPSEEK_API_KEY"] or "")
    except Exception:
        return ""


def system_prompt(context: str) -> str:
    if context.strip():
        return f"{SYSTEM_RAG}\n\n【资料】\n{context}"
    return SYSTEM_GENERAL


def stream_answer(api_messages: list[dict], key: str) -> Iterator[str]:
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    payload = {"model": DEEPSEEK_MODEL, "messages": api_messages, "stream": True}

    response = requests.post(
        DEEPSEEK_URL, headers=headers, json=payload, stream=True, timeout=(10, 120)
    )
    if response.status_code != 200:
        raise ApiError(response.status_code)

    for raw in response.iter_lines():
        if not raw:
            continue
        line = raw.decode("utf-8", errors="ignore").strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            payload_obj = json.loads(data)
        except json.JSONDecodeError:
            continue
        choices = payload_obj.get("choices") or []
        if not choices:
            continue
        piece = (choices[0].get("delta") or {}).get("content")
        if piece:
            yield piece


def map_error(exc: BaseException) -> str:
    """任何异常都只映射为 4 条固定文案之一，原始信息绝不展示给用户。"""
    if isinstance(exc, ApiError):
        if exc.status == 401:
            return ERROR_AUTH
        if exc.status == 429:
            return ERROR_QUOTA
        return ERROR_GENERIC
    if isinstance(exc, (requests.exceptions.Timeout, requests.exceptions.ConnectionError)):
        return ERROR_TIMEOUT
    return ERROR_GENERIC


# ---------------------------------------------------------------- 渲染小件
def render_chip(slot, file_count: int) -> None:
    """常驻状态条：只说知识库长期态，绝不说本轮进行中/失败。"""
    status = st.session_state.kb_status
    if status == "ready":
        tone, text = "ready", CHIP_READY.format(n=len(st.session_state.chunks))
    elif status == "building":
        tone, text = "parsing", CHIP_PARSING
    elif status == "failed":
        tone, text = "failed", CHIP_FAILED
    elif file_count:
        tone, text = "idle", CHIP_PENDING.format(n=file_count)
    else:
        tone, text = "idle", CHIP_NO_DOCS
    slot.markdown(
        f'<div class="kb-chip-row"><span class="kb-chip {tone}">'
        f'<span class="kb-chip-dot"></span>{text}</span></div>',
        unsafe_allow_html=True,
    )


def set_turn(text: str, tone: str) -> None:
    st.session_state.turn_msg = text
    st.session_state.turn_tone = tone


def render_slot(slot) -> None:
    """本轮动作插槽：有内容才占位，无内容整行塌陷（不硬撑 40px）。"""
    text = st.session_state.turn_msg
    if not text:
        slot.markdown("")
        return
    tone = st.session_state.turn_tone or "idle"
    role = ' role="alert"' if tone == "error" else ""
    slot.markdown(
        f'<div class="kb-slot"><span class="kb-slot-msg {tone}"{role}>'
        f"{escape(text)}</span></div>",
        unsafe_allow_html=True,
    )


def render_session_count(slot) -> None:
    slot.caption(f"本轮 {len(st.session_state.messages)} 条消息")


def render_context(context: str, hits: int) -> None:
    """一个入口两用：命中数写进触发头，展开即看原文。hits==0 时调用方不渲染。"""
    with st.expander(f"依据 {hits} 段原文"):
        for segment in context.split("\n---\n"):
            st.markdown(
                f'<div class="kb-snip">{escape(segment)}</div>', unsafe_allow_html=True
            )


def placeholder_for(status: str, has_files: bool) -> str:
    if status == "building":
        return "正在建立索引，请稍候"
    if not has_files:
        return "直接提问，将不引用文档"
    if status != "ready":
        return "提问后将自动解析文档"
    return "就你的文档提问"


def draw_chat_input(placeholder: str, disabled: bool):
    """disabled 参数在旧版不存在，降级为不传该参数。"""
    try:
        return st.chat_input(placeholder, disabled=disabled)
    except TypeError:
        return st.chat_input(placeholder)


# ---------------------------------------------------------------- 启动（状态已在页面基座处初始化）
# 上一次运行被打断（例如流式输出途中又点了一次问题）会留下半截状态：
# 插槽停在「正在生成回答」、messages 末尾是一条没有回答的用户消息。
# 每次跑开头先把「进行中」的临时状态清掉，否则它会一直粘在页面上。
if st.session_state.turn_tone == "active":
    set_turn("", "idle")
# ================================================================ 移动端自建菜单开关 + 遮罩
# 只有主题层支持抽屉时才渲染开关；旧版 ui_theme 下不显示一个点了没反应的按钮，
# 此时移动端仍可走 Streamlit 自带的折叠入口。
if HAS_DRAWER:
    with st.container(key="nav_toggle_wrap"):
        if st.button("关闭菜单" if st.session_state.nav_open else "打开菜单", key="nav_toggle"):
            st.session_state.nav_open = not st.session_state.nav_open
            st.rerun()

    if st.session_state.nav_open:
        with st.container(key="nav_backdrop"):
            if st.button("关闭菜单", key="nav_backdrop_btn"):
                st.session_state.nav_open = False
                st.rerun()

# 桌面端自建开合：Streamlit 1.6x 收起侧栏后不渲染任何展开入口，只能自己接管。
# 收起按钮放在侧栏顶部（普通流内元素，避免浮层被侧栏抢点击）；
# 展开按钮只在收起态渲染，浮在左上角，此时侧栏宽度为 0，不存在遮挡。
if HAS_PC_NAV and not st.session_state.pc_nav:
    with st.container(key="pc_nav_expand"):
        if st.button("展开功能列表", key="pc_nav_expand_btn"):
            st.session_state.pc_nav = True
            st.rerun()

# ================================================================ 侧边栏
with st.sidebar:
    if HAS_PC_NAV:
        with st.container(key="pc_nav_collapse"):
            if st.button("收起功能列表", key="pc_nav_collapse_btn"):
                st.session_state.pc_nav = False
                st.rerun()

    st.markdown(BRAND_HTML, unsafe_allow_html=True)
    st.markdown('<div class="sb-label">知识库</div>', unsafe_allow_html=True)

    uploaded = st.file_uploader(
        "上传企业文档",
        type=["pdf", "txt", "docx"],
        accept_multiple_files=True,
        help="支持 PDF、TXT、DOCX，可多选",
        key=f"uploader_{st.session_state.uploader_epoch}",
    )
    uploaded = list(uploaded or [])
    file_count = len(uploaded)
    sig = tuple(sorted((f.name, f.size) for f in uploaded))

    # 签名变化 → 退回「待建索引」；只删知识库相关键，不碰对话
    if sig != st.session_state.kb_sig:
        st.session_state.kb_sig = sig
        st.session_state.kb_status = "idle"
        st.session_state.vectorstore = None
        st.session_state.bm25 = None
        st.session_state.chunks = []

    st.caption(f"已选 {file_count} 个文件" if file_count else "尚未上传文档")

    # 恒可用：复位成空知识库，保留对话（文件仍在用户设备，可重选，故不二次确认）
    if st.button("新建知识库", use_container_width=True, help="清空已选文件与索引，对话保留"):
        st.session_state.kb_sig = None
        st.session_state.vectorstore = None
        st.session_state.bm25 = None
        st.session_state.chunks = []
        st.session_state.kb_status = "idle"
        st.session_state.kb_error = ""
        set_turn("", "idle")
        build_index.clear()
        st.session_state.uploader_epoch += 1
        st.rerun()

    build_clicked = st.button(
        "添加全部文件",
        type="primary",
        use_container_width=True,
        disabled=(not file_count) or st.session_state.kb_status == "building",
        help="解析全部已选文件并建立索引",
    )
    if not file_count:
        st.caption("先上传文档，再点此建库")
    elif st.session_state.kb_status == "building":
        st.caption("正在建立索引…")

    st.markdown('<div class="sb-div"></div>', unsafe_allow_html=True)

    st.markdown('<div class="sb-label">会话</div>', unsafe_allow_html=True)
    session_count_slot = st.empty()
    render_session_count(session_count_slot)

    if st.button("开始新对话", use_container_width=True):  # 恒可用：空对话点它也无副作用
        st.session_state.last_transcript_backup = list(st.session_state.messages)
        st.session_state.messages = []
        st.session_state.pending_clear_confirm = False
        st.session_state.flash_cleared = True
        set_turn(SLOT_CLEARED, "done")
        st.rerun()

    if st.button(
        "清空当前对话",
        use_container_width=True,
        disabled=not st.session_state.messages,
    ):
        st.session_state.pending_clear_confirm = True
        st.rerun()
    if not st.session_state.messages:
        st.caption("暂无对话可清空")

    if st.session_state.pending_clear_confirm:
        st.caption(f"确认清空 {len(st.session_state.messages)} 条消息？")
        confirm_col, cancel_col = st.columns(2)
        if confirm_col.button("确认清空", type="primary", use_container_width=True):
            st.session_state.last_transcript_backup = list(st.session_state.messages)
            st.session_state.messages = []
            st.session_state.pending_clear_confirm = False
            st.session_state.flash_cleared = True
            set_turn(SLOT_CLEARED, "done")
            st.rerun()
        if cancel_col.button("取消", use_container_width=True):
            st.session_state.pending_clear_confirm = False
            st.rerun()

    # 撤销入口：无损动作，放侧栏、远离输入条
    if st.session_state.flash_cleared and st.session_state.last_transcript_backup:
        if st.button("恢复", use_container_width=True):
            st.session_state.messages = list(st.session_state.last_transcript_backup)
            st.session_state.last_transcript_backup = []
            st.session_state.flash_cleared = False
            set_turn("", "idle")
            st.rerun()

    st.markdown(
        '<div class="sb-foot"><p>模型 DeepSeek · 检索 向量 + BM25</p></div>',
        unsafe_allow_html=True,
    )

# ================================================================ 状态迁移（必须在输入条之前）
if build_clicked and file_count:
    st.session_state.kb_status = "building"

# ================================================================ 品牌头（64px，不 sticky、无边界、不承载状态）
st.title("企业级 AI 助手")
st.caption("上传企业文档，依据原文回答")

# ================================================================ 常驻状态条（36px，独占一行）
chip_slot = st.empty()
render_chip(chip_slot, file_count)

# ================================================================ 先消费 pending 队列
# 参考卡 / 「重新回答」都只是把文案写进 pending_prompt，这里统一落成用户消息。
# 顺序很关键：必须排在空态渲染之前。否则卡片和「开始生成」会出现在同一次运行里，
# 用户能对着正在生成的页面再点一次，第二个 rerun 会把流式请求掐断（线上"卡住"的成因）。
_early = st.session_state.pending_prompt
if _early:
    st.session_state.pending_prompt = None
    st.session_state.messages.append({"role": "user", "content": _early})

# ================================================================ 空态（只在 0 条消息时整体渲染）
if not st.session_state.messages:
    st.markdown(EMPTY_HTML, unsafe_allow_html=True)
    st.markdown('<div class="group-label">你可能想问</div>', unsafe_allow_html=True)
    suggestion_cols = st.columns(3)
    for col, question in zip(suggestion_cols, SUGGESTIONS):
        with col:
            if st.button(question, key=f"suggestion_{question}", use_container_width=True):
                st.session_state.pending_prompt = question
                st.rerun()

# ================================================================ 消息流（只读，无提示条）
for message in st.session_state.messages:
    role = message.get("role", "assistant")
    with st.chat_message(role):
        if role == "assistant" and message.get("general"):
            st.markdown(BADGE_HTML, unsafe_allow_html=True)
        st.markdown(message.get("content", ""))
        if role == "assistant":
            if message.get("incomplete"):
                st.markdown(NOTE_INCOMPLETE, unsafe_allow_html=True)
            if message.get("context"):
                render_context(message["context"], message.get("hits", 0))

# ================================================================ 上一轮没答完 → 给点击重试
# 复现路径：连点两次参考问题 → 第二个 rerun 掐断正在流的请求 → 用户消息留在列表里、
# 回答没写进去，页面看起来"卡住"。这里补一个显式入口，把这条消息弹回来重跑，
# 走的是和打字完全相同的下游链路，不会重复插入用户气泡。
_last_is_user = bool(st.session_state.messages) and st.session_state.messages[-1].get("role") == "user"
# 本次运行正在回答时（_early 非空）不要提示"未完成"——那条用户消息就是本轮刚落下的
if _last_is_user and not _early:
    st.markdown('<div class="kb-hint">上次回答未完成</div>', unsafe_allow_html=True)
    if st.button("重新回答", key="retry_last_turn"):
        _text = st.session_state.messages.pop()["content"]
        st.session_state.pending_prompt = _text
        set_turn("", "idle")
        st.rerun()

# ================================================================ 本轮动作插槽（输入条上方）
turn_slot = st.empty()
render_slot(turn_slot)

# ================================================================ 输入区
typed = draw_chat_input(
    placeholder_for(st.session_state.kb_status, bool(file_count)),
    disabled=st.session_state.kb_status == "building",
)
if typed:
    st.session_state.pending_prompt = None
prompt = typed or _early

# ================================================================ 本轮处理
if prompt and file_count and st.session_state.kb_status == "idle":
    st.session_state.kb_status = "building"
    render_chip(chip_slot, file_count)
should_build = bool(file_count) and st.session_state.kb_status == "building"

if prompt:
    st.session_state.pending_clear_confirm = False
    st.session_state.flash_cleared = False
    st.session_state.last_transcript_backup = []
    # 手打进来的消息在这里追加；参考卡/重试已在空态之前追加过，不重复插气泡
    if not _early:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
    render_session_count(session_count_slot)
    set_turn("", "idle")
    render_slot(turn_slot)

if should_build:
    st.session_state.kb_error = ""
    files_data = tuple((f.name, f.getvalue()) for f in uploaded)
    try:
        built = build_index(sig, files_data)
    except Exception as exc:  # 解析库异常，同样不外抛原文
        built = None
        st.session_state.kb_error = type(exc).__name__

    if built and built[0]:
        st.session_state.chunks = built[0]
        st.session_state.vectorstore = built[1]
        st.session_state.bm25 = built[2]
        st.session_state.kb_status = "ready"
    else:
        st.session_state.chunks = []
        st.session_state.vectorstore = None
        st.session_state.bm25 = None
        st.session_state.kb_status = "failed"
        st.session_state.kb_error = st.session_state.kb_error or "EmptyIndex"

    render_chip(chip_slot, file_count)
    if st.session_state.kb_status == "failed":
        set_turn(SLOT_BUILD_FAILED, "error")
        render_slot(turn_slot)
        with st.expander("技术细节"):
            st.caption(st.session_state.kb_error)

if prompt:
    set_turn(SLOT_RETRIEVING, "active")
    render_slot(turn_slot)

    context, hits = "", 0
    if (
        st.session_state.vectorstore is not None
        and st.session_state.bm25 is not None
        and st.session_state.chunks
    ):
        context, hits = hybrid_retrieve(
            prompt,
            st.session_state.vectorstore,
            st.session_state.bm25,
            st.session_state.chunks,
        )
    general = hits == 0 or not context.strip()

    key = api_key()
    if not key:
        set_turn(ERROR_AUTH, "error")
        render_slot(turn_slot)
        with st.expander("技术细节"):
            st.caption("MissingApiKey")
    else:
        history = st.session_state.messages[-4:]
        api_messages = [{"role": "system", "content": system_prompt(context)}]
        api_messages.extend(
            {"role": item["role"], "content": item["content"]} for item in history
        )

        answer = ""
        failure = ""
        failure_type = ""
        buffer: list[str] = []

        def _generator() -> Iterator[str]:
            for piece in stream_answer(api_messages, key):
                buffer.append(piece)
                yield piece

        set_turn(SLOT_GENERATING, "active")
        render_slot(turn_slot)
        with st.chat_message("assistant"):
            if general:
                st.markdown(BADGE_HTML, unsafe_allow_html=True)
            try:
                answer = st.write_stream(_generator()) or ""
            except Exception as exc:
                failure = map_error(exc)
                failure_type = type(exc).__name__
                answer = "".join(buffer)
            if failure == ERROR_TIMEOUT and answer.strip():
                st.markdown(NOTE_INCOMPLETE, unsafe_allow_html=True)
            if not general and context.strip():
                render_context(context, hits)

        if failure:
            # 超时保留已流式片段；其余失败不写入 assistant 消息，用户提问保留
            set_turn(failure, "error")
            render_slot(turn_slot)
            with st.expander("技术细节"):
                st.caption(failure_type)
            if failure == ERROR_TIMEOUT and answer.strip():
                record = {"role": "assistant", "content": answer, "incomplete": True}
                if general:
                    record["general"] = True
                else:
                    record["context"] = context
                    record["hits"] = hits
                st.session_state.messages.append(record)
                render_session_count(session_count_slot)
        elif answer.strip():
            record = {"role": "assistant", "content": answer}
            if general:
                record["general"] = True
            else:
                record["context"] = context
                record["hits"] = hits
            st.session_state.messages.append(record)
            render_session_count(session_count_slot)
            set_turn("", "idle")
            render_slot(turn_slot)
