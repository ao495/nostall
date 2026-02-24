"""
Filter artifacts/run_loop_full_numeric_paths.json for tokens of interest and print matches.
"""
import json
from pathlib import Path
TOKENS = ['forecast','bias','recommend','heal','proj','law','influence']
IN = Path('artifacts/run_loop_full_numeric_paths.json')
if not IN.exists():
    print('Missing', IN)
else:
    arr = json.loads(IN.read_text())
    for row in arr:
        p = row.get('path','')
        low = p.lower()
        for t in TOKENS:
            if t in low:
                print(p)
                break
