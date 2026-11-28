"""ReAct 主循环：模型决策 -> 执行工具 -> 结果追加回上下文 -> 再喂回模型。

DeepSeek 用 OpenAI 兼容协议，所以直接用 openai SDK。
关键点（2026-07 语法）：
  - client.chat.completions.create(model=..., messages=..., tools=TOOL_SCHEMAS,
      tool_choice="auto", temperature=...)
  - 返回里 message.tool_calls[i].{id, function.name, function.arguments(JSON字符串)}
  - 把 assistant 那条（含 tool_calls）原样 append 回 messages，
    再对每个 tool_call append 一条 {"role":"tool","tool_call_id":id,"content":结果}
  - 模型不再调工具（tool_calls 为空）时，message.content 就是最终报告。
"""
from __future__ import annotations

import json
from pathlib import Path

from openai import OpenAI

import config
import tools
from config import (MAX_DEPTH_PER_LEAD, MAX_ROUNDS, MIN_BREADTH_DIMENSIONS,
                    SAMPLE_ORDERS)
from trace import Tracer

PROMPT_PATH = Path(__file__).parent / "prompts" / "system_prompt.md"

# 目标导向模式区块的标记；空目标时整段剥除，使 prompt 与自由探索版逐字一致
_GOAL_START = "<!-- GOAL_MODE_START -->"
_GOAL_END = "<!-- GOAL_MODE_END -->"


def load_system_prompt(user_goal: str = "") -> str:
    tmpl = PROMPT_PATH.read_text(encoding="utf-8")
    goal = (user_goal or "").strip()

    start, end = tmpl.find(_GOAL_START), tmpl.find(_GOAL_END)
    if start != -1 and end != -1:
        end += len(_GOAL_END)
        if goal:
            # 保留目标块，仅去掉两行标记
            tmpl = tmpl.replace(_GOAL_START + "\n", "").replace(_GOAL_END, "")
        else:
            # 无目标：连同区块前的空行一并剥除，回到与之前完全一致的 prompt
            cut = start
            while cut > 0 and tmpl[cut - 1] == "\n":
                cut -= 1
            tmpl = tmpl[:cut] + tmpl[end:]

    # 把硬约束数字从 config 注入进 prompt，保持单一事实来源
    out = tmpl.format(
        min_breadth=MIN_BREADTH_DIMENSIONS,
        max_rounds=MAX_ROUNDS,
        max_depth=MAX_DEPTH_PER_LEAD,
        max_rows=config.MAX_SQL_ROWS,
        sample_orders=SAMPLE_ORDERS,
    )
    # 目标文本用 replace 注入（不走 format，避免用户目标里的花括号破坏格式化）
    if goal:
        out = out.replace("%%USER_GOAL%%", goal)
    return out.rstrip() + "\n"


def run_exploration(task_hint: str | None = None, user_goal: str = "") -> None:
    if (user_goal or "").strip():
        from goal import run_goal
        return run_goal(user_goal.strip(), task_hint)

    api_key = config.require_api_key()
    client = OpenAI(api_key=api_key, base_url=config.BASE_URL)
    tracer = Tracer()

    system_prompt = load_system_prompt(user_goal)
    user_kickoff = (
        "这是一个你完全不了解的数据库。请按你的探索流程开始：先识别结构，"
        "再广度扫描多个维度，发现异常信号才深挖，最后给出结构化报告。"
    )
    if task_hint:
        user_kickoff += f"\n\n补充关注点（可选）：{task_hint}"

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_kickoff},
    ]

    stop_reason = "未知"
    final_report = ""

    round_no = 0
    while True:
        # ---- 硬停止：轮数 ----
        if round_no >= MAX_ROUNDS:
            stop_reason = f"达到最大轮数 {MAX_ROUNDS}"
            # 逼模型收尾：去掉 tools，让它必须直接输出报告
            messages.append({
                "role": "user",
                "content": (f"已达到工具调用轮数上限（{MAX_ROUNDS}）。"
                            "不要再调用任何工具，立即输出你的最终报告。"),
            })
            final_report = _final_turn(client, messages)
            break

        resp = client.chat.completions.create(
            model=config.MODEL,
            messages=messages,
            tools=tools.TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=config.TEMPERATURE,
        )
        msg = resp.choices[0].message

        # ---- 模型不再调工具 -> 收尾 ----
        if not msg.tool_calls:
            final_report = msg.content or ""
            stop_reason = "模型主动结束探索"
            tracer.final_report(final_report)
            break

        round_no += 1
        tracer.round_header(round_no, MAX_ROUNDS)
        tracer.model_thinking(msg.content or "")

        # assistant 那条（带 tool_calls）必须原样加回上下文
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name,
                                 "arguments": tc.function.arguments},
                }
                for tc in msg.tool_calls
            ],
        })

        # ---- 逐个执行工具，结果追加回 messages ----
        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = _dispatch(name, args)

            tracer.tool_call(name, args)
            tracer.tool_result(name, result)
            tracer.record(round_no, msg.content or "", name, args, result)

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    meta = {
        "model": config.MODEL,
        "temperature": config.TEMPERATURE,
        "max_rounds": MAX_ROUNDS,
        "stop_reason": stop_reason,
        "rounds_used": round_no,
        "user_goal": (user_goal or "").strip() or "(无，自由探索)",
    }
    tracer.save(final_report, meta)
    print(f"\n[结束] 停止原因：{stop_reason}，共用 {round_no} 轮工具调用。")


def _dispatch(name: str, args: dict) -> dict:
    fn = tools.TOOL_FUNCTIONS.get(name)
    if fn is None:
        return {"error": f"未知工具 '{name}'。"}
    try:
        return fn(**args)
    except TypeError as e:
        return {"error": f"参数不匹配: {e}"}
    except Exception as e:  # 兜底，绝不让工具异常打断主循环
        return {"error": f"工具执行异常: {type(e).__name__}: {e}"}


def _final_turn(client: OpenAI, messages: list) -> str:
    """强制收尾：不带 tools 再问一次，拿最终报告。"""
    resp = client.chat.completions.create(
        model=config.MODEL,
        messages=messages,
        temperature=config.TEMPERATURE,
    )
    report = resp.choices[0].message.content or ""
    print("\n" + "#" * 78 + "\n  最终报告（强制收尾）\n" + "#" * 78 + "\n")
    print(report)
    return report
