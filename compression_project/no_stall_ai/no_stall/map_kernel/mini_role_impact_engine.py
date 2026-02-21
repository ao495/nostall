from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_LOG_PATH = Path("no_stall/map_kernel/map_kernel_log.jsonl")
DEFAULT_OUTPUT_PATH = Path("no_stall/map_kernel/mini_role_impact_data.json")
ROLES = ["explorer", "stabilizer", "evaluator", "unknown"]


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _safe_str(v: Any, default: str = "") -> str:
    if v is None:
        return default
    return str(v)


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def _role_of(inp: Dict[str, Any]) -> str:
    r = _safe_str(inp.get("mini_role") or inp.get("role") or inp.get("specialization_role"), "unknown").lower()
    if r in {"explorer", "stabilizer", "evaluator"}:
        return r
    return "unknown"


def _mode_of(outp: Dict[str, Any]) -> str:
    cmpv = outp.get("zero_api_comparison", {}) if isinstance(outp.get("zero_api_comparison"), dict) else {}
    mode = _safe_str(cmpv.get("kernel_next_mode") or outp.get("next_mode"), "unknown")
    mode = mode.strip().lower()
    return mode or "unknown"


def build_mini_role_impact_data(
    *,
    log_path: Path | None = None,
    output_json: Path | None = None,
) -> Path:
    lp = log_path or DEFAULT_LOG_PATH
    out = output_json or DEFAULT_OUTPUT_PATH
    out.parent.mkdir(parents=True, exist_ok=True)

    role_mode: Dict[str, Dict[str, int]] = {r: defaultdict(int) for r in ROLES}
    role_law_weight: Dict[str, Dict[str, float]] = {r: defaultdict(float) for r in ROLES}
    role_stats: Dict[str, Dict[str, float]] = {
        r: {"count": 0.0, "drift_sum": 0.0, "match_count": 0.0} for r in ROLES
    }

    rows = _read_jsonl(lp)
    for rec in rows:
        inp = rec.get("input", {}) if isinstance(rec.get("input"), dict) else {}
        outp = rec.get("output", {}) if isinstance(rec.get("output"), dict) else {}
        role = _role_of(inp)
        mode = _mode_of(outp)
        role_mode[role][mode] += 1

        lb = outp.get("law_bias", {}) if isinstance(outp.get("law_bias"), dict) else {}
        for law, weight in lb.items():
            role_law_weight[role][_safe_str(law)] += _safe_float(weight, 0.0)

        role_stats[role]["count"] += 1
        role_stats[role]["drift_sum"] += _safe_float(inp.get("drift"), 0.0)
        cmpv = outp.get("zero_api_comparison", {}) if isinstance(outp.get("zero_api_comparison"), dict) else {}
        if bool(cmpv.get("match")):
            role_stats[role]["match_count"] += 1

    # finalize rates
    role_summary: Dict[str, Dict[str, float]] = {}
    for role, st in role_stats.items():
        c = max(1.0, st["count"])
        role_summary[role] = {
            "count": int(st["count"]),
            "avg_drift": st["drift_sum"] / c if st["count"] > 0 else 0.0,
            "match_rate": st["match_count"] / c if st["count"] > 0 else 0.0,
        }

    contributors = []
    for role, laws in role_law_weight.items():
        for law, score in laws.items():
            contributors.append({"role": role, "law": law, "score": round(float(score), 6)})
    contributors.sort(key=lambda x: x["score"], reverse=True)

    payload = {
        "role_kernel_mode_heatmap": {r: dict(v) for r, v in role_mode.items()},
        "role_law_weight_heatmap": {r: {k: round(float(v), 6) for k, v in d.items()} for r, d in role_law_weight.items()},
        "role_summary": role_summary,
        "top_contributors": contributors[:10],
        "total_records": len(rows),
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--log-path", default=str(DEFAULT_LOG_PATH))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    args = p.parse_args()
    out = build_mini_role_impact_data(log_path=Path(args.log_path), output_json=Path(args.output_json))
    print(f"mini_role_impact_data={out}")


if __name__ == "__main__":
    main()

