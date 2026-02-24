#!/usr/bin/env python3
"""Analyze PoC representatives: correlations, differences, PCA, and save results/plots.
"""
import json
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
import os


def load_data(p: Path):
    if not p.exists():
        raise FileNotFoundError(p)
    return json.loads(p.read_text(encoding="utf-8"))


def pairwise_corr(X):
    # X: (n_samples, dim)
    Xc = X - X.mean(axis=1, keepdims=True)
    num = Xc @ Xc.T
    den = np.sqrt(np.diag(num))[:, None] * np.sqrt(np.diag(num))[None, :]
    with np.errstate(divide='ignore', invalid='ignore'):
        C = num / den
    return C


def main():
    p = Path("artifacts/poc_5x3_summary.json")
    data = load_data(p)
    gens = data["history"]["generations"]
    n_gens = len(gens)

    last = gens[-1]
    reps = last.get("reps", [])
    if not reps:
        print("No reps found in final generation")
        return

    rep_inds = [np.array(r["ind"]) for r in reps]
    rep_scores = [r["score"] for r in reps]
    X_final = np.vstack(rep_inds)  # shape (3, dim)

    # Pairwise correlations
    C = pairwise_corr(X_final)

    # Distances to mean
    mean_vec = X_final.mean(axis=0)
    dists = np.linalg.norm(X_final - mean_vec, axis=1)

    # PCA across final reps (limited) and across trailing reps (last_k gens)
    # trailing reps
    last_k = min(10, n_gens)
    trailing = gens[-last_k:]
    trailing_reps = []
    trailing_labels = []
    for gi, g in enumerate(trailing):
        for ri, r in enumerate(g.get("reps", [])):
            trailing_reps.append(np.array(r["ind"]))
            trailing_labels.append(f"rep{ri+1}")
    T = np.vstack(trailing_reps)  # (n_samples, dim)

    # center
    Tc = T - T.mean(axis=0)
    U, S, Vt = np.linalg.svd(Tc, full_matrices=False)
    pcs = Vt  # principal components rows
    proj = Tc @ pcs[:2].T

    # Top loadings for PC1
    pc1 = pcs[0]
    top_idx = np.argsort(-np.abs(pc1))[:10]

    out_dir = Path("artifacts")
    out_dir.mkdir(exist_ok=True)

    summary = {
        "generations": n_gens,
        "final_rep_count": X_final.shape[0],
        "dim": X_final.shape[1],
        "pairwise_corr": C.tolist(),
        "dist_to_mean": dists.tolist(),
        "pc1_top_indices": top_idx.tolist(),
        "pc1_top_loadings": pc1[top_idx].tolist(),
    }

    (out_dir / "poc_5x3_analysis.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Text summary
    txt = []
    txt.append(f"generations: {n_gens}")
    txt.append("\nFinal reps scores:")
    for i, s in enumerate(rep_scores):
        txt.append(f" rep{i+1}: score={s:.6f} dist_to_mean={dists[i]:.6f}")

    txt.append("\nPairwise correlation matrix:")
    for row in C:
        txt.append("  " + ", ".join([f"{v:.4f}" for v in row]))

    txt.append("\nTop PC1 loadings (index: loading):")
    for idx, ld in zip(top_idx, pc1[top_idx]):
        txt.append(f"  {idx}: {ld:.6f}")

    (out_dir / "poc_5x3_analysis.txt").write_text("\n".join(txt), encoding="utf-8")

    # Plots
    try:
        # PCA scatter of trailing reps
        fig, ax = plt.subplots(figsize=(6, 5))
        labels = np.array(trailing_labels)
        colors = ["C0" if l == "rep1" else ("C1" if l == "rep2" else "C2") for l in labels]
        ax.scatter(proj[:, 0], proj[:, 1], c=colors, alpha=0.8)
        for i, txtlbl in enumerate(labels):
            if i % max(1, len(labels)//20) == 0:
                ax.annotate(txtlbl, (proj[i, 0], proj[i, 1]), fontsize=8)
        ax.set_xlabel("PC1")
        ax.set_ylabel("PC2")
        ax.set_title("Trailing reps PCA (last %d gens)" % last_k)
        fig.tight_layout()
        fig.savefig(out_dir / "poc_5x3_pca_scatter.png")
        plt.close(fig)

        # Heatmap of correlations across trailing reps
        # compute pairwise corr matrix for trailing reps
        Tc_corr = np.corrcoef(T)
        fig, ax = plt.subplots(figsize=(6, 5))
        im = ax.imshow(Tc_corr, cmap="viridis", vmin=-1, vmax=1)
        ax.set_title("Pairwise correlation (trailing reps)")
        fig.colorbar(im, ax=ax)
        fig.tight_layout()
        fig.savefig(out_dir / "poc_5x3_rep_corr_heatmap.png")
        plt.close(fig)
    except Exception as e:
        print("Plotting failed:", e)

    print("Wrote:", out_dir / "poc_5x3_analysis.json", out_dir / "poc_5x3_analysis.txt")


if __name__ == "__main__":
    main()
