"""Compare before/after routing scores to quantify lineage tie-breaker impact."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def _extract_scores_from_obj(obj: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not isinstance(obj, dict):
        return []

    # Case 1: direct record list wrapper
    if isinstance(obj.get("all_scores"), list):
        return list(obj.get("all_scores", []))

    # Case 2: full dispatch response
    par = obj.get("_parallel", {})
    if isinstance(par, dict) and isinstance(par.get("all_scores"), list):
        return list(par.get("all_scores", []))

    # Case 3: single candidate row
    if "mini_id" in obj and ("final_score" in obj or "score_after" in obj):
        return [obj]

    return []


def _load_scores(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"input not found: {path}")

    text = _read_text(path)
    if not text:
        return []

    # JSON array/object
    if text.startswith("{") or text.startswith("["):
        data = json.loads(text)
        if isinstance(data, list):
            rows: List[Dict[str, Any]] = []
            for item in data:
                if isinstance(item, dict):
                    rows.extend(_extract_scores_from_obj(item))
            return rows
        if isinstance(data, dict):
            return _extract_scores_from_obj(data)
        return []

    # JSONL
    out: List[Dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            out.extend(_extract_scores_from_obj(obj))
    return out


def _rank_map(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    sortable: List[Dict[str, Any]] = []
    for r in rows:
        mini_id = str(r.get("mini_id", "")).strip()
        if not mini_id:
            continue
        sortable.append(
            {
                "mini_id": mini_id,
                "final_score": _safe_float(r.get("final_score"), _safe_float(r.get("score_after"), 0.0)),
            }
        )
    sortable.sort(key=lambda x: x["final_score"], reverse=True)
    return {row["mini_id"]: idx + 1 for idx, row in enumerate(sortable)}


def build_report(
    before_rows: List[Dict[str, Any]],
    after_rows: List[Dict[str, Any]],
    lineage_factor: float | None,
) -> Dict[str, Any]:
    before_map: Dict[str, Dict[str, Any]] = {}
    after_map: Dict[str, Dict[str, Any]] = {}

    for r in before_rows:
        mini_id = str(r.get("mini_id", "")).strip()
        if mini_id:
            before_map[mini_id] = r
    for r in after_rows:
        mini_id = str(r.get("mini_id", "")).strip()
        if mini_id:
            after_map[mini_id] = r

    rank_before = _rank_map(before_rows)
    rank_after = _rank_map(after_rows)
    ids = sorted(set(before_map.keys()) | set(after_map.keys()))

    rows: List[Dict[str, Any]] = []
    for mini_id in ids:
        b = before_map.get(mini_id, {})
        a = after_map.get(mini_id, {})
        score_before = _safe_float(b.get("final_score"), _safe_float(b.get("score_before"), 0.0))
        score_after = _safe_float(a.get("final_score"), _safe_float(a.get("score_after"), 0.0))
        lineage_score = _safe_float(a.get("lineage_score"), _safe_float(b.get("lineage_score"), 0.0))
        rb = int(rank_before.get(mini_id, 0))
        ra = int(rank_after.get(mini_id, 0))
        shift = (rb - ra) if (rb and ra) else 0
        rows.append(
            {
                "mini_id": mini_id,
                "score_before": round(score_before, 6),
                "score_after": round(score_after, 6),
                "delta": round(score_after - score_before, 6),
                "rank_before": rb,
                "rank_after": ra,
                "rank_shift": shift,
                "lineage_score": round(lineage_score, 6),
                "lineage_factor": lineage_factor if lineage_factor is not None else None,
                "lineage_effect_estimate": (
                    round((lineage_factor * lineage_score), 6) if lineage_factor is not None else None
                ),
            }
        )

    impacted = [r for r in rows if abs(int(r.get("rank_shift", 0))) >= 1]
    positive = [r for r in impacted if int(r.get("rank_shift", 0)) > 0]
    negative = [r for r in impacted if int(r.get("rank_shift", 0)) < 0]
    deltas = [float(r["delta"]) for r in rows]

    return {
        "summary": {
            "candidates_compared": len(rows),
            "rank_changed_count": len(impacted),
            "rank_up_count": len(positive),
            "rank_down_count": len(negative),
            "delta_min": round(min(deltas), 6) if deltas else 0.0,
            "delta_max": round(max(deltas), 6) if deltas else 0.0,
            "delta_mean": round(sum(deltas) / len(deltas), 6) if deltas else 0.0,
            "lineage_factor": lineage_factor,
        },
        "top_rank_changes": sorted(impacted, key=lambda x: abs(int(x["rank_shift"])), reverse=True)[:20],
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare lineage tie-breaker effect between before/after score dumps.")
    parser.add_argument("--before", required=True, help="Before scores file (json/jsonl)")
    parser.add_argument("--after", required=True, help="After scores file (json/jsonl)")
    parser.add_argument("--out", default="no_stall/research/lineage_effect_report.json")
    parser.add_argument("--lineage-factor", type=float, default=None, help="Optional lineage factor for estimate")
    args = parser.parse_args()

    before_rows = _load_scores(Path(args.before))
    after_rows = _load_scores(Path(args.after))
    report = build_report(before_rows, after_rows, args.lineage_factor)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    s = report["summary"]
    print("=== Lineage Effect Comparison ===")
    print(f"candidates: {s['candidates_compared']}")
    print(f"rank_changed: {s['rank_changed_count']} (up={s['rank_up_count']}, down={s['rank_down_count']})")
    print(f"delta: min={s['delta_min']:.6f} max={s['delta_max']:.6f} mean={s['delta_mean']:.6f}")
    print(f"report: {out_path}")


if __name__ == "__main__":
    main()
