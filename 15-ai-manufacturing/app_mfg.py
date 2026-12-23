import json
import os
import shutil
import sqlite3
import tempfile

import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

from rag_core import build_context, get_index

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
API_URL = "https://api.deepseek.com/chat/completions"
TIMEOUT = 30


def _resolve_db_path() -> str:
    """云端 /mount/src 只读：项目目录不可写时退到临时目录，并带上仓库自带的演示数据。"""
    local = os.path.join(BASE_DIR, "maintenance_tickets.db")
    try:
        probe = os.path.join(BASE_DIR, ".db_write_probe")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return local
    except OSError:
        tmp = os.path.join(tempfile.gettempdir(), "maintenance_tickets.db")
        if not os.path.exists(tmp) and os.path.exists(local):
            shutil.copyfile(local, tmp)
        return tmp


DB_PATH = _resolve_db_path()

# Key 来源：本地 .env → 系统环境变量 → Streamlit Cloud Secrets
load_dotenv(os.path.join(BASE_DIR, "..", ".env"))
API_KEY = os.getenv("DEEPSEEK_API_KEY")
if not API_KEY:
    try:
        API_KEY = st.secrets.get("DEEPSEEK_API_KEY")
    except Exception:
        API_KEY = None

st.set_page_config(page_title="工业售后智能调度", page_icon="🏭", layout="wide")
st.title("🏭 智能制造售后排障与工单系统")

# ---------------- 数据库初始化 ----------------
conn = sqlite3.connect(DB_PATH)
conn.execute('''
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_model TEXT, error_code TEXT, issue_desc TEXT, solution TEXT,
    urgency TEXT, status TEXT DEFAULT '待处理', create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)''')
cols = [r[1] for r in conn.execute("PRAGMA table_info(tickets)")]
if "urgency" not in cols:
    conn.execute("ALTER TABLE tickets ADD COLUMN urgency TEXT")
conn.commit()
conn.close()


@st.cache_resource
def load_index():
    return get_index()


index = load_index()

ALLOWED_URGENCY = ("紧急", "普通")
ALLOWED_STATUS = ("待处理", "维修中", "已解决", "已挂起")


def call_llm(prompt: str) -> dict | None:
    """调模型并解析 JSON；失败返回 None（由界面给可读提示）"""
    if not API_KEY:
        st.error("未配置 DEEPSEEK_API_KEY：本地写在 .env，云端写在 Streamlit Secrets。")
        return None
    try:
        resp = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {API_KEY}"},
            json={
                "model": "deepseek-chat",
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0.2,
            },
            timeout=TIMEOUT,
        )
        if resp.status_code != 200:
            st.error(f"模型调用失败：HTTP {resp.status_code}")
            return None
        content = resp.json()["choices"][0]["message"]["content"]
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return json.loads(content.strip().strip("`").removeprefix("json").strip())
    except Exception as e:
        st.error(f"模型调用异常：{type(e).__name__} {e}")
        return None


tab1, tab2 = st.tabs(["🔧 客户报修端", "🛠️ 工程师调度中心"])

with tab1:
    col1, col2 = st.columns([1, 1])
    with col1:
        st.subheader("设备故障报修")
        issue_input = st.text_area("请描述故障现象（如：YAG-300 冒烟报 E01）", height=150)
        if st.button("🚨 提交报修并呼叫 AI 专家", use_container_width=True):
            if not issue_input.strip():
                st.warning("请先描述故障现象。")
            else:
                with st.spinner("AI 正在查阅手册并生成方案..."):
                    context, hits, rejected = build_context(issue_input, top_k=4)

                    if rejected:
                        st.warning("手册中未找到与该故障对应的条目。请补充设备型号与故障代码，"
                                   "或直接转人工工程师。")
                        st.session_state.last_result = None
                        st.session_state.last_hits = []
                    else:
                        prompt = (
                            "你是工业设备售后诊断专家。只能依据【手册资料】回答，"
                            "资料没有的内容一律说「手册中未找到」，禁止编造。\n"
                            f"【手册资料】\n{context}\n\n"
                            f"【客户故障描述】{issue_input}\n\n"
                            "输出 JSON，字段：equipment_model（设备型号）、error_code（故障代码，"
                            "没有填 未知）、solution（处理方案，分点）、urgency（只能是 紧急 或 普通）。"
                        )
                        result = call_llm(prompt)
                        if result:
                            # 枚举兜底：模型输出不规范时不让脏值进库
                            if result.get("urgency") not in ALLOWED_URGENCY:
                                result["urgency"] = "普通"
                            conn = sqlite3.connect(DB_PATH)
                            conn.execute(
                                "INSERT INTO tickets (equipment_model, error_code, issue_desc, "
                                "solution, urgency) VALUES (?, ?, ?, ?, ?)",
                                (result.get("equipment_model"), result.get("error_code"),
                                 issue_input, result.get("solution"), result.get("urgency")))
                            conn.commit()
                            conn.close()

                            st.session_state.last_result = result
                            st.session_state.last_hits = hits
                            st.success("✅ 报修成功！工单已派发至工程师中心。")
                            st.info(f"**AI 预诊断方案**：\n{result.get('solution')}")
    with col2:
        st.subheader("AI 诊断报告")
        res = st.session_state.get("last_result")
        if res:
            st.json(res)
            hits = st.session_state.get("last_hits") or []
            if hits:
                st.caption("依据的手册条目：")
                for h in hits:
                    st.caption(f"· {h['model']}｜{h['title']}（相似度 {h['score']}）")
        else:
            st.info("等待诊断结果...")

with tab2:
    st.subheader("最新售后工单看板")
    if st.button("🔄 刷新工单列表"):
        st.rerun()

    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT id, equipment_model, error_code, urgency, status, issue_desc "
        "FROM tickets ORDER BY id DESC", conn)
    conn.close()

    if not df.empty:
        edited_df = st.data_editor(df, use_container_width=True, hide_index=True,
                                   column_config={
                                       "status": st.column_config.SelectboxColumn(
                                           "工单状态", options=list(ALLOWED_STATUS), required=True)
                                   })
        if st.button("💾 更新工单状态"):
            conn = sqlite3.connect(DB_PATH)
            for _, row in edited_df.iterrows():
                conn.execute("UPDATE tickets SET status = ? WHERE id = ?",
                             (row['status'], row['id']))
            conn.commit()
            conn.close()
            st.success("工单状态已同步！")
    else:
        st.info("暂无工单记录。")
