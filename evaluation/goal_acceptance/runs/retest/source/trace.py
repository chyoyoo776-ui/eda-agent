"""推理轨迹记录：同时打印到控制台并落盘。

每一步记四件事：模型这一轮说了什么（决定查什么/为什么）、调了哪个工具、
传了什么参数、工具返回了什么摘要。最后把结构化 trace 存成 JSON，
把可读版存成 Markdown。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from config import TRACE_DIR


class Tracer:
    def __init__(self) -> None:
        self.steps: list[dict[str, Any]] = []
        self.started = datetime.now()
        self.stamp = self.started.strftime("%Y%m%d_%H%M%S")
        TRACE_DIR.mkdir(parents=True, exist_ok=True)

    # ---- 控制台 ----
    @staticmethod
    def _p(text: str = "") -> None:
        print(text)

    def round_header(self, n: int, max_n: int) -> None:
        self._p("\n" + "=" * 78)
        self._p(f"  第 {n}/{max_n} 轮")
        self._p("=" * 78)

    def model_thinking(self, text: str) -> None:
        if text and text.strip():
            self._p("\n[模型思考]")
            self._p(text.strip())

    def tool_call(self, name: str, args: dict) -> None:
        self._p(f"\n[调用工具] {name}({json.dumps(args, ensure_ascii=False)})")

    def tool_result(self, name: str, result: dict) -> None:
        preview = json.dumps(result, ensure_ascii=False)
        if len(preview) > 1200:
            preview = preview[:1200] + " …(截断)"
        self._p(f"[工具结果] {preview}")

    def record(self, round_no: int, thinking: str,
               tool_name: str, tool_args: dict, tool_result: dict) -> None:
        self.steps.append({
            "round": round_no,
            "thinking": thinking,
            "tool_name": tool_name,
            "tool_args": tool_args,
            "tool_result": tool_result,
        })

    def final_report(self, text: str) -> None:
        self._p("\n" + "#" * 78)
        self._p("  最终报告")
        self._p("#" * 78 + "\n")
        self._p(text)

    # ---- 落盘 ----
    def save(self, final_report: str, meta: dict) -> tuple[Path, Path]:
        json_path = TRACE_DIR / f"trace_{self.stamp}.json"
        md_path = TRACE_DIR / f"trace_{self.stamp}.md"

        payload = {
            "meta": meta,
            "started_at": self.started.isoformat(),
            "steps": self.steps,
            "final_report": final_report,
        }
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                             encoding="utf-8")

        lines = [f"# EDA 探索轨迹 {self.stamp}\n",
                 f"- 模型: {meta.get('model')}",
                 f"- temperature: {meta.get('temperature')}",
                 f"- 模型/工具决策轮数: {meta.get('rounds_used')}",
                 f"- 工具调用次数: {len(self.steps)}",
                 f"- 停止原因: {meta.get('stop_reason')}\n",
                 "## 逐步轨迹\n"]
        for step_id, s in enumerate(self.steps, 1):
            lines.append(f'<a id="step-{step_id}"></a>\n')
            lines.append(f"### 第 {s['round']} 轮 — {s['tool_name']}")
            if s["thinking"]:
                lines.append(f"\n**推理**：{s['thinking']}\n")
            lines.append(f"**工具**：`{s['tool_name']}("
                         f"{json.dumps(s['tool_args'], ensure_ascii=False)})`\n")
            res = json.dumps(s["tool_result"], ensure_ascii=False, indent=2)
            if len(res) > 2000:
                res = res[:2000] + "\n…(截断)"
            lines.append(f"**结果**：\n```json\n{res}\n```\n")
        lines.append("## 最终报告\n")
        lines.append(final_report)
        md_path.write_text("\n".join(lines), encoding="utf-8")

        self._p(f"\n[trace] 已保存：\n  {json_path}\n  {md_path}")
        return json_path, md_path
