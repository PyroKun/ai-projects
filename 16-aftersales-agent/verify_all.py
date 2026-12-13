# -*- coding: utf-8 -*-
"""
verify_all.py —— 一键验收（离线，不调大模型，不花钱）
====================================================
覆盖：数据库迁移、状态机、越权、二次确认、幂等、参数防篡改、审计日志、RAG 三档检索。

用法：python verify_all.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

results: list[tuple[bool, str, str]] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    results.append((bool(ok), label, detail))
    print(f"{'[PASS]' if ok else '[FAIL]'} {label}" + (f"  → {detail}" if detail else ""))


def main() -> int:
    print("=" * 68)
    print("售后 Agent · 离线验收")
    print("=" * 68)

    # ---------- 0. 建库 ----------
    import init_db  # noqa: F401  (导入即执行建表与迁移)

    from agent_tools import (
        create_confirm, create_ticket, get_confirm, list_events,
        query_ticket, update_ticket_status, validate_transition,
    )

    OP_A = "OP-TEST-A"
    OP_B = "OP-TEST-B"

    # ---------- 1. 建单与归属 ----------
    msg = create_ticket("ZS-300T", "测试用：液压油渗漏", "停机检查密封圈", operator_id=OP_A)
    tid = msg.split("工单号为")[1].split("，")[0].strip()
    check(tid.startswith("TK-"), "1.1 建单返回工单号", tid)

    q = query_ticket(tid, operator_id=OP_A)
    check("待处理" in q, "1.2 工单归属本人可查", q[:60])

    # ---------- 2. 越权校验 ----------
    q2 = query_ticket(tid, operator_id=OP_B)
    check("未找到" in q2, "2.1 越权查询被拒（且不泄露存在性）", q2[:40])

    # ---------- 3. 状态机 ----------
    ok1, _ = validate_transition("待处理", "已解决")
    ok2, why2 = validate_transition("已解决", "待处理")
    ok3, _ = validate_transition("处理中", "已解决")
    check(ok1 and ok3, "3.1 合法流转放行（待处理→已解决、处理中→已解决）")
    check(not ok2, "3.2 非法流转被拒（已解决→待处理）", why2)

    # ---------- 4. 高危操作无确认单 → 拒绝 ----------
    r = update_ticket_status(tid, "处理中", operator_id=OP_A)
    check("拒绝执行" in r, "4.1 无 confirm_id 的高危写操作被拒", r[:50])

    # ---------- 5. 正常二次确认流程 ----------
    cid = create_confirm(OP_A, "update_ticket_status",
                         {"ticket_id": tid, "new_status": "处理中"}, OP_A)
    # 确认前状态还是 pending → 不能执行
    r_pending = update_ticket_status(tid, "处理中", operator_id=OP_A, confirm_id=cid)
    check("拒绝执行" in r_pending, "5.1 确认单未确认时不能执行", r_pending[:40])

    from agent_tools import set_confirm_state
    set_confirm_state(cid, "confirmed")
    r_ok = update_ticket_status(tid, "处理中", operator_id=OP_A, confirm_id=cid)
    check(r_ok.startswith("✅"), "5.2 确认后执行成功", r_ok[:60])

    # ---------- 6. 幂等 ----------
    r_dup = update_ticket_status(tid, "处理中", operator_id=OP_A, confirm_id=cid)
    check("幂等命中" in r_dup, "6.1 同一确认单重复执行被幂等拦截", r_dup[:60])

    # ---------- 7. 参数防篡改 ----------
    cid2 = create_confirm(OP_A, "update_ticket_status",
                          {"ticket_id": tid, "new_status": "已解决"}, OP_A)
    set_confirm_state(cid2, "confirmed")
    r_tamper = update_ticket_status(tid, "已挂起", operator_id=OP_A, confirm_id=cid2)
    check("不一致" in r_tamper, "7.1 参数与确认单不一致被拦截", r_tamper[:50])

    # ---------- 8. 确认单归属 ----------
    cid3 = create_confirm(OP_A, "update_ticket_status",
                          {"ticket_id": tid, "new_status": "已解决"}, OP_A)
    set_confirm_state(cid3, "confirmed")
    r_owner = update_ticket_status(tid, "已解决", operator_id=OP_B, confirm_id=cid3)
    check("不属于" in r_owner, "8.1 他人确认单不能执行", r_owner[:40])

    # ---------- 9. 审计日志 ----------
    events = list_events(tid, limit=20)
    types = [e["event_type"] for e in events]
    check(len(events) >= 2, "9.1 审计日志有记录", f"{len(events)} 条：{types}")
    check("status_change" in types and "create" in types,
          "9.2 覆盖 create 与 status_change 两类事件")

    # ---------- 10. 取消 ----------
    from agent_core import cancel_confirmed
    cid4 = create_confirm(OP_A, "update_ticket_status",
                          {"ticket_id": tid, "new_status": "已解决"}, OP_A)
    rc = cancel_confirmed(cid4)
    check(rc["ok"] and get_confirm(cid4)["state"] == "cancelled", "10.1 取消后确认单状态为 cancelled")

    # ---------- 11. RAG 检索 ----------
    from rag_engine import get_index, search_manual
    idx = get_index()
    check(len(idx.chunks) > 0, "11.1 知识库构建成功",
          f"parent {len(idx.parents)} / child {len(idx.chunks)}（{idx.build_ms} ms）")

    r_l3 = idx.retrieve("E1003 液压油泄漏怎么处理", "L3", top_k=3)
    check((not r_l3["rejected"]) and r_l3["hits"][0]["doc_id"] == "POL-2026-ZS-02",
          "11.2 现行版手册被正确召回", r_l3["hits"][0]["title_path"][:40])

    r_oos = idx.retrieve("公司年会在哪里举办", "L3", top_k=3)
    check(r_oos["rejected"], "11.3 极低分库外问题被检索层兜底（仅兜底，不接受主责）", r_oos["reason"] or "未拒答")

    tool_out = search_manual("液压系统保修多久")
    check("参考资料" in tool_out and "POL-2026-WTY-03" in tool_out,
          "11.4 工具层返回带引用的原文")

    # ---------- 12. 汇总 ----------
    print("=" * 68)
    passed = sum(1 for ok, _, _ in results if ok)
    print(f"验收结果：{passed} / {len(results)}")
    print("=" * 68)
    if passed != len(results):
        print("未通过项：")
        for ok, label, detail in results:
            if not ok:
                print(f"  - {label} {detail}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
