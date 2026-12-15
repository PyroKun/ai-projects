# -*- coding: utf-8 -*-
"""
init_db.py —— 数据库建表与路径解析
==================================
两个用途：
1. CLI：直接运行 `python init_db.py` 建库（原用法不变）。
2. 被 web_agent.py / agent_tools.py 导入：
   - resolve_db_path() 选一个**可写**的 DB 路径；
   - ensure_schema() 幂等建表 + 补列，修掉「云端只有查询没有建表」的白屏。

云端背景：Streamlit Cloud 把仓库挂载到 /mount/src，该目录只读。
若直接 sqlite3.connect('aftersales.db')，要么连到仓库里那份旧 schema 的库，
要么根本建不出文件；两种情况都会在 SELECT ... FROM tickets 处报 DatabaseError。
本模块探测到目录不可写后自动退到系统临时目录，并在那里建好全部表。
注意：临时目录在应用重启后会被清空，云端演示可用，持久化需换托管数据库。
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

_DB_PATH_CACHE: str | None = None


def resolve_db_path(db_path: str | None = None) -> str:
    """返回可写的 SQLite 路径。结果缓存，保证三个模块拿到同一个库。"""
    global _DB_PATH_CACHE
    if db_path:
        return db_path
    if _DB_PATH_CACHE:
        return _DB_PATH_CACHE

    env = os.environ.get("AFTERSALES_DB")
    if env:
        _DB_PATH_CACHE = env
        return env

    local = Path(__file__).resolve().parent / "aftersales.db"
    try:
        # 写探针：/mount/src 在 Streamlit Cloud 上是只读的
        probe = local.parent / ".db_write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        _DB_PATH_CACHE = str(local)
    except OSError:
        _DB_PATH_CACHE = str(Path(tempfile.gettempdir()) / "aftersales.db")
    return _DB_PATH_CACHE


def ensure_schema(conn: sqlite3.Connection) -> None:
    """幂等建表 + 补列。已有库缺列时自动 ALTER，不丢数据。"""
    cur = conn.cursor()

    cur.execute('''
    CREATE TABLE IF NOT EXISTS tickets (
        id TEXT PRIMARY KEY,
        equipment_model TEXT,
        issue_desc TEXT,
        ai_solution TEXT,
        status TEXT DEFAULT '待处理',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 看板查询 SELECT id, equipment_model, status, operator_id ... ORDER BY created_at
    # 这五列必须齐，缺一列云端就白屏。
    needed = {
        "equipment_model": "TEXT",
        "issue_desc": "TEXT",
        "ai_solution": "TEXT",
        "status": "TEXT DEFAULT '待处理'",
        "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
        "operator_id": "TEXT DEFAULT 'legacy'",
        "updated_at": "TIMESTAMP",
    }
    existing = [r[1] for r in cur.execute("PRAGMA table_info(tickets)")]
    for col, ddl in needed.items():
        if col not in existing:
            cur.execute(f"ALTER TABLE tickets ADD COLUMN {col} {ddl}")

    cur.execute('''
    CREATE TABLE IF NOT EXISTS agent_logs (
        id TEXT PRIMARY KEY,
        session_id TEXT,
        action_type TEXT,
        action_status TEXT
    )
    ''')

    # 审计日志：append-only，事后追责唯一依据
    cur.execute('''
    CREATE TABLE IF NOT EXISTS ticket_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id TEXT NOT NULL,
        event_type TEXT NOT NULL,
        from_status TEXT,
        to_status TEXT,
        operator_id TEXT,
        idem_token TEXT,
        confirm_id TEXT,
        detail TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 幂等：idem_token 是主键，重复插入直接失败
    cur.execute('''
    CREATE TABLE IF NOT EXISTS idempotency_records (
        idem_token TEXT PRIMARY KEY,
        action TEXT NOT NULL,
        target TEXT,
        status TEXT NOT NULL,
        result TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 高危操作确认单：参数以库里为准，前端只回传 confirm_id
    cur.execute('''
    CREATE TABLE IF NOT EXISTS confirm_records (
        confirm_id TEXT PRIMARY KEY,
        session_id TEXT,
        tool TEXT NOT NULL,
        args_json TEXT NOT NULL,
        state TEXT NOT NULL,
        operator_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        expires_at TIMESTAMP
    )
    ''')

    conn.commit()


def init_db(db_path: str | None = None) -> str:
    """确保库存在且 schema 齐全，返回实际使用的路径。"""
    path = resolve_db_path(db_path)
    conn = sqlite3.connect(path)
    try:
        ensure_schema(conn)
    finally:
        conn.close()
    return path


if __name__ == "__main__":
    p = init_db()
    print("✅ 售后 Agent 数据库构建成功！")
    print(f"   路径：{p}")
    print("   包含：operator_id / updated_at 列、ticket_events 审计表、"
          "idempotency_records 幂等表、confirm_records 确认单表")
