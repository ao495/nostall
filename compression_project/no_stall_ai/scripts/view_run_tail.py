#!/usr/bin/env python3
import json, sys
from pathlib import Path
p=Path('artifacts/run_loop_sim.json')
if not p.exists():
    print('missing', p)
    sys.exit(1)

data=json.loads(p.read_text(encoding='utf-8'))
if not data:
    print('no data')
    sys.exit(0)

tail=data[-10:]
for r in tail:
    cycle=r.get('cycle')
    f = r.get('forecast', {})
    fd = f.get('forecast_drift')
    mode = f.get('recommended_mode')
    rec_heal = f.get('recommended_heal_factor')
    actual=r.get('actual')
    st=r.get('model_state', {})
    bias=st.get('bias_correction')
    last_alpha=st.get('last_alpha_used')
    print(f"cycle {cycle}: forecast={fd:.3f} actual={actual:.3f} bias={bias:.6f} last_alpha={last_alpha:.6f} rec_heal={rec_heal:.3f} mode={mode}")
