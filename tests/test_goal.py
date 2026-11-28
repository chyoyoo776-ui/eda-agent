"""Regression tests for goal completion, evidence rendering and free-mode routing."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import agent
import goal


def schema_steps():
    return [
        {'round':1,'tool_name':'list_tables','tool_args':{},'tool_result':{'tables':['inventory']}},
        {'round':2,'tool_name':'describe_table','tool_args':{'table':'inventory'},
         'tool_result':{'table':'inventory','fields':[{'name':'region'},{'name':'delta'}]}},
    ]


def result_args(**kwargs):
    return dict(status='supported',evidence_steps=[3],missing_data=[],next_step='',column_units={'delta':'件'},**kwargs)


class GoalTests(unittest.TestCase):
    def test_preserves_returned_negative_and_zero_values_and_query_reference(self):
        steps=schema_steps()+[{'round':3,'tool_name':'run_sql','tool_args':{'query':'SELECT region, delta FROM inventory'},
             'tool_result':{'query':'SELECT region, delta FROM inventory','columns':['region','delta','n'],
              'rows':[{'region':'west','delta':-1.23456789,'n':2},{'region':'east','delta':0,'n':0}], 'truncated':False}}]
        report=goal.render_result('比较库存变化',result_args(),steps)
        self.assertIn('-1.234568',report)
        self.assertIn('| east | 0 | 0 |',report)
        self.assertIn('steps[2].tool_result',report)
        self.assertIn('SELECT region, delta FROM inventory',report)

    def test_rejects_missing_or_invalid_or_truncated_evidence(self):
        self.assertIsNotNone(goal.validate_finish(result_args(),schema_steps()))
        steps=schema_steps()+[{'tool_name':'run_sql','tool_result':{'columns':[], 'rows':[], 'truncated':True}}]
        self.assertIn('截断',goal.validate_finish(result_args(),steps))
        steps[-1]['tool_result']={'error':'failed SQL'}
        self.assertIsNotNone(goal.validate_finish(result_args(),steps))

    def test_unsupported_requires_schema_and_gap_and_one_next_step(self):
        args=dict(status='unsupported',evidence_steps=[],missing_data=['缺少库存金额字段'],next_step='比较各区域库存数量',column_units={})
        self.assertIsNotNone(goal.validate_finish(args,[]))
        self.assertIsNone(goal.validate_finish(args,schema_steps()))
        report=goal.render_result('评估库存金额',args,schema_steps())
        self.assertIn('无法分析',report)
        self.assertNotIn('```sql',report)
        self.assertNotIn('候选发现',report)

    def test_completion_stops_remaining_calls_and_uses_no_extra_model_turn(self):
        calls=[SimpleNamespace(id='end',function=SimpleNamespace(name='finish_goal',arguments='{"status":"unsupported","evidence_steps":[],"missing_data":["金额字段"],"next_step":"比较库存数量","column_units":{}}')),
               SimpleNamespace(id='unwanted',function=SimpleNamespace(name='run_sql',arguments='{"query":"SELECT 1"}'))]
        response=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='',tool_calls=calls))])
        tracer=SimpleNamespace(steps=schema_steps(),round_header=lambda *a:None,model_thinking=lambda *a:None,
            tool_call=lambda *a:None,tool_result=lambda *a:None,final_report=lambda *a:None,save=lambda *a:None)
        tracer.record=lambda r,t,n,a,res:tracer.steps.append({'round':r,'thinking':t,'tool_name':n,'tool_args':a,'tool_result':res})
        with patch.object(goal,'Tracer',return_value=tracer), patch.object(goal.config,'require_api_key',return_value='test-only'), \
             patch.object(goal,'OpenAI') as client, patch.dict(goal.tools.TOOL_FUNCTIONS,{'run_sql':lambda **_:self.fail('called after finish')}):
            client.return_value.chat.completions.create.return_value=response
            goal.run_goal('评估库存金额')
            self.assertEqual(client.return_value.chat.completions.create.call_count,1)

    def test_nonempty_goal_routes_to_new_flow(self):
        with patch.object(goal,'run_goal') as run:
            agent.run_exploration(user_goal='比较库存',task_hint='按地区')
            run.assert_called_once_with('比较库存','按地区')

    def test_empty_goal_retains_existing_free_loop(self):
        response=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='自由探索完成',tool_calls=None))])
        with patch.object(goal,'run_goal') as run, patch.object(agent,'OpenAI') as client, \
             patch.object(agent,'Tracer') as tracer, patch.object(agent.config,'require_api_key',return_value='test-only'):
            client.return_value.chat.completions.create.return_value=response
            agent.run_exploration(user_goal='')
            run.assert_not_called()
            tracer.return_value.save.assert_called_once()
            self.assertEqual(tracer.return_value.save.call_args.args[0],'自由探索完成')


if __name__=='__main__':
    unittest.main()
