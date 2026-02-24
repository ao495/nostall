#!/usr/bin/env python3
"""PoC: 5x3 Parallel Evolution Engine

Usage: python scripts/poc_5x3_evolution.py

Generates artifacts in ./artifacts/: JSON summary, PNG plots, and an HTML quickview.
"""
from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path
from typing import List, Dict

try:
    import numpy as np
except Exception:
    np = None

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None


ART = Path("artifacts")
ART.mkdir(parents=True, exist_ok=True)


def make_target(dim: int, seed: int = 1):
    rnd = random.Random(seed)
    return [rnd.random() for _ in range(dim)]


def rand_individual(dim: int, rng: random.Random):
    return [rng.random() for _ in range(dim)]


def distance(a: List[float], b: List[float]) -> float:
    if np is not None:
        return float(np.linalg.norm(np.array(a) - np.array(b)))
    s = 0.0
    for x, y in zip(a, b):
        d = x - y
        s += d * d
    return math.sqrt(s)


def mutate(ind: List[float], rng: random.Random, mag: float = 0.08):
    return [min(1.0, max(0.0, x + rng.uniform(-mag, mag))) for x in ind]


def crossover(a: List[float], b: List[float], rng: random.Random):
    # uniform crossover
    child = []
    for x, y in zip(a, b):
        child.append(x if rng.random() < 0.5 else y)
    return child


def score_ind(ind: List[float], target: List[float]) -> float:
    # higher is better: negative L2 distance
    return -distance(ind, target)


def run_poc(
    sets: int = 3,
    per_set: int = 5,
    generations: int = 30,
    dim: int = 10,
    seed: int = 42,
):
    rng = random.Random(seed)
    if np is not None:
        np.random.seed(seed)

    target = make_target(dim, seed=seed + 123)

    # initialize sets: each set is list of individuals
    populations: List[List[List[float]]] = []
    for si in range(sets):
        pop = [rand_individual(dim, rng) for _ in range(per_set)]
        populations.append(pop)

    history = {"generations": []}

    for g in range(generations):
        gen_record = {"gen": g, "sets": []}
        # evolve each set independently
        for si in range(sets):
            pop = populations[si]
            # evaluate
            scored = [(score_ind(ind, target), ind) for ind in pop]
            scored.sort(reverse=True, key=lambda x: x[0])
            best_score, best_ind = scored[0]

            # create offspring pool
            offspring = []
            # keep elites
            elites = [ind for (_, ind) in scored[: max(1, per_set // 2)]]
            offspring.extend(elites)
            while len(offspring) < per_set:
                a = rng.choice(pop)
                b = rng.choice(pop)
                c = crossover(a, b, rng)
                c = mutate(c, rng, mag=0.06 + 0.01 * (g / max(1, generations - 1)))
                offspring.append(c)

            populations[si] = offspring

            gen_record["sets"].append({
                "best_score": best_score,
                "best_ind": best_ind,
                "avg_score": float(sum(score_ind(x, target) for x in offspring) / len(offspring)),
            })

        # integrate across sets: pick representative and mix
        reps = []
        for si in range(sets):
            pop = populations[si]
            best = max(pop, key=lambda x: score_ind(x, target))
            reps.append(best)

        # create 3 integrated children by averaging reps pairwise and inject into sets
        for i in range(sets):
            # mix all reps but bias to rep i
            rbase = reps[i]
            mix = [0.0] * dim
            for d in range(dim):
                mix[d] = (rbase[d] * 0.6) + sum(reps[j][d] * (0.4 / (sets - 1)) for j in range(sets) if j != i)
            mix = mutate(mix, rng, mag=0.04)
            # replace worst in set i
            populations[i].sort(key=lambda x: score_ind(x, target))
            populations[i][0] = mix

        # record summary
        gen_record["reps"] = [{"score": float(score_ind(r, target)), "ind": r} for r in reps]
        history["generations"].append(gen_record)

    # produce artifacts
    summary = {
        "params": {"sets": sets, "per_set": per_set, "generations": generations, "dim": dim, "seed": seed},
        "target": target,
    }

    # compute metrics per generation
    bests = []
    for gen in history["generations"]:
        best_scores = [s["best_score"] for s in gen["sets"]]
        rep_scores = [r["score"] for r in gen["reps"]]
        bests.append({"gen": gen["gen"], "best_scores": best_scores, "rep_scores": rep_scores})

    out_json = ART / "poc_5x3_summary.json"
    data = {**summary, "history": history, "bests": bests}
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # plotting if available
    if plt is not None and np is not None:
        gens = [g["gen"] for g in bests]
        set_lines = [[] for _ in range(sets)]
        rep_lines = [[] for _ in range(sets)]
        for b in bests:
            for si in range(sets):
                set_lines[si].append(b["best_scores"][si])
                rep_lines[si].append(b["rep_scores"][si])

        plt.figure(figsize=(8, 4))
        for si in range(sets):
            plt.plot(gens, set_lines[si], label=f"set{si+1}-best", linestyle='-', marker='o')
        for si in range(sets):
            plt.plot(gens, rep_lines[si], label=f"set{si+1}-rep", linestyle='--')
        plt.legend()
        plt.title("PoC: 5x3 Evolution - best & rep scores (higher is better)")
        plt.xlabel("generation")
        plt.ylabel("score (neg L2)")
        conv_png = ART / "poc_5x3_convergence.png"
        plt.tight_layout()
        plt.savefig(conv_png)

        # heatmap of final representatives vs target (correlation-like)
        reps_final = [r["ind"] for r in history["generations"][-1]["reps"]]
        arr = np.array(reps_final)
        try:
            corr = np.corrcoef(arr)
        except Exception:
            corr = np.eye(len(reps_final))
        plt.figure(figsize=(4, 4))
        plt.imshow(corr, cmap="RdBu", vmin=-1, vmax=1)
        plt.colorbar()
        plt.title("Replicate correlation (final reps)")
        heat_png = ART / "poc_5x3_reps_corr.png"
        plt.tight_layout()
        plt.savefig(heat_png)

        # write simple HTML viewer
        html = f"""<html><body>
<h2>PoC 5x3 Evolution</h2>
<p>params: {summary['params']}</p>
<img src="poc_5x3_convergence.png" style="max-width:900px"><br>
<img src="poc_5x3_reps_corr.png" style="max-width:400px"><br>
<p>JSON: <a href="poc_5x3_summary.json">poc_5x3_summary.json</a></p>
</body></html>"""
        (ART / "poc_5x3_summary.html").write_text(html, encoding="utf-8")
        print("wrote:", conv_png, heat_png, out_json)
    else:
        print("matplotlib or numpy not available; wrote JSON:", out_json)


if __name__ == "__main__":
    run_poc()
