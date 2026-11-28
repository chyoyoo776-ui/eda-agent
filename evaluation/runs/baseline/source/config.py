"""集中配置。所有可调参数都在这里，不要散落到各处。"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Windows 控制台默认 cp1252，直接 print 中文会 UnicodeEncodeError。
# 在任何输出之前把 stdout/stderr 切成 UTF-8（config 被所有入口 import，故只需一处）。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

load_dotenv()

ROOT = Path(__file__).parent
RAW_DIR = ROOT / "data" / "raw"          # 真实 Olist CSV 放这里
# 指向哪个 duckdb 文件。默认 Olist；设环境变量 EDA_DB_PATH 可切到别的库
# （如换域验证用的 flights.duckdb）。不设变量时行为与之前完全一致。
DB_PATH = Path(os.getenv("EDA_DB_PATH", str(ROOT / "data" / "olist.duckdb")))
TRACE_DIR = ROOT / "traces"

# --- DeepSeek ---
# 注意: deepseek-chat / deepseek-reasoner 于 2026-07-24 15:59 UTC 下线,
# 分别对应 deepseek-v4-flash 的非思考 / 思考模式。新代码一律用 v4 名称。
API_KEY = os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash")

# 调试期压低温度以便复现
TEMPERATURE = float(os.getenv("EDA_TEMPERATURE", "0.1"))

# --- 硬停止条件 ---
MAX_ROUNDS = int(os.getenv("EDA_MAX_ROUNDS", "15"))   # 最多 15 轮工具调用
MAX_DEPTH_PER_LEAD = 3                                # 每条线索最多深挖 3 层
MIN_BREADTH_DIMENSIONS = 3                            # 深挖前至少扫 3 个维度

# --- 抽样子集规模 ---
SAMPLE_ORDERS = 1000

# --- 工具返回体积上限（防止把上下文撑爆）---
MAX_SQL_ROWS = 50
MAX_CELL_CHARS = 200


def require_api_key() -> str:
    if not API_KEY:
        raise SystemExit(
            "未找到 DEEPSEEK_API_KEY。\n"
            "请复制 .env.example 为 .env 并填入 key，或设置环境变量：\n"
            '  PowerShell:  $env:DEEPSEEK_API_KEY = "sk-..."'
        )
    return API_KEY
