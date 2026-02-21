from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .map_kernel_state_manager import DEFAULT_LOG_PATH, DEFAULT_STATE_PATH, load_state

HEATMAP_MODES = [
    "stabilize",
    "exploration",
    "converge",
    "grow",
    "continue",
    "early_stop",
    "local_priority",
    "clarify",
    "other",
]


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _parse_date(ts: str) -> str:
    if not ts:
        return ""
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return d.astimezone(timezone.utc).date().isoformat()
    except ValueError:
        return ""


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def _normalize_mode(v: Any) -> str:
    s = str(v or "").strip()
    if s in HEATMAP_MODES:
        return s
    return "other"


def build_zero_api_daily_stats(
    *,
    log_path: Path | None = None,
    state_path: Path | None = None,
    output_json: Path | None = None,
    target_date: str | None = None,
) -> Path:
    lp = log_path or DEFAULT_LOG_PATH
    sp = state_path or DEFAULT_STATE_PATH
    out = output_json or Path("no_stall/map_kernel/zero_api_daily_stats.json")
    out.parent.mkdir(parents=True, exist_ok=True)

    day = target_date or datetime.now(timezone.utc).date().isoformat()
    rows = _read_jsonl(lp)

    total = 0
    match = 0
    confidence_sum = 0.0
    high_conf = 0
    divergence = Counter()
    heatmap: Dict[str, Dict[str, int]] = {r: {c: 0 for c in HEATMAP_MODES} for r in HEATMAP_MODES}

    for rec in rows:
        inp = rec.get("input", {}) if isinstance(rec.get("input"), dict) else {}
        outp = rec.get("output", {}) if isinstance(rec.get("output"), dict) else {}
        ts = str(inp.get("timestamp", ""))
        if _parse_date(ts) != day:
            continue

        cmpv = outp.get("zero_api_comparison", {}) if isinstance(outp.get("zero_api_comparison"), dict) else {}
        zcore = outp.get("zero_api_core", {}) if isinstance(outp.get("zero_api_core"), dict) else {}
        kn = _normalize_mode(cmpv.get("kernel_next_mode", ""))
        zn = _normalize_mode(cmpv.get("zero_api_next_mode", ""))
        if not kn and not zn:
            continue
        total += 1
        heatmap[kn][zn] += 1
        if bool(cmpv.get("match")):
            match += 1
        else:
            divergence[f"{kn}\u2192{zn}"] += 1

        conf = _safe_float(zcore.get("confidence"), 0.0)
        confidence_sum += conf
        if conf >= 0.7:
            high_conf += 1

    st = load_state(sp)
    laws = st.get("laws", {}) if isinstance(st, dict) else {}
    kernel_law_weights = {
        "drift_correction": _safe_float((laws.get("drift_correction_law") or {}).get("weight"), 0.0),
        "consistency": _safe_float((laws.get("consistency_law") or {}).get("weight"), 0.0),
        "mode_selection": _safe_float((laws.get("mode_selection_law") or {}).get("weight"), 0.0),
    }
    top_pattern = divergence.most_common(1)[0][0] if divergence else ""
    payload = {
        "date": day,
        "total": total,
        "match": match,
        "match_rate": (match / total) if total > 0 else 0.0,
        "divergence_patterns": dict(divergence),
        "divergence_heatmap": heatmap,
        "top_pattern": top_pattern,
        "kernel_law_weights": kernel_law_weights,
        "zero_api_summary": {
            "avg_confidence": (confidence_sum / total) if total > 0 else 0.0,
            "high_confidence_cases": high_conf,
        },
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--log-path", default=str(DEFAULT_LOG_PATH))
    p.add_argument("--state-path", default=str(DEFAULT_STATE_PATH))
    p.add_argument("--output-json", default="no_stall/map_kernel/zero_api_daily_stats.json")
    p.add_argument("--date", default="")
    args = p.parse_args()
    out = build_zero_api_daily_stats(
        log_path=Path(args.log_path),
        state_path=Path(args.state_path),
        output_json=Path(args.output_json),
        target_date=args.date or None,
    )
    print(f"zero_api_daily_stats={out}")


if __name__ == "__main__":
    main()
