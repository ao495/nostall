#!/usr/bin/env python3
"""Extract a candidate 'Law Vector' from PoC reps using PC1 alignment.
Saves artifacts/poc_5x3_law.json and poc_5x3_law.txt plus a small CSV of top loadings.
"""
import json
from pathlib import Path
import numpy as np


def load_data(p: Path):
    return json.loads(p.read_text(encoding='utf-8'))


def main():
    p = Path('artifacts/poc_5x3_summary.json')
    if not p.exists():
        print('missing:', p)
        return
    data = load_data(p)
    gens = data['history']['generations']
    n_gens = len(gens)

    last = gens[-1]
    reps = last.get('reps', [])
    if not reps:
        print('no reps')
        return

    rep_inds = [np.array(r['ind']) for r in reps]
    mean_rep = np.mean(np.vstack(rep_inds), axis=0)

    # trailing reps for PCA
    last_k = min(10, n_gens)
    trailing = gens[-last_k:]
    trailing_reps = []
    for g in trailing:
        for r in g.get('reps', []):
            trailing_reps.append(np.array(r['ind']))
    T = np.vstack(trailing_reps)

    # center and SVD
    Tc = T - T.mean(axis=0)
    U, S, Vt = np.linalg.svd(Tc, full_matrices=False)
    pc1 = Vt[0]

    # Align sign so mean_rep projects positively
    mean_centered = mean_rep - T.mean(axis=0)
    if np.dot(mean_centered, pc1) < 0:
        pc1 = -pc1

    # projection scalar and law vector
    proj_scalar = float(np.dot(mean_rep, pc1))
    law_vector = (proj_scalar * pc1).tolist()

    # top contributions in law_vector
    lv = np.array(law_vector)
    top_idx = np.argsort(-np.abs(lv))[:10].tolist()

    out = {
        'generations': n_gens,
        'dim': int(mean_rep.size),
        'mean_rep': mean_rep.tolist(),
        'pc1': pc1.tolist(),
        'proj_scalar': proj_scalar,
        'law_vector': law_vector,
        'top_indices': top_idx,
    }

    out_dir = Path('artifacts')
    out_dir.mkdir(exist_ok=True)
    (out_dir / 'poc_5x3_law.json').write_text(json.dumps(out, indent=2), encoding='utf-8')

    # text
    lines = []
    lines.append(f"generations: {n_gens}")
    lines.append(f"dim: {mean_rep.size}")
    lines.append('\nproj_scalar: ' + f"{proj_scalar:.6f}")
    lines.append('\nTop indices (law_vector):')
    for i in top_idx:
        lines.append(f" {i}: {lv[i]:.6f}")
    (out_dir / 'poc_5x3_law.txt').write_text('\n'.join(lines), encoding='utf-8')

    print('Wrote:', out_dir / 'poc_5x3_law.json', out_dir / 'poc_5x3_law.txt')


if __name__ == '__main__':
    main()
