#!/usr/bin/env python3
import json
from pathlib import Path

p = Path("artifacts/poc_5x3_summary.json")
if not p.exists():
    print("missing:", p)
    raise SystemExit(1)

data = json.loads(p.read_text(encoding="utf-8"))
gens = data["history"]["generations"]
print(f"generations: {len(gens)}")

def show_gen(g):
    print("\n=== gen", g["gen"], "===")
    for i,s in enumerate(g["sets"]):
        print(f" set{i+1}: best={s['best_score']:.6f} avg={s['avg_score']:.6f}")
    reps = g.get("reps", [])
    print(" reps:")
    for i,r in enumerate(reps):
        print(f"  rep{i+1}: score={r['score']:.6f} ind[:5]={[round(x,3) for x in r['ind'][:5]]}...")

# show first, selected, and last gens
show_gen(gens[0])
for idx in [1,2,5,10,20, len(gens)-1]:
    if idx < len(gens):
        show_gen(gens[idx])

# show final representative trajectories (scores per gen)
sets = len(gens[0]["sets"]) if gens else 0
rep_trends = [[None]*len(gens) for _ in range(sets)]
best_trends = [[None]*len(gens) for _ in range(sets)]
for gi,g in enumerate(gens):
    for si in range(sets):
        best_trends[si][gi] = g["sets"][si]["best_score"]
    for ri,r in enumerate(g.get("reps", [])):
        rep_trends[ri][gi] = r["score"]

print("\n--- Trends (best scores per set, final 5 gens) ---")
for si in range(sets):
    tail = best_trends[si][-5:]
    print(f" set{si+1} tail best: {[round(x,6) for x in tail]}")

print("\n--- Trends (rep scores per set, final 5 gens) ---")
for si in range(sets):
    tail = rep_trends[si][-5:]
    print(f" rep{si+1} tail: {[round(x,6) if x is not None else None for x in tail]}")

print('\nArtifacts in artifacts/ — open artifacts/poc_5x3_summary.json for full data')
