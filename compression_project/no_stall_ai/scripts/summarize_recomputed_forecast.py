"""
Summarize artifacts/run_loop_full_recomputed_forecast_series.json
Prints mean/std of forecast_drift, distribution of recommended_mode, and last 10 forecasts.
"""
import json
from pathlib import Path
from statistics import mean, pstdev

IN = Path('artifacts/run_loop_full_recomputed_forecast_series.json')
if not IN.exists():
    print('Missing', IN)
else:
    j = json.loads(IN.read_text(encoding='utf-8'))
    series = j.get('series', [])
    forecasts = [s['forecast']['forecast_drift'] for s in series if isinstance(s.get('forecast'), dict) and 'forecast_drift' in s['forecast']]
    modes = {}
    heals = []
    for s in series:
        f = s.get('forecast') or {}
        modes[f.get('recommended_mode')] = modes.get(f.get('recommended_mode'),0) + 1
        if 'recommended_heal_factor' in f:
            heals.append(f['recommended_heal_factor'])
    print('Total cycles:', len(series))
    if forecasts:
        print('forecast_drift mean:', mean(forecasts), 'std:', pstdev(forecasts) if len(forecasts)>1 else 0.0)
    print('recommended_mode distribution:')
    for m,c in modes.items():
        print(' -', m, c)
    if heals:
        print('recommended_heal_factor mean:', mean(heals), 'std:', pstdev(heals) if len(heals)>1 else 0.0)
    print('\nLast 10 cycles:')
    for s in series[-10:]:
        print(s)
