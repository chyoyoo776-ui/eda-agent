"""命令行入口。

用法：
    python data/prepare_data.py --synthetic   # 先准备数据（首次必跑）
    python main.py                            # 启动一轮探索
    python main.py --hint "重点看物流时效"     # 可选：给个方向提示
"""
from __future__ import annotations

import argparse

from agent import run_exploration
from config import DB_PATH

# ---- 选填：分析目标 ----------------------------------------------------------
# 留空 = 自由探索（行为与升级前完全一致）。
# 非空 = 进入"目标导向模式"（可行性判断 + 围绕目标收敛 + 分析路径建议）。
# 既可以直接在这里写死，也可以用命令行 --goal 覆盖。
USER_GOAL = ""
# 例：USER_GOAL = "分析不同地区的物流时效差异，找出最慢的环节"
# -----------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description="探索式数据分析 Agent（DeepSeek 版）")
    ap.add_argument("--hint", default=None,
                    help="可选的关注方向提示，会附加到起始 user 消息")
    ap.add_argument("--goal", default=None,
                    help="可选的分析目标；非空则进入目标导向模式（覆盖代码里的 USER_GOAL）")
    args = ap.parse_args()

    if not DB_PATH.exists():
        raise SystemExit(
            f"未找到数据库 {DB_PATH}。\n"
            "请先运行：python data/prepare_data.py --synthetic"
        )

    goal = args.goal if args.goal is not None else USER_GOAL
    run_exploration(task_hint=args.hint, user_goal=goal)


if __name__ == "__main__":
    main()
