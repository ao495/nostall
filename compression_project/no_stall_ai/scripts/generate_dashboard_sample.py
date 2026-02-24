from pathlib import Path
import json
from datetime import datetime, timezone, timedelta

root = Path(__file__).resolve().parents[1]
from importlib import util
mf = root / 'no_stall' / 'dashboard' / 'build_civilization_evolution_dashboard_v01.py'
spec = util.spec_from_file_location('build_civ', str(mf))
mod = util.module_from_spec(spec)
spec.loader.exec_module(mod)
build = mod.build_civilization_evolution_dashboard

out_dir = root / 'artifacts'
out_dir.mkdir(exist_ok=True)

hist = out_dir / 'sample_history.jsonl'
out_html = out_dir / 'dashboard_sample.html'
out_json = out_dir / 'dashboard_sample.json'

now = datetime.now(timezone.utc)
rows = []
for i in range(10):
    f = 0.05 * i + 0.1
    a = f + (0.02 if i % 3 == 0 else -0.01 * (i % 2))
    ts = (now - timedelta(days=(9 - i))).isoformat()
    rows.append({
        'timestamp': ts,
        'cycle_id': i+1,
        'drift_final': a,
        'evolution': {'strategy_score': float(i)},
        'reinforce': {'latest_global_c_index': 0.1 * i},
        'signals': {'drift_forecast': {'forecast_drift': f, 'forecast_confidence': 0.5, 'risk_level': 'low', 'recommended_mode': 'exploration', 'recommended_heal_factor': 1.0}}
    })

hist.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n', encoding='utf-8')

summary = build(str(hist), str(out_html), output_json=str(out_json), window_days=7)
print('wrote:', out_html, out_json)
