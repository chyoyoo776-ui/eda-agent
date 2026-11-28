"""Independent acceptance SQL and run identity checks (no agent tools used)."""
from pathlib import Path
import hashlib, json
from datetime import datetime, timezone, timedelta
import duckdb

ROOT=Path(__file__).resolve().parents[2]


def main():
    contract=json.loads((ROOT/'evaluation/goal_acceptance/cases.json').read_text(encoding='utf-8'))
    result={'executed_at':datetime.now(timezone(timedelta(hours=8))).isoformat(), 'queries':{}, 'databases':{}, 'matched_pairs':[]}
    for case in contract['cases']:
        db=ROOT/'data'/case['database']
        result['databases'][case['database']]=hashlib.sha256(db.read_bytes()).hexdigest()
        if 'reference_sql' not in case: continue
        with duckdb.connect(str(db),read_only=True) as con:
            cur=con.execute(case['reference_sql']); cols=[x[0] for x in cur.description]
            result['queries'][case['id']]={'sql':case['reference_sql'], 'rows':[dict(zip(cols,r)) for r in cur.fetchall()]}
    with duckdb.connect(str(ROOT/'data/weather.duckdb'),read_only=True) as con:
        sql='SELECT station, COUNT(*) FILTER(WHERE prcp=0) AS zero_rainfall_observations FROM daily GROUP BY station ORDER BY station'
        result['zero_is_observed']={'sql':sql,'rows':[{'station':r[0],'zero_rainfall_observations':r[1]} for r in con.execute(sql).fetchall()]}
    runs={}
    for p in (ROOT/'evaluation/goal_acceptance/runs').glob('*/*/attempt.json'):
        a=json.loads(p.read_text(encoding='utf-8'))
        runs[(p.parents[1].name,a['case_id'])]=a
        assert a['database_sha256']==result['databases'][a['database']]
    for case in contract['cases']:
        cid=case['id']; a=runs.get(('baseline',cid)); b=runs.get(('retest',cid))
        if not a or not b: continue
        assert a['database_sha256']==b['database_sha256'] and a['goal']==b['goal'] and a['settings']==b['settings']
        result['matched_pairs'].append({'case_id':cid,'same_input':True,'same_database':True,'same_settings':True,
            'source_changes':[k for k in a['source_sha256'] if a['source_sha256'][k]!=b['source_sha256'][k]]})
    path=ROOT/'evaluation/goal_acceptance/reference.json'
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Saved independent carrier/coverage SQL, zero-observation check, and matched settings.')


if __name__=='__main__': main()
