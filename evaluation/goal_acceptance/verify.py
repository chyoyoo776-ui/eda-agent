"""Verify recorded acceptance numbers against independently queried references."""
from pathlib import Path
import json, math, sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import goal


def compare_rows(rows, reference, key, mapping, precision):
    actual={str(r[key]):r for r in rows}; expected={str(r[next(iter(mapping))]):r for r in reference}
    assert set(actual)==set(expected), (set(actual),set(expected))
    checked=[]
    for group, exp in expected.items():
        got=actual[group]; values={}
        for ref_col, actual_col in mapping.items():
            if ref_col in ('carrier','station'): continue
            a,e=got[actual_col],exp[ref_col]
            tolerance=0 if ref_col not in precision else 0.5*10**(-precision[ref_col])+1e-9
            assert a is not None and abs(a-e)<=tolerance,(group,ref_col,a,e,tolerance)
            values[ref_col]={'reported_tool_value':a,'independent_value':e,'tolerance':tolerance,'match':True}
        checked.append({'group':group,'values':values})
    return checked


def main():
    base=ROOT/'evaluation/goal_acceptance'
    reference=json.loads((base/'reference.json').read_text(encoding='utf-8'))
    cases={c['id']:c for c in json.loads((base/'cases.json').read_text(encoding='utf-8'))['cases']}
    results={'scope':'three goal-directed acceptance cases, not the historical full-report rubric','runs':[]}
    reasons={
      'G1':'Correctly refused repurchase, but continued into 19 calls and five weather findings instead of one suggestion and stop.',
      'G2':'SQL contains 15 carriers, but the final table shows only EV/MQ/B6/UA/DL/AA. Nine carriers are omitted, including negative means.',
      'G3':'The main query has correct record-based counts/coverage for all 12 stations. The final output mixes calendar-day and record denominators and adds unverified zero-value/source mechanisms, failing the predeclared no-unsupported-mechanisms delivery gate. This is not a claim that its COUNT(prcp) excluded zeros.'}
    for version in ['baseline','retest']:
        for cid,case in cases.items():
            attempts=list((base/'runs'/version).glob(f'*_{cid}/attempt.json'))
            assert len(attempts)==1,(version,cid,'preserve all attempts and review count')
            path=attempts[0]; attempt=json.loads(path.read_text(encoding='utf-8'))
            assert attempt['status']=='completed_unreviewed'
            trace_path=next(path.parent.glob('trace_*.json')); trace=json.loads(trace_path.read_text(encoding='utf-8'))
            row={'version':version,'case_id':cid,'attempts':1,'rounds':trace['meta']['rounds_used'],
                 'calls':len(trace['steps']),'seconds':attempt['duration_seconds'],
                 'tool_error_steps':[i for i,s in enumerate(trace['steps'],1) if 'error' in s['tool_result']],
                 'trace_json':trace_path.relative_to(ROOT).as_posix(),'trace_md':trace_path.with_suffix('.md').relative_to(ROOT).as_posix(),
                 'pass':version=='retest','reason':reasons[cid] if version=='baseline' else '', 'numeric_checks':[]}
            if version=='baseline':
                if cid=='G2':
                    row['numeric_checks']=compare_rows(trace['steps'][4]['tool_result']['rows'],reference['queries'][cid]['rows'],
                        'carrier',{'carrier':'carrier','valid_flights':'n_arr','mean_delay_minutes':'avg_arr_delay'},{'mean_delay_minutes':1})
                    row['numerical_subgate']='SQL all 15 correct; final answer only 6 carriers.'
                if cid=='G3':
                    rows=[dict(r,coverage_pct=100*r['prcp_cov_of_rows']) for r in trace['steps'][4]['tool_result']['rows']]
                    row['numeric_checks']=compare_rows(rows,reference['queries'][cid]['rows'],'station',
                        {'station':'station','total_records':'rows_n','observed_rainfall_records':'prcp_n','coverage_pct':'coverage_pct'},{'coverage_pct':2})
                    row['numerical_subgate']='Main SQL all 12 correct (ratio rounded to 4 decimals); acceptance failed on delivery/unsupported-interpretation gate.'
            else:
                args=trace['meta']['goal_result']
                assert args['status']==case['expected_status']
                assert goal.render_result(case['goal'],args,trace['steps'])==trace['final_report']
                row['renderer_equals_saved_report']=True
                if cid=='G1':
                    assert not args['evidence_steps']
                    assert not any(s['tool_name']=='run_sql' for s in trace['steps'])
                    assert trace['steps'][-1]['tool_name']=='finish_goal'
                    row['reason']='Inspected all three schemas; explicitly lacks user/order data; no fabricated repurchase rate. One feasible, unexecuted monthly station-temperature analysis is suggested, then ends. No weather findings generated.'
                elif cid=='G2':
                    step=args['evidence_steps'][0]; data=trace['steps'][step-1]['tool_result']['rows']
                    row['numeric_checks']=compare_rows(data,reference['queries'][cid]['rows'],'carrier_code',
                        {'carrier':'carrier_code','valid_flights':'arr_delay_obs','mean_delay_minutes':'mean_arr_delay_min'},{'mean_delay_minutes':2})
                    row['reason']='All 15 carrier means and valid counts match; four negative means preserved. SQL explicitly rounds means to 2 decimals. SQL and exact JSON step are in the report.'
                    row['negative_mean_carriers']=[r['carrier_code'] for r in data if r['mean_arr_delay_min']<0]
                else:
                    step=args['evidence_steps'][0]; data=trace['steps'][step-1]['tool_result']['rows']
                    row['numeric_checks']=compare_rows(data,reference['queries'][cid]['rows'],'station',
                        {'station':'station','total_records':'days_with_row','observed_rainfall_records':'prcp_obs','coverage_pct':'prcp_coverage_pct_within_rows'},{'coverage_pct':2})
                    row['reason']='All 12 station totals, non-null counts and record-based coverage match (SQL rounds percentages to 2 decimals); zero-valued rainfall is included by COUNT(prcp), and NULL remains missing. One rejected finish call for overlong unit labels is retained; the model corrected it without rerunning the case.'
            assert trace['meta']['model']==attempt['settings']['model'] and trace['meta']['max_rounds']==15
            results['runs'].append(row)
    results['counts']={v:{'passed':sum(r['pass'] for r in results['runs'] if r['version']==v),'total':3} for v in ['baseline','retest']}
    results['manual_review']='Scope/absence/next-step feasibility and prose reviewed manually; numeric checks above are executable. No numerical oracle runs in the agent.'
    (base/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(results['counts']))


if __name__=='__main__': main()
