"""Summarize recorded calls and verify source/database identity across completed runs."""
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    rows = []
    for path in sorted((ROOT / 'evaluation/runs').glob('*/*/attempt.json')):
        attempt = json.loads(path.read_text(encoding='utf-8'))
        if attempt['status'] != 'completed_unreviewed':
            continue
        trace_paths = list(path.parent.glob('trace_*.json'))
        assert len(trace_paths) == 1
        trace = json.loads(trace_paths[0].read_text(encoding='utf-8'))
        calls = trace['steps']
        seen = set()
        errors, duplicates = [], []
        for i, step in enumerate(calls, 1):
            signature = json.dumps([step['tool_name'], step['tool_args']], sort_keys=True)
            if 'error' in step['tool_result']:
                errors.append(i)
            if signature in seen:
                duplicates.append(i)
            seen.add(signature)
        meta = trace['meta']
        assert all(meta[k] == attempt['settings'][k] for k in ('model','temperature','max_rounds'))
        assert meta['rounds_used'] <= meta['max_rounds']
        rows.append({'version': path.parents[1].name, 'case_id': attempt['case_id'],
                     'attempt': path.relative_to(ROOT).as_posix(),
                     'trace': trace_paths[0].relative_to(ROOT).as_posix(),
                     'rounds': meta['rounds_used'], 'calls': len(calls),
                     'error_steps': errors, 'exact_duplicate_candidates': duplicates,
                     'tools': dict(Counter(s['tool_name'] for s in calls)),
                     'database_sha256': attempt['database_sha256'],
                     'source_sha256': attempt['source_sha256'],
                     'settings': attempt['settings'], 'seconds': attempt['duration_seconds']})
    pairs = []
    for case in sorted({r['case_id'] for r in rows}):
        baseline = [r for r in rows if r['case_id'] == case and r['version'] == 'baseline']
        retest = [r for r in rows if r['case_id'] == case and r['version'] == 'retest']
        if not baseline or not retest:
            continue
        a, b = baseline[-1], retest[-1]
        changes = [p for p in a['source_sha256'] if a['source_sha256'][p] != b['source_sha256'][p]]
        assert a['database_sha256'] == b['database_sha256']
        assert a['settings'] == b['settings']
        assert changes == ['prompts/system_prompt.md'], changes
        pairs.append({'case_id': case, 'same_database': True, 'same_settings': True,
                      'changed_sources': changes})
    output = ROOT / 'evaluation/evidence/trace_checks.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({'runs': rows, 'matched_pairs': pairs}, indent=2) + '\n', encoding='utf-8')
    print(f'Checked {len(rows)} completed runs and {len(pairs)} matched pairs; semantic scoring remains manual.')


if __name__ == '__main__':
    main()
