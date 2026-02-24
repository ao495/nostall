import json
from pathlib import Path
p=Path('artifacts/perturbation_v01')
hp=[];li=[];fi=[]
for i in range(1,21):
    f=p/f'scheduler_cycle_{i:03d}.json'
    if not f.exists():
        hp.append(None); li.append(None); fi.append(None); continue
    j=json.loads(f.read_text(encoding='utf-8'))
    hi=(j.get('decision_trace') or {}).get('heal_info') or {}
    hp.append(hi.get('heal_priority'))
    li.append(hi.get('law_influence'))
    fi.append(hi.get('forecast_influence'))
print('heal_priority:',hp)
print('law_influence:',li)
print('forecast_influence:',fi)
