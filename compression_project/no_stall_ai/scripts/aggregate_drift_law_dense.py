#!/usr/bin/env python3
"""Aggregate dense drift x law runs into a summary CSV."""
import pandas as pd
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
GRID_DIR = ROOT / 'artifacts' / 'drift_law_dense'
OUT_CSV = ROOT / 'artifacts' / 'drift_law_dense_summary.csv'

rows = []
if not GRID_DIR.exists():
    raise SystemExit(f"Missing grid dir: {GRID_DIR}")

for run_dir in sorted([p for p in GRID_DIR.iterdir() if p.is_dir()]):
    sched = run_dir / 'scheduler_cycle_001.json'
    if not sched.exists():
        # try scheduler_cycle_001.json inside nested
        found = list(run_dir.rglob('scheduler_cycle_001.json'))
        sched = found[0] if found else None
    if not sched:
        rows.append({'run': run_dir.name, 'scale': None, 'drift': None, 'heal': None, 'file': run_dir.name})
        continue
    try:
        j = json.loads(sched.read_text(encoding='utf-8'))
        inp = j.get('inputs', {}) if isinstance(j.get('inputs'), dict) else {}
        dt = j.get('decision_trace', {}) if isinstance(j.get('decision_trace'), dict) else {}
        scale = inp.get('law_scale') or inp.get('law_scale_used') or inp.get('law_scale_used', None)
        # fallback: try reading law_scale_used
        drift = inp.get('drift_initial')
        heal = None
        try:
            heal = dt.get('heal_info', {}).get('heal_priority') if isinstance(dt.get('heal_info', {}), dict) else None
        except Exception:
            heal = dt.get('heal_priority') if isinstance(dt.get('heal_priority'), (int, float)) else None
        rows.append({'run': run_dir.name, 'scale': scale, 'drift': drift, 'heal': heal, 'file': sched.name})
    except Exception:
        rows.append({'run': run_dir.name, 'scale': None, 'drift': None, 'heal': None, 'file': run_dir.name})

df = pd.DataFrame(rows)
df.to_csv(OUT_CSV, index=False)
print('Saved to', OUT_CSV)
