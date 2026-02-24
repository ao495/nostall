#!/usr/bin/env python3
import json, os
p='artifacts/poc_5x3_summary.json'
with open(p,'r',encoding='utf-8') as f:
    d=json.load(f)
first=d['history']['generations'][0]
last=d['history']['generations'][-1]
print('generation_count=', len(d['history']['generations']))
print('initial_best_scores=', [round(s['best_score'],6) for s in first['sets']])
print('final_best_scores  =', [round(s['best_score'],6) for s in last['sets']])
print('final_representative_scores=', [round(r['score'],6) for r in last['reps']])
print('artifacts_dir=', os.path.abspath('artifacts'))
