# -*- coding: utf-8 -*-
"""
agent_core.py —— Agent 主循环（真实 Function Calling）
=====================================================
四拍循环：模型决定调什么工具 → 代码真的执行 → role=tool 回填 → 再问模型。

相比初版修复/新增：
    1. 修复只执行第一个 tool_call 的 bug → 支持复合意图（多个工具依次执行）
    2. 加超时与重试，主模型失败自动切备用模型，末级降级为固定话术（不再抛异常给界面）
    3. operator_id 由框架从会话注入，**不进模型的入参 Schema**（模型不能决定「我是谁」）
    4. 高危写操作不直接执行 → 生成确认单，返回 confirm_id
    5. 接入 RAG 知识库检索工具 search_manual
    6. 系统提示词写死拒答规则（无依据就说未找到，禁止编造）
"""

from __future__ import annotations

import json
import os
import time

import requests
from dotenv import load_dotenv

from agent_tools import (
    HIGH_RISK_TOOLS, create_confirm, create_ticket, query_ticket, update_ticket_status,
)
from rag_engine import search_manual

load_dotenv()
API_KEY = os.getenv("DEEPSEEK_API_KEY")

# 主备模型：同一家 API 的两档，Fallback 只需改 model 参数
MODEL_PRIMARY = os.getenv("AGENT_MODEL", "deepseek-chat")
MODEL_BACKUP = os.getenv("AGENT_MODEL_BACKUP", "deepseek-flash")
API_URL = "https://api.deepseek.com/chat/completions"
TIMEOUT = int(os.getenv("AGENT_TIMEOUT", "30"))
MAX_RETRY = 2
MAX_TURNS = 5          # 工具循环最大轮数，防止死循环烧钱

SYSTEM_PROMPT = """你是「智售后」企业设备售后 Agent，服务工程师与客户。

规则（必须遵守）：
1. 涉及设备手册、故障代码、保修政策、备件价格、响应时限的问题，**必须先调用 search_manual 检索**，
   只能依据检索返回的原文作答，并在回答末尾标注来源（文件名 + 章节）。
2. 检索结果为空或提示未找到时，直接回答「知识库中未找到相关内容」，**禁止编造、禁止推测**，
   并建议转人工或要求客户补充故障代码/机型。
3. 工具返回的状态、工单号、价格等信息必须原样引用，不得改写数字。
4. 修改工单状态属于高危操作：**必须直接调用 update_ticket_status 提交申请**，
   由系统弹出确认卡片给用户点击。**不要自己在对话里问「是否确认」**——
   确认权在系统与用户手上，不在你这里。也不要声称「已修改」，除非工具返回成功。
5. 用中文，简洁分点，不要复述大段原文。
"""

# 1. 工具清单（让大模型知道它有什么能力）
tools = [
    {
        "type": "function",
        "function": {
            "name": "search_manual",
            "description": "检索设备操作手册、故障代码、保修政策、备件价格。凡是问故障怎么处理、"
                           "错误码含义、保修期、价格、响应时限，都必须先调这个工具。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "检索问题，保留故障代码/型号等关键词"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "当用户描述设备故障并要求报修时，创建一个新的维修工单",
            "parameters": {
                "type": "object",
                "properties": {
                    "equipment_model": {"type": "string", "description": "设备型号"},
                    "issue_desc": {"type": "string", "description": "故障现象"},
                    "ai_solution": {"type": "string", "description": "初步诊断建议"}
                },
                "required": ["equipment_model", "issue_desc", "ai_solution"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "query_ticket",
            "description": "根据工单号查询当前的维修状态和方案",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string", "description": "要查询的工单号"}
                },
                "required": ["ticket_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_ticket_status",
            "description": "修改工单的状态（如：待处理、处理中、已解决、已挂起）。注意：这是高危操作，需用户确认。",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string", "description": "要修改的工单号"},
                    "new_status": {"type": "string", "description": "新的状态，只能是：处理中、已解决、已挂起"}
                },
                "required": ["ticket_id", "new_status"]
            }
        }
    }
]

# 可用工具字典映射
available_functions = {
    "search_manual": search_manual,
    "create_ticket": create_ticket,
    "query_ticket": query_ticket,
    "update_ticket_status": update_ticket_status,
}


# ============================================================
# 1. 模型调用（超时 + 重试 + 主备切换 + 末级降级）
# ============================================================
def _call_model(messages: list, use_tools: bool = True) -> dict | None:
    """返回 message dict；全部失败返回 None（由上层降级）"""
    payload = {
        "model": MODEL_PRIMARY,
        "messages": messages,
        "temperature": 0.2,
    }
    if use_tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    for attempt in range(MAX_RETRY + 1):
        for model in (MODEL_PRIMARY, MODEL_BACKUP):
            try:
                payload["model"] = model
                resp = requests.post(
                    API_URL,
                    headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
                    json=payload,
                    timeout=TIMEOUT,
                )
                if resp.status_code != 200:
                    continue
                return resp.json()["choices"][0]["message"]
            except Exception:
                continue
        if attempt < MAX_RETRY:
            time.sleep(1.5 * (attempt + 1))
    return None


def _clean_assistant_msg(msg: dict) -> dict:
    """只保留协议允许的字段，避免把 reasoning_content 之类的多余键回填导致 400"""
    out = {"role": "assistant"}
    if msg.get("content"):
        out["content"] = msg["content"]
    if msg.get("tool_calls"):
        out["tool_calls"] = msg["tool_calls"]
        out["content"] = msg.get("content") or ""
    return out


# ============================================================
# 2. 工具执行（operator_id 由框架注入，绝不来自模型参数）
# ============================================================
def _run_tool(name: str, args: dict, operator_id: str) -> str:
    func = available_functions.get(name)
    if not func:
        return f"错误：不存在名为 {name} 的工具。"
    try:
        if name in ("create_ticket", "query_ticket", "update_ticket_status"):
            args = {**args, "operator_id": operator_id}
        return str(func(**args))
    except TypeError as e:
        return f"错误：工具 {name} 参数不匹配（{e}）。"
    except Exception as e:
        # 工具异常也要回填给模型，让它自己判断下一步 —— 而不是把异常抛给用户
        return f"错误：工具 {name} 执行失败（{type(e).__name__}: {e}）。"


# ============================================================
# 3. 主循环
# ============================================================
def run_agent(user_input, chat_history, operator_id: str = "anonymous",
              session_id: str = "default"):
    """运行 Agent 主循环，返回回答或待确认的高危操作"""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += chat_history
    messages.append({"role": "user", "content": user_input})

    for turn in range(MAX_TURNS):
        msg = _call_model(messages, use_tools=True)
        if msg is None:
            # 末级降级：主备模型都不可用，给确定性话术，绝不编造
            return {
                "type": "degraded",
                "content": "系统当前繁忙，暂时无法完成智能应答。请稍后重试，或直接转人工客服（分机 8001）。",
            }

        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            return {"type": "answer", "content": msg.get("content") or "（模型未返回内容）"}

        # 高危操作：不执行，生成确认单后返回
        for tc in tool_calls:
            fn = tc["function"]["name"]
            if fn in HIGH_RISK_TOOLS:
                try:
                    args = json.loads(tc["function"]["arguments"] or "{}")
                except json.JSONDecodeError:
                    args = {}
                cid = create_confirm(session_id, fn, args, operator_id)
                return {
                    "type": "confirm_needed",
                    "confirm_id": cid,
                    "func_name": fn,
                    "args": args,
                    "msg": (f"⚠️ Agent 申请执行高危操作：将工单 {args.get('ticket_id')} 的状态"
                            f"修改为【{args.get('new_status')}】。是否确认？"),
                }

        # 只读/低危：全部执行（支持一次返回多个 tool_call 的复合意图）
        messages.append(_clean_assistant_msg(msg))
        for tc in tool_calls:
            fn = tc["function"]["name"]
            try:
                args = json.loads(tc["function"]["arguments"] or "{}")
            except json.JSONDecodeError:
                args = {}
            result = _run_tool(fn, args, operator_id)
            messages.append({
                "role": "tool",
                "content": result,
                "tool_call_id": tc["id"],
                "name": fn,
            })

    # 超过最大轮数
    return {
        "type": "answer",
        "content": "这个问题需要更多步骤处理，已暂停自动循环以避免反复调用。建议补充更具体的机型与故障代码，或转人工。",
    }


# ============================================================
# 4. 确认后执行（由界面在用户点「确认」时调用）
# ============================================================
def execute_confirmed(confirm_id: str, operator_id: str) -> dict:
    """
    用户确认后执行高危操作。
    注意：真正的业务校验在 update_ticket_status 内部**重新跑一遍**，
    不复用确认那一刻的结论 —— 因为期间订单/工单状态可能已经变化。
    """
    from agent_tools import confirm_is_expired, get_confirm, set_confirm_state

    rec = get_confirm(confirm_id)
    if not rec:
        return {"ok": False, "msg": "确认单不存在。"}
    if rec["state"] != "pending":
        return {"ok": False, "msg": f"确认单状态为【{rec['state']}】，无法执行。"}
    if confirm_is_expired(confirm_id):
        return {"ok": False, "msg": "确认单已超时，请重新发起操作。"}
    if rec["operator_id"] != operator_id:
        return {"ok": False, "msg": "确认单不属于当前会话。"}

    set_confirm_state(confirm_id, "confirmed")
    args = json.loads(rec["args_json"])
    msg = update_ticket_status(
        ticket_id=args.get("ticket_id"),
        new_status=args.get("new_status"),
        operator_id=operator_id,
        confirm_id=confirm_id,
    )
    ok = msg.startswith("✅")
    return {"ok": ok, "msg": msg}


def cancel_confirmed(confirm_id: str) -> dict:
    from agent_tools import get_confirm, set_confirm_state
    rec = get_confirm(confirm_id)
    if not rec:
        return {"ok": False, "msg": "确认单不存在。"}
    if rec["state"] != "pending":
        return {"ok": False, "msg": f"确认单状态为【{rec['state']}】，无法取消。"}
    set_confirm_state(confirm_id, "cancelled")
    return {"ok": True, "msg": "已取消该高危操作，未对数据库做任何修改。"}
