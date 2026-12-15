# -*- coding: utf-8 -*-
"""
agent_tools.py —— Agent 可调用的工具层 + 企业红线校验
====================================================
设计原则：**判断交规则，生成交模型。**
    模型只能决定「调哪个工具、传什么业务参数」，
    能不能执行、执行到什么程度，全部由这一层的代码决定。

本层负责四条企业红线：
    1. 状态机校验   —— 非法流转直接拒绝（不能从「已解决」跳回「待处理」）
    2. 越权校验     —— 工单归属不由模型决定，由代码按登录态判断
    3. 幂等         —— Redis 式原子占位（本地用唯一索引兜底），重复提交只执行一次
    4. 审计日志     —— append-only，谁在什么时候改了什么、依据哪张确认单

⚠️ 本地实现说明：正式环境用 Redis + PostgreSQL，本项目无 Docker，
   用 SQLite 唯一索引承担幂等的权威兜底（UNIQUE 约束语义与 PG 完全一致）。
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timedelta

from init_db import resolve_db_path

# 云端 /mount/src 只读，必须走统一路径解析，否则会和 web_agent 连到两个不同的库
DB_PATH = resolve_db_path()

# 合法状态流转表：key 当前状态，value 允许流转到的状态集合
LEGAL_TRANSITIONS = {
    "待处理": {"处理中", "已解决", "已挂起", "已取消"},
    "处理中": {"已解决", "已挂起"},
    "已挂起": {"处理中", "已解决"},
    "已解决": set(),          # 终态，不允许再改
    "已取消": set(),          # 终态
}

# 高危写操作清单 —— 这些必须走二次确认
HIGH_RISK_TOOLS = {"update_ticket_status"}

# 演示用共享分区：历史遗留工单不属于任何真实操作员，任何会话可读
_LEGACY_OWNER = "legacy"


# ============================================================
# 0. 基础设施
# ============================================================
def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _audit(ticket_id: str, event_type: str, operator_id: str,
           from_status: str | None = None, to_status: str | None = None,
           idem_token: str | None = None, confirm_id: str | None = None,
           detail: str | None = None) -> None:
    """写审计日志。只 INSERT，不 UPDATE/DELETE。"""
    conn = _conn()
    conn.execute(
        "INSERT INTO ticket_events "
        "(ticket_id, event_type, from_status, to_status, operator_id, idem_token, confirm_id, detail) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (ticket_id, event_type, from_status, to_status, operator_id, idem_token, confirm_id, detail),
    )
    conn.commit()
    conn.close()


def _make_idem_token(operator_id: str, action: str, target: str, confirm_id: str = "") -> str:
    """幂等键 = 操作员 + 动作 + 业务主键 + 确认单号（同一确认单只能被执行一次）"""
    raw = f"{operator_id}|{action}|{target}|{confirm_id}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


# ============================================================
# 1. 建单（只读级安全操作，直接执行）
# ============================================================
def create_ticket(equipment_model: str, issue_desc: str, ai_solution: str,
                  operator_id: str = _LEGACY_OWNER) -> str:
    """创建一个新的维修工单"""
    conn = _conn()
    ticket_id = f"TK-{uuid.uuid4().hex[:6].upper()}"
    conn.execute(
        "INSERT INTO tickets (id, equipment_model, issue_desc, ai_solution, status, operator_id, updated_at) "
        "VALUES (?, ?, ?, ?, '待处理', ?, ?)",
        (ticket_id, equipment_model, issue_desc, ai_solution, operator_id, _now()),
    )
    conn.commit()
    conn.close()
    _audit(ticket_id, "create", operator_id, to_status="待处理",
           detail=f"{equipment_model}｜{issue_desc}")
    return f"工单创建成功，工单号为 {ticket_id}，当前状态为【待处理】。"


# ============================================================
# 2. 查单（只读，但要过归属校验）
# ============================================================
def query_ticket(ticket_id: str, operator_id: str | None = None) -> str:
    """查询工单状态"""
    conn = _conn()
    row = conn.execute(
        "SELECT status, ai_solution, equipment_model, operator_id FROM tickets WHERE id = ?",
        (ticket_id,),
    ).fetchone()
    conn.close()
    if not row:
        return f"未找到工单 {ticket_id}。"

    owner = row["operator_id"] or _LEGACY_OWNER
    if operator_id and owner not in (_LEGACY_OWNER, operator_id):
        # 🔴 存在性泄露防护：不区分「不存在」与「无权访问」
        _audit(ticket_id, "reject", operator_id, detail="越权查询被拒")
        return f"未找到工单 {ticket_id}。"

    return (f"工单 {ticket_id}（{row['equipment_model']}）当前状态为【{row['status']}】，"
            f"诊断方案：{row['ai_solution']}")


# ============================================================
# 3. 改状态（高危写操作，必须二次确认 + 幂等 + 审计）
# ============================================================
def validate_transition(current: str, new: str) -> tuple[bool, str]:
    """状态机校验：非法流转直接拒绝"""
    if new not in LEGAL_TRANSITIONS:
        return False, f"未知状态「{new}」，允许的状态为：{'、'.join(LEGAL_TRANSITIONS)}"
    if new == current:
        return False, f"工单当前已是【{current}】，无需重复修改"
    if new not in LEGAL_TRANSITIONS.get(current, set()):
        allowed = "、".join(sorted(LEGAL_TRANSITIONS.get(current, set()))) or "无（终态）"
        return False, f"不允许从【{current}】流转到【{new}】，可流转到：{allowed}"
    return True, ""


def update_ticket_status(ticket_id: str, new_status: str,
                         operator_id: str = _LEGACY_OWNER,
                         confirm_id: str = "") -> str:
    """
    更新工单状态（高危写操作）。

    🔴 强制前置：必须带 confirm_id，且该确认单必须处于 confirmed 状态。
       这保证「模型只有建议权，执行权在用户确认之后」。
    """
    if not confirm_id:
        return "❌ 拒绝执行：高危写操作必须经过用户二次确认（缺少 confirm_id）。"

    conn = _conn()
    try:
        # --- 前置校验 1：确认单必须存在且已确认 ---
        rec = conn.execute(
            "SELECT state, operator_id, args_json FROM confirm_records WHERE confirm_id = ?",
            (confirm_id,),
        ).fetchone()
        if not rec:
            return "❌ 拒绝执行：确认单不存在或已过期。"
        if rec["state"] == "done":
            # 🔴 幂等重放：同一确认单被重复提交时，返回原结果而不是报错
            idem0 = _make_idem_token(operator_id, "update_ticket_status", ticket_id, confirm_id)
            prev = conn.execute(
                "SELECT status, result FROM idempotency_records WHERE idem_token = ?", (idem0,)
            ).fetchone()
            if prev:
                return (f"ℹ️ 该操作已执行过（幂等命中，状态 {prev['status']}），未重复修改。"
                        f"结果：{prev['result']}")
            return "ℹ️ 该确认单已执行完毕，未重复修改。"
        if rec["state"] != "confirmed":
            return f"❌ 拒绝执行：确认单状态为【{rec['state']}】，只有【confirmed】才能执行。"
        if rec["operator_id"] != operator_id:
            _audit(ticket_id, "reject", operator_id, confirm_id=confirm_id, detail="确认单归属不符")
            return "❌ 拒绝执行：确认单不属于当前操作员。"

        # --- 前置校验 2：确认时的参数必须与本次一致（防篡改） ---
        args_at_confirm = json.loads(rec["args_json"])
        if args_at_confirm.get("ticket_id") != ticket_id or args_at_confirm.get("new_status") != new_status:
            return "❌ 拒绝执行：本次参数与确认时的参数不一致，已拦截。"

        # --- 前置校验 3：确认后重新跑业务校验（确认那一刻的状态可能已变） ---
        row = conn.execute("SELECT status, operator_id FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if not row:
            return f"未找到工单 {ticket_id}。"
        owner = row["operator_id"] or _LEGACY_OWNER
        if owner not in (_LEGACY_OWNER, operator_id):
            _audit(ticket_id, "reject", operator_id, confirm_id=confirm_id, detail="越权修改被拒")
            return f"未找到工单 {ticket_id}。"
        ok, why = validate_transition(row["status"], new_status)
        if not ok:
            _audit(ticket_id, "reject", operator_id, from_status=row["status"],
                   to_status=new_status, confirm_id=confirm_id, detail=why)
            if rec["state"] == "confirmed":
                conn.execute("UPDATE confirm_records SET state='rejected_by_biz' WHERE confirm_id=?", (confirm_id,))
                conn.commit()
            return f"❌ 业务校验未通过：{why}"

        # --- 前置校验 4：幂等（唯一索引兜底，重复提交只执行一次） ---
        idem = _make_idem_token(operator_id, "update_ticket_status", ticket_id, confirm_id)
        try:
            conn.execute(
                "INSERT INTO idempotency_records (idem_token, action, target, status) VALUES (?, ?, ?, 'EXECUTING')",
                (idem, "update_ticket_status", ticket_id),
            )
        except sqlite3.IntegrityError:
            prev = conn.execute(
                "SELECT status, result FROM idempotency_records WHERE idem_token = ?", (idem,)
            ).fetchone()
            return f"ℹ️ 该操作已执行过（幂等命中，状态 {prev['status']}），未重复修改。结果：{prev['result']}"

        # --- 真正执行 ---
        conn.execute(
            "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, _now(), ticket_id),
        )
        conn.execute(
            "UPDATE idempotency_records SET status='DONE', result=? WHERE idem_token=?",
            (f"{row['status']}→{new_status}", idem),
        )
        conn.execute("UPDATE confirm_records SET state='done' WHERE confirm_id=?", (confirm_id,))
        conn.commit()

        _audit(ticket_id, "status_change", operator_id, from_status=row["status"],
               to_status=new_status, idem_token=idem, confirm_id=confirm_id,
               detail="用户二次确认后执行")
        return (f"✅ 工单 {ticket_id} 的状态已从【{row['status']}】更新为【{new_status}】。"
                f"（幂等键 {idem[:8]}…，审计已记录）")
    finally:
        conn.close()


# ============================================================
# 4. 确认单管理（供 agent_core 调用）
# ============================================================
CONFIRM_TTL_MIN = 10        # 确认单有效期 10 分钟


def create_confirm(session_id: str, tool: str, args: dict, operator_id: str) -> str:
    """生成确认单。参数存库里，前端只回传 confirm_id —— 防止前端篡改参数。"""
    cid = uuid.uuid4().hex
    expires = (datetime.now() + timedelta(minutes=CONFIRM_TTL_MIN)).strftime("%Y-%m-%d %H:%M:%S")
    conn = _conn()
    conn.execute(
        "INSERT INTO confirm_records (confirm_id, session_id, tool, args_json, state, operator_id, expires_at) "
        "VALUES (?, ?, ?, ?, 'pending', ?, ?)",
        (cid, session_id, tool, json.dumps(args, ensure_ascii=False), operator_id, expires),
    )
    conn.commit()
    conn.close()
    return cid


def get_confirm(confirm_id: str) -> dict | None:
    conn = _conn()
    row = conn.execute("SELECT * FROM confirm_records WHERE confirm_id = ?", (confirm_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def set_confirm_state(confirm_id: str, state: str) -> None:
    conn = _conn()
    conn.execute("UPDATE confirm_records SET state = ? WHERE confirm_id = ?", (state, confirm_id))
    conn.commit()
    conn.close()


def confirm_is_expired(confirm_id: str) -> bool:
    rec = get_confirm(confirm_id)
    if not rec:
        return True
    if rec["state"] in ("pending", "confirmed") and rec["expires_at"]:
        if datetime.now() > datetime.strptime(rec["expires_at"], "%Y-%m-%d %H:%M:%S"):
            set_confirm_state(confirm_id, "expired")
            return True
    return False


# ============================================================
# 5. 审计查询（供界面/测试查看）
# ============================================================
def list_events(ticket_id: str, limit: int = 20) -> list[dict]:
    conn = _conn()
    rows = conn.execute(
        "SELECT event_type, from_status, to_status, operator_id, confirm_id, detail, created_at "
        "FROM ticket_events WHERE ticket_id = ? ORDER BY id DESC LIMIT ?",
        (ticket_id, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
