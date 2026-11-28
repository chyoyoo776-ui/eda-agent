[English](README.md) | **简体中文**

# EDA Agent：探索陌生数据库的分析助手

帮助分析师快速摸清一个陌生数据库，判断有哪些值得分析的问题。

- **自由探索（`python main.py`）。** Agent 查看表结构和数据，提出值得跟进的发现，并留下查询和结果。
- **目标导向（`python main.py --goal ...`）。** Agent 先判断数据能否回答指定问题。能回答时输出带 SQL 证据的结果；不能回答时说明缺少什么数据，建议一个可行方向后结束。

[产品设计说明（英文）](docs/PRODUCT.md) · [评测报告（英文）](EVALUATION.md) · [旧版设计与使用说明](evaluation/history/full-report-2026-11-28/README.md)

## 已验收示例

**可分析：按航司比较到达延误。** 在本地 nycflights13 抽样库上，15 家航司全部输出；均值单位为分钟，有效样本数只计算 `arr_delay` 非空的航班。提前到达的负值保留。下表为已用独立 SQL 核查的节选：

| 航司 | 平均到达延误（分钟，四舍五入到2位） | 有效航班数 |
|---|---:|---:|
| EV | 17.64 | 291 |
| DL | -0.36 | 288 |

[完整15家结果、使用的SQL与返回定位](evaluation/goal_acceptance/runs/retest/20261128T202818_401973_G2/trace_20261128_202819.md) · [独立SQL核查](evaluation/goal_acceptance/reference.json)

**不可分析：在气象库上分析用户复购率。** Agent 先列出表并检查 `daily`、`monthly`、`stations` 的字段，指出缺少用户和订单实体，拒绝计算复购率。只给一项现有站点/月度字段可支持的替代建议并结束，没有执行替代分析或生成气象发现。

[实际短报告与结构检查轨迹](evaluation/goal_acceptance/runs/retest/20261128T202810_620409_G1/trace_20261128_202812.md)

同一气象库换成“检查各站点降雨数据的观测覆盖率”后，结果为**可分析**：12 个站点的记录总数、降雨非空数和覆盖率均通过独立 SQL 核查，零降雨计入有效观测，NULL 算缺失。
[查看实际结果](evaluation/goal_acceptance/runs/retest/20261128T202827_155119_G3/trace_20261128_202828.md)

本轮针对上述目标导向功能：**3个预先定义的目标导向用例全部通过复测（基线0/3，复测3/3）**。每条每版各运行一次，共6次完整运行；这是初步验收，不能作为稳定通过率或完整探索报告质量的证明。
[English EVALUATION](EVALUATION.md) · [逐条标准、失败原因与证据](evaluation/goal_acceptance/REPORT.md)

## 安装与运行

在项目根目录用 Python 3.12 和 PowerShell 操作。先跑航班示例，准备脚本会用已安装的 `nycflights13` 包生成本地 DuckDB。

```powershell
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

在本机的 `.env` 中填写 `DEEPSEEK_API_KEY` 后，再运行 Agent。

```powershell
if (-not (Test-Path data/flights.duckdb)) { python data/prepare_flights.py }
$env:EDA_DB_PATH = (Resolve-Path data/flights.duckdb).Path
python main.py --goal "按航司比较到达延误"
```

运行气象用例前，先用[气象数据准备脚本](data/prepare_weather.py)生成 `data/weather.duckdb`，或者使用已有的气象库。

```powershell
$env:EDA_DB_PATH = (Resolve-Path data/weather.duckdb).Path
python main.py --goal "分析用户复购率"
python main.py --goal "检查各站点降雨数据的观测覆盖率"
```

默认模型为 `deepseek-v4-flash`，temperature 0.1，轮数上限15。可用 `DEEPSEEK_MODEL`、`DEEPSEEK_BASE_URL`、`EDA_TEMPERATURE`、`EDA_MAX_ROUNDS` 覆盖。
本次直接复用已有 DuckDB，无需重建或下载。首次缺库时使用 [data/prepare_data.py](data/prepare_data.py)、[prepare_flights.py](data/prepare_flights.py)、[prepare_weather.py](data/prepare_weather.py)。真实 Olist CSV 需用户从 [公开数据集](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) 自行获取；`--synthetic` 仅用于合成数据演示，不可冒充本次数据。

外部数据下载地址在本次环境的 HTTP HEAD/GET 检查中返回404；保留原来源链接并注明，不能视为已验证可下载。本轮直接复用已有数据库，不受影响；重新获取数据时需先确认源站可用地址。

## 输出流程与代码

有 `--goal` 时：[agent.py](agent.py) 路由到 [goal.py](goal.py)，使用独立的 [目标提示词](prompts/goal_prompt.md)。模型检查结构并选 SQL；`finish_goal` 只提交状态、证据步骤、数据缺口和下一步。应用检查证据引用及截断情况，**直接渲染工具返回行**，不再让模型重写结果数字。每张结果表保留 SQL、步骤链接和 JSON 位置。

无目标时仍走原自由探索入口与 [原提示词](prompts/system_prompt.md)：

```powershell
$env:EDA_DB_PATH = (Resolve-Path data/olist.duckdb).Path
python main.py
python main.py --hint "重点看物流时效"
```

自由探索不是本轮三条验收的范围。其原报告和运行轨迹作为[历史实验](evaluation/history/full-report-2026-11-28/EVALUATION.md)保留；[旧版README](evaluation/history/full-report-2026-11-28/README.md)保留原有设计、示例与局限说明。

## 验收与复现

```powershell
python -m unittest discover -s tests -v
python evaluation/goal_acceptance/reference.py
python evaluation/goal_acceptance/verify.py
# 新的模型运行使用新版本名，避免覆盖已有证据
python evaluation/goal_acceptance/run.py --version review
```

先保存的[用例与通过标准](evaluation/goal_acceptance/cases.json)、运行设置、源码快照、全部基线/复测轨迹、逐行 SQL 对照与失败结果均在 `evaluation/goal_acceptance/`。
`reference.py` 与 `verify.py` 检查已归档证据；再次调用模型需用 `run.py`。完整说明见 [PROTOCOL.md](evaluation/goal_acceptance/PROTOCOL.md)。

## 当前限制

- 这次只验收三条具体目标；尚未证明任意问题、任意表结构都可靠。
- 数字忠实于工具返回，不等于 SQL 的业务口径一定正确。模型仍负责选表、写 SQL、判断可行性、给出单位和建议；这些仍需核对。
- 下一步建议未执行，也没有自动验证其业务价值；不支持的目标可能需要用户进一步澄清。
- 单次 SQL 最多返回50行；目标流程拒绝把截断结果当作完整交付。多语句 SQL 被拒绝，避免丢失前面的结果。
- 只有轮数、证据引用与渲染规则由代码控制。描述性分析不提供因果识别或预测保证，抽样结果不可外推为平台/全年总体表现。

`.env`、原始CSV与DuckDB继续被忽略。公开审阅材料只包含代码、公开数据来源的轨迹与核查结果。本次发布仅声明上述3个预先定义的目标导向用例全部通过复测；不代表任意问题或完整探索报告均可靠。
