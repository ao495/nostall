#!/usr/bin/env python3
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
HIGH_OUT = ROOT / 'artifacts' / 'perturbation_high_drift'

runs = sorted([p for p in HIGH_OUT.iterdir() if p.is_dir()])
summary = []
for p in runs:
    name = p.name
    tag = '_'.join(name.split('_')[2:])
    sched_files = sorted(p.glob('scheduler_cycle_*.json'))
    hp = []
    li = []
    fi = []
    for f in sched_files:
        try:
            j = json.loads(f.read_text(encoding='utf-8'))
        except Exception:
            continue
        hi = (j.get('decision_trace') or {}).get('heal_info') or {}
        hp.append(hi.get('heal_priority'))
        li.append(hi.get('law_influence'))
        fi.append(hi.get('forecast_influence'))
    vals_hp = [v for v in hp if v is not None]
    vals_li = [v for v in li if v is not None]
    vals_fi = [v for v in fi if v is not None]
    summary.append({
        'run_dir': name,
        'tag': tag,
        'final_heal': vals_hp[-1] if vals_hp else None,
        'max_heal': max(vals_hp) if vals_hp else None,
        'mean_heal': statistics.mean(vals_hp) if vals_hp else None,
        'cycle_of_max': (vals_hp.index(max(vals_hp))+1) if vals_hp else None,
        'mean_law': statistics.mean(vals_li) if vals_li else None,
        'mean_forecast': statistics.mean(vals_fi) if vals_fi else None,
    })

out = {'runs': summary}
print(json.dumps(out, indent=2))
