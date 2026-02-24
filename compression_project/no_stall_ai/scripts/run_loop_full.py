#!/usr/bin/env python3
import json
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Ensure package root on sys.path and import as package to allow relative imports
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import importlib
runloop = importlib.import_module('no_stall.loop.run_civilization_loop_v01')

OUT = []
STATE = Path('artifacts/run_loop_full_state.json')
HISTORY = Path('artifacts/run_loop_full_history.jsonl')
OUTP = Path('artifacts/run_loop_full.json')

OUTP.parent.mkdir(exist_ok=True)

for i in range(200):
    try:
        res = runloop.run_civilization_loop_v01(
            state_path=str(STATE),
            history_path=str(HISTORY),
            return_dict=True,
        )
    except Exception as e:
        res = {'error': str(e)}
    OUT.append({'cycle': i, 'result': res})

OUTP.write_text(json.dumps(OUT, indent=2), encoding='utf-8')
print('Wrote', OUTP)
