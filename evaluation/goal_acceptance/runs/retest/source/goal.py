"""Goal-directed SQL answers: model selects evidence; code renders returned values."""
from __future__ import annotations

import json
import math
from pathlib import Path

import duckdb
from openai import OpenAI

import config
import tools
from trace import Tracer

PROMPT_PATH = Path(__file__).parent / "prompts" / "goal_prompt.md"
FINISH_SCHEMA = {
    "type": "function",
    "function": {
        "name": "finish_goal",
        "description": "完成可行性判断并结束。只提交状态、缺少的数据和证据步骤编号；不要重写结果数字。",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["supported", "unsupported", "partial"]},
                "evidence_steps": {"type": "array", "items": {"type": "integer"},
                                   "description": "完整回答目标的成功 run_sql 步骤编号；不支持时为空"},
                "missing_data": {"type": "array", "items": {"type": "string"},
                                 "description": "缺少的实体、字段或时间范围，最多三项；支持时为空"},
                "next_step": {"type": "string", "description": "不支持/部分支持时，给一项基于已查结构的可行下一步；不执行替代探索"},
                "column_units": {"type": "object", "additionalProperties": {"type": "string"},
                                  "description": "结果列名到单位的映射（如分钟、%、条）；不提供新数字或结论"},
            },
            "required": ["status", "evidence_steps", "missing_data", "next_step", "column_units"],
            "additionalProperties": False,
        },
    },
}


def validate_finish(args: dict, steps: list[dict]) -> str | None:
    """Reject ungrounded result references and incomplete tables before ending."""
    if not any(s['tool_name'] == 'list_tables' and 'error' not in s['tool_result'] for s in steps):
        return '先 list_tables，检查真实结构后再判断。'
    if not any(s['tool_name'] == 'describe_table' and 'error' not in s['tool_result'] for s in steps):
        return '尚未检查相关字段；先 describe_table。'
    status = args.get('status')
    if status not in ('supported', 'unsupported', 'partial'):
        return 'status 必须是 supported / unsupported / partial。'
    missing = args.get('missing_data')
    if not isinstance(missing, list) or len(missing) > 3 or any(not isinstance(x, str) or not x.strip() or len(x) > 160 for x in missing):
        return 'missing_data 必须为最多三项的简短数据缺口。'
    next_step = args.get('next_step')
    if not isinstance(next_step, str) or len(next_step) > 240:
        return 'next_step 必须是一项简短、可执行的下一步（最多240字）。'
    units = args.get('column_units')
    if not isinstance(units, dict) or any(not isinstance(v, str) or len(v) > 24 for v in units.values()):
        return 'column_units 必须为简短单位标签。'
    ids = args.get('evidence_steps')
    if not isinstance(ids, list) or any(type(i) is not int or not 1 <= i <= len(steps) for i in ids):
        return 'evidence_steps 必须引用已完成的步骤编号。'
    if len(set(ids)) != len(ids):
        return '证据步骤不要重复。'
    if status in ('supported', 'partial'):
        if not ids:
            return '能分析时必须先 run_sql，并引用完整返回结果。'
        for i in ids:
            s = steps[i-1]
            r = s['tool_result']
            if s['tool_name'] != 'run_sql' or 'error' in r or 'rows' not in r:
                return '只可引用成功的 run_sql 结果。'
            if r.get('truncated'):
                return '结果被截断，不能当作完整结果交付；请调整查询粒度或明确缩小范围。'
    if status in ('unsupported', 'partial') and (not missing or not next_step.strip()):
        return '不支持的部分须说明缺少什么，并给一项可行下一步。'
    if status == 'unsupported' and ids:
        return '不支持时不生成替代分析发现，evidence_steps 留空并简短结束。'
    if status == 'supported' and missing:
        return '有未解决数据缺口请使用 partial。'
    return None


def _cell(value) -> str:
    if value is None:
        return 'NULL'
    if isinstance(value, float):
        if not math.isfinite(value):
            return str(value)
        return f'{value:.6f}'.rstrip('0').rstrip('.') or '0'
    return str(value).replace('|', '\\|').replace('\n', ' ')


def render_result(goal: str, args: dict, steps: list[dict]) -> str:
    """All reported metric values come from selected tool rows, never model prose."""
    error = validate_finish(args, steps)
    if error:
        raise ValueError(error)
    labels = {'supported': '可分析', 'unsupported': '无法分析', 'partial': '部分可分析'}
    lines = [f"## {labels[args['status']]}", '', f'目标：{goal}', '']
    schema = [f"[{s['tool_args'].get('table', '表清单')} / 步骤 {i}](#step-{i})"
              for i, s in enumerate(steps, 1) if s['tool_name'] in ('list_tables', 'describe_table') and 'error' not in s['tool_result']]
    lines += ['结构依据：' + '；'.join(schema) + '。', '']
    if args['status'] != 'supported':
        lines += ['缺少必要数据：' + '；'.join(args['missing_data']) + '。', '']
    if args['status'] in ('supported', 'partial'):
        lines += ['数值直接取自下列 SQL 的工具返回；小数最多保留六位并四舍五入，NULL 表示缺失。', '']
        for i in args['evidence_steps']:
            s = steps[i-1]; result = s['tool_result']; cols = result['columns']
            lines += [f'### 结果（[证据步骤 {i}](#step-{i})）', '',
                      f'原始 JSON 定位：`steps[{i-1}].tool_result`。', '']
            units = [f'{c}：{args["column_units"][c]}' for c in cols if c in args['column_units']]
            if units:
                lines += ['单位：' + '；'.join(units) + '。', '']
            lines += ['```sql', result.get('query', s['tool_args']['query']), '```', '']
            if not result['rows']:
                lines += ['查询结果为空，当前条件下没有可报告记录。', '']
            else:
                lines += ['| ' + ' | '.join(map(_cell, cols)) + ' |',
                          '| ' + ' | '.join('---' for _ in cols) + ' |']
                lines += ['| ' + ' | '.join(_cell(row.get(c)) for c in cols) + ' |' for row in result['rows']]
                lines += ['']
    if args['status'] != 'supported':
        lines += ['下一步（建议，未执行）：' + args['next_step'], '']
    return '\n'.join(lines).rstrip() + '\n'


def run_goal(user_goal: str, task_hint: str | None = None) -> None:
    client = OpenAI(api_key=config.require_api_key(), base_url=config.BASE_URL)
    tracer = Tracer()
    system = PROMPT_PATH.read_text(encoding='utf-8').replace('%%MAX_ROUNDS%%', str(config.MAX_ROUNDS))
    messages = [{'role': 'system', 'content': system},
                {'role': 'user', 'content': user_goal + (f'\n补充关注点：{task_hint}' if task_hint else '')}]
    final = None; report = ''; stop = '达到轮数上限，未取得可交付结果'; round_no = 0
    for round_no in range(1, config.MAX_ROUNDS + 1):
        try:
            response = client.chat.completions.create(model=config.MODEL, messages=messages,
                tools=tools.TOOL_SCHEMAS + [FINISH_SCHEMA], tool_choice='auto', temperature=config.TEMPERATURE)
        except Exception as exc:
            stop = f'API 调用失败：{type(exc).__name__}（不记录响应体）'
            break
        msg = response.choices[0].message
        if not msg.tool_calls:
            messages += [{'role': 'assistant', 'content': msg.content or ''},
                         {'role': 'user', 'content': '请用 finish_goal 结束；不要重写查询数字。尚无证据则继续查结构或 SQL。'}]
            continue
        tracer.round_header(round_no, config.MAX_ROUNDS)
        tracer.model_thinking(msg.content or '')
        messages.append({'role': 'assistant', 'content': msg.content or '', 'tool_calls': [
            {'id':tc.id, 'type':'function', 'function':{'name':tc.function.name, 'arguments':tc.function.arguments}}
            for tc in msg.tool_calls]})
        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or '{}')
                if not isinstance(args, dict): raise ValueError('expected object')
            except (ValueError, TypeError):
                args = {}
            if name == 'finish_goal':
                error = validate_finish(args, tracer.steps)
                result = {'error': error} if error else {'status': 'finished', 'goal_status': args['status']}
                if not error:
                    # Render before recording finish: evidence indices refer to actual query steps.
                    report = render_result(user_goal, args, tracer.steps)
                    final = args
                    stop = '目标已完成，按结构化结果结束'
            else:
                try:
                    if name == 'run_sql':
                        if not any(s['tool_name']=='describe_table' and 'error' not in s['tool_result'] for s in tracer.steps):
                            raise ValueError('先检查字段结构，再查询。')
                        if len(duckdb.extract_statements(args.get('query', ''))) != 1:
                            raise ValueError('一次只允许一条 SQL，避免多语句结果丢失。')
                    fn = tools.TOOL_FUNCTIONS.get(name)
                    result = fn(**args) if fn else {'error': '未知工具。'}
                except Exception as exc:
                    result = {'error': f'{type(exc).__name__}: {exc}'}
            tracer.tool_call(name, args); tracer.tool_result(name, result)
            tracer.record(round_no, msg.content or '', name, args, result)
            messages.append({'role':'tool', 'tool_call_id':tc.id, 'content':json.dumps(
                {'step_id':len(tracer.steps), **result}, ensure_ascii=False)})
            if final:
                break  # No additional calls or narrative after the completion decision.
        if final:
            break
    if not report:
        report = '## 尚未完成\n\n未取得通过验证的目标结果；请查看轨迹中的错误或补充数据后重试。\n'
    tracer.final_report(report)
    tracer.save(report, {'model':config.MODEL, 'temperature':config.TEMPERATURE,
        'max_rounds':config.MAX_ROUNDS, 'rounds_used':round_no, 'stop_reason':stop,
        'user_goal':user_goal, 'mode':'goal', 'round_definition':'model decision turns (including rejected text-only turns)',
        'goal_result':final})
    print(f'\n[结束] {stop}，共 {round_no} 轮。')
