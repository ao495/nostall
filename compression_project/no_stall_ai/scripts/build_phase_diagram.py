"""Build a combined phase diagram from fatigue sweep outputs.

Inputs:
  - artifacts/fatigue/fatigue_curve_matrix.csv
  - artifacts/fatigue_refine/fatigue_refine_matrix.csv (optional)

Outputs:
  - artifacts/phase/phase_diagram_matrix.csv
  - artifacts/phase/phase_diagram.png
  - artifacts/phase/phase_boundaries.csv
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
PHASE_DIR = ROOT / "artifacts" / "phase"
BASE_CSV = ROOT / "artifacts" / "fatigue" / "fatigue_curve_matrix.csv"
REFINE_CSV = ROOT / "artifacts" / "fatigue_refine" / "fatigue_refine_matrix.csv"


def _read_csv(path: Path) -> Dict[Tuple[float, float], Tuple[int, float]]:
    rows: Dict[Tuple[float, float], Tuple[int, float]] = {}
    if not path.exists():
        return rows
    with path.open(encoding="utf-8") as fp:
        for row in csv.DictReader(fp):
            p = float(row["perturb"])
            k = float(row["k"])
            rd = int(float(row["re_divergence_count"]))
            dm = float(row["distance_mean"])
            rows[(p, k)] = (rd, dm)
    return rows


def main() -> int:
    PHASE_DIR.mkdir(parents=True, exist_ok=True)

    # Base data first, then refined points override duplicates.
    merged = _read_csv(BASE_CSV)
    merged.update(_read_csv(REFINE_CSV))

    if not merged:
        raise SystemExit("No fatigue data found.")

    points = sorted(merged.items(), key=lambda x: (x[0][0], x[0][1]))

    matrix_csv = PHASE_DIR / "phase_diagram_matrix.csv"
    with matrix_csv.open("w", newline="", encoding="utf-8") as fp:
        w = csv.writer(fp)
        w.writerow(["perturb", "k", "re_divergence_count", "distance_mean"])
        for (p, k), (rd, dm) in points:
            w.writerow([p, k, rd, dm])

    # Boundary estimate per perturb: stable_max / unstable_min
    by_perturb: Dict[float, list[Tuple[float, int, float]]] = {}
    for (p, k), (rd, dm) in points:
        by_perturb.setdefault(p, []).append((k, rd, dm))

    boundaries_csv = PHASE_DIR / "phase_boundaries.csv"
    with boundaries_csv.open("w", newline="", encoding="utf-8") as fp:
        w = csv.writer(fp)
        w.writerow(["perturb", "stable_max_k", "unstable_min_k"])
        for p in sorted(by_perturb):
            series = sorted(by_perturb[p], key=lambda x: x[0])
            stable = [k for k, rd, _ in series if rd == 0]
            unstable = [k for k, rd, _ in series if rd > 0]
            w.writerow(
                [
                    p,
                    max(stable) if stable else "",
                    min(unstable) if unstable else "",
                ]
            )

    # Figure: stable/unstable scatter with distance as alpha.
    fig, ax = plt.subplots(figsize=(8, 5))
    max_dm = max(dm for _, (_, dm) in points)
    min_dm = min(dm for _, (_, dm) in points)
    span = max(max_dm - min_dm, 1e-9)

    for (p, k), (rd, dm) in points:
        # Lower distance = more opaque marker.
        score = 1.0 - ((dm - min_dm) / span)
        alpha = 0.35 + 0.65 * score
        color = "tab:green" if rd == 0 else "tab:red"
        marker = "s" if rd == 0 else "x"
        ax.scatter(k, p, c=color, marker=marker, s=80, alpha=alpha)

    ax.set_xlabel("k")
    ax.set_ylabel("perturb")
    ax.set_title("NoStall Phase Diagram (green=stable, red=unstable)")
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    fig.savefig(PHASE_DIR / "phase_diagram.png", dpi=160)

    print(f"Wrote {matrix_csv}")
    print(f"Wrote {boundaries_csv}")
    print(f"Wrote {PHASE_DIR / 'phase_diagram.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
