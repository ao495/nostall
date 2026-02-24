"""Extract post-shock windows from run_cycle artifacts.

Supports both:
- artifacts/ab_long_exp_k1_05/{A_linear,B_exp_1_05}
- artifacts/k_exp_sweep/k_x_x/{A_baseline,B_exp_x_x}
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASES = [
    ROOT / "artifacts" / "ab_long_exp_k1_05",
    ROOT / "artifacts" / "k_exp_sweep",
]


def _safe_float(value: Any, default: float | None = None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _iter_run_dirs(base_dir: Path) -> list[Path]:
    base_dir = base_dir.resolve()
    run_dirs: list[Path] = []
    for p in sorted(base_dir.rglob("run_cycle_1.json")):
        run_dirs.append(p.parent)
    return run_dirs


def _detect_shock_cycle(run_dir: Path) -> int | None:
    files = sorted(run_dir.glob("run_cycle_*.json"), key=lambda p: int(p.stem.split("_")[-1]))
    for fp in files:
        payload = _load_json(fp)
        row = payload.get("row", {}) if isinstance(payload, dict) else {}
        refine = row.get("zero_inference_refine_summary", {}) if isinstance(row, dict) else {}
        perturb = refine.get("perturbation", {}) if isinstance(refine, dict) else {}
        if isinstance(perturb, dict):
            kind = str(perturb.get("kind", "")).strip().lower()
            if kind not in {"mid_cycle_shock", "init_spike"}:
                continue
            cyc = perturb.get("cycle")
            if isinstance(cyc, int):
                return cyc
    return None


def _extract_cycle_row(run_dir: Path, cycle: int, group: str, shock_cycle: int) -> dict[str, Any] | None:
    fp = run_dir / f"run_cycle_{cycle}.json"
    if not fp.exists():
        return None
    payload = _load_json(fp)
    row = payload.get("row", {}) if isinstance(payload, dict) else {}
    if not isinstance(row, dict):
        return None

    refine = row.get("zero_inference_refine_summary", {})
    zero = row.get("zero_inference", {})
    sensors = zero.get("sensors", {}) if isinstance(zero, dict) else {}
    goal = row.get("goal_evolution", {})
    signals = goal.get("signals", {}) if isinstance(goal, dict) else {}
    forecast = signals.get("drift_forecast", {}) if isinstance(signals, dict) else {}

    return {
        "group": group,
        "cycle": cycle,
        "offset_from_shock": cycle - shock_cycle,
        "drift_after": _safe_float(refine.get("final_drift") if isinstance(refine, dict) else None),
        "drift_initial": _safe_float(refine.get("initial_drift") if isinstance(refine, dict) else None),
        "drift_delta": _safe_float(refine.get("drift_delta") if isinstance(refine, dict) else None),
        "sensor_drift": _safe_float(sensors.get("drift") if isinstance(sensors, dict) else None),
        "sensor_coherence": _safe_float(sensors.get("coherence") if isinstance(sensors, dict) else None),
        "sensor_stability": _safe_float(sensors.get("stability") if isinstance(sensors, dict) else None),
        "plan_score": _safe_float(row.get("plan_score")),
        "bias_correction": _safe_float(forecast.get("bias_correction") if isinstance(forecast, dict) else None),
        "law_influence": _safe_float(
            forecast.get("law_bias") if isinstance(forecast, dict) else signals.get("law_effect")
        ),
        "path": str(fp),
    }


def _extract_group(run_dir: Path, shock_cycle: int | None, window: int) -> dict[str, Any] | None:
    run_dir = run_dir.resolve()
    group = run_dir.relative_to(ROOT.resolve()).as_posix()
    sc = shock_cycle if shock_cycle is not None else _detect_shock_cycle(run_dir)
    if sc is None:
        return None

    rows: list[dict[str, Any]] = []
    for cyc in range(sc + 1, sc + window + 1):
        rec = _extract_cycle_row(run_dir, cyc, group, sc)
        if rec is not None:
            rows.append(rec)

    return {
        "group": group,
        "shock_cycle": sc,
        "window": window,
        "rows": rows,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_csv(path: Path, groups: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "group",
                "shock_cycle",
                "cycle",
                "offset_from_shock",
                "drift_after",
                "drift_initial",
                "drift_delta",
                "sensor_drift",
                "sensor_coherence",
                "sensor_stability",
                "plan_score",
                "bias_correction",
                "law_influence",
                "path",
            ]
        )
        for g in groups:
            sc = g.get("shock_cycle")
            for r in g.get("rows", []):
                w.writerow(
                    [
                        r.get("group"),
                        sc,
                        r.get("cycle"),
                        r.get("offset_from_shock"),
                        r.get("drift_after"),
                        r.get("drift_initial"),
                        r.get("drift_delta"),
                        r.get("sensor_drift"),
                        r.get("sensor_coherence"),
                        r.get("sensor_stability"),
                        r.get("plan_score"),
                        r.get("bias_correction"),
                        r.get("law_influence"),
                        r.get("path"),
                    ]
                )


def _write_markdown(path: Path, groups: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Post-Shock Window",
        "",
        "| group | shock_cycle | cycle | +offset | drift_after | sensor_drift | plan_score | bias_correction | law_influence |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for g in groups:
        sc = g.get("shock_cycle")
        for r in g.get("rows", []):
            lines.append(
                "| {group} | {sc} | {cycle} | {offset} | {drift_after} | {sensor_drift} | {plan_score} | {bias} | {law} |".format(
                    group=r.get("group"),
                    sc=sc,
                    cycle=r.get("cycle"),
                    offset=r.get("offset_from_shock"),
                    drift_after=r.get("drift_after"),
                    sensor_drift=r.get("sensor_drift"),
                    plan_score=r.get("plan_score"),
                    bias=r.get("bias_correction"),
                    law=r.get("law_influence"),
                )
            )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract post-shock windows from run_cycle outputs")
    parser.add_argument("--base-dir", action="append", default=[], help="Base artifacts dir (repeatable)")
    parser.add_argument("--shock-cycle", type=int, default=None, help="Override shock cycle for all groups")
    parser.add_argument("--window", type=int, default=5, help="Number of cycles after shock (default: 5)")
    parser.add_argument("--out-prefix", default="post_shock_window", help="Output file prefix")
    args = parser.parse_args()

    base_dirs = [Path(p).resolve() for p in args.base_dir] if args.base_dir else [p.resolve() for p in DEFAULT_BASES]
    run_dirs: list[Path] = []
    for b in base_dirs:
        if b.exists():
            run_dirs.extend(_iter_run_dirs(b))

    groups: list[dict[str, Any]] = []
    for run_dir in sorted(set(run_dirs)):
        res = _extract_group(run_dir, args.shock_cycle, args.window)
        if res is not None:
            groups.append(res)

    payload = {
        "window": args.window,
        "shock_cycle_override": args.shock_cycle,
        "groups": groups,
    }

    out_dir = ROOT / "artifacts"
    json_path = out_dir / f"{args.out_prefix}.json"
    csv_path = out_dir / f"{args.out_prefix}.csv"
    md_path = out_dir / f"{args.out_prefix}.md"
    _write_json(json_path, payload)
    _write_csv(csv_path, groups)
    _write_markdown(md_path, groups)

    print(f"Wrote {json_path}")
    print(f"Wrote {csv_path}")
    print(f"Wrote {md_path}")
    print(f"groups={len(groups)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
