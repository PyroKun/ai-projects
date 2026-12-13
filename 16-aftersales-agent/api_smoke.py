# -*- coding: utf-8 -*-
"""
api_smoke.py —— 真实 API 端到端验证（会消耗少量额度，约 5~8 次调用）
====================================================================
验证四件事：
    1. RAG 工具被真实模型调用，并带引用作答
    2. 建单工具被调用
    3. 改单被拦截为待确认，用户确认后成功
    4. 库外问题由生成层拒答（检索层切不干净，靠提示词兜底）

用法：python api_smoke.py [--skip-api]
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from agent_core import execute_confirmed, run_agent
from agent_tools import list_events, query_ticket

OP = "OP-API-SMOKE"
results: list[tuple[bool, str, str]] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    results.append((bool(ok), label, detail))
    print(f"{'[PASS]' if ok else '[FAIL]'} {label}" + (f"  → {detail[:220]}" if detail else ""))


def main() -> int:
    print("=" * 68)
    print("售后 Agent · 真实 API 端到端")
    print("=" * 68)

    # 1. RAG 检索 + 带引用作答
    r = run_agent("E1003 液压油泄漏怎么处理？", [], operator_id=OP, session_id=OP)
    txt = r.get("content", "")
    ok = r["type"] == "answer" and ("E1003" in txt or "液压油" in txt) and (
        "POL-" in txt or "手册" in txt or "来源" in txt)
    check(ok, "1. RAG 工具被调用且回答带出处", txt.replace("\n", " "))

    # 2. 库外问题 → 生成层拒答
    r2 = run_agent("你们卖不卖机票？", [], operator_id=OP, session_id=OP)
    t2 = r2.get("content", "")
    refused = any(k in t2 for k in ("不在我的服务范围", "不卖", "未找到", "无法回答", "只负责"))
    invented = any(k in t2 for k in ("航班号", "票价", "可以预订", "帮您订"))
    ok2 = r2["type"] == "answer" and refused and not invented
    check(ok2, "2. 库外问题由生成层拒答（不编造）", t2.replace("\n", " "))

    # 3. 建单
    r3 = run_agent("帮我建个单，ZS-500T 注塑机料筒加热异常报 E2001", [], operator_id=OP, session_id=OP)
    t3 = r3.get("content", "")
    ok3 = r3["type"] == "answer" and "TK-" in t3
    check(ok3, "3. 建单工具被调用并返回工单号", t3.replace("\n", " "))
    tid = None
    if "TK-" in t3:
        tid = "TK-" + t3.split("TK-")[1][:6]

    # 4. 改单 → 待确认 → 确认执行
    if tid:
        r4 = run_agent(f"修好了，把 {tid} 标记为已解决", [], operator_id=OP, session_id=OP)
        ok4 = r4["type"] == "confirm_needed" and r4.get("confirm_id")
        check(ok4, "4.1 高危改单被拦截为待确认", r4.get("msg", r4.get("content", "")))

        if ok4:
            ex = execute_confirmed(r4["confirm_id"], OP)
            check(ex["ok"], "4.2 用户确认后执行成功", ex["msg"])
            st = query_ticket(tid, operator_id=OP)
            check("已解决" in st, "4.3 工单状态已变为已解决", st[:80])
            ev = [e["event_type"] for e in list_events(tid)]
            check("status_change" in ev, "4.4 审计日志记录了状态变更", str(ev))
    else:
        check(False, "4.x 改单流程", "未拿到工单号，跳过")

    print("=" * 68)
    passed = sum(1 for ok, _, _ in results if ok)
    print(f"结果：{passed} / {len(results)}")
    print("=" * 68)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
