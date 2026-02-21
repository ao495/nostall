from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import median, pvariance
from typing import Any, Dict, List


DEFAULT_KERNEL_STATE_PATH = Path("no_stall/map_kernel/map_kernel_state.json")
DEFAULT_ZERO_API_DAILY_PATH = Path("no_stall/map_kernel/zero_api_daily_stats.json")
DEFAULT_REASONER_DAILY_PATH = Path("no_stall/research/reasoner_daily_report.json")
DEFAULT_ROLE_IMPACT_PATH = Path("no_stall/map_kernel/mini_role_impact_data.json")
DEFAULT_REVISION_DECISION_PATH = Path("no_stall/map_kernel/kernel_revision_decision.json")
DEFAULT_REVISION_APPLY_PATH = Path("no_stall/map_kernel/kernel_revision_apply_result.json")
DEFAULT_ATTRACTOR_DATA_PATH = Path("no_stall/map_kernel/attractor_dashboard_data.json")
DEFAULT_HISTORY_PATH = Path("no_stall/map_kernel/kernel_longitudinal_history.jsonl")
DEFAULT_OUTPUT_PATH = Path("no_stall/map_kernel/kernel_longitudinal_stats.json")


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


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


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else "")
    path.write_text(body, encoding="utf-8")


def _extract_drift_metrics(reasoner_daily: Dict[str, Any]) -> Dict[str, float]:
    values: List[float] = []
    for key in ("drift_values", "drift_series", "drift_history", "recent_drift_values"):
        raw = reasoner_daily.get(key, [])
        if isinstance(raw, list):
            values.extend(_safe_float(x) for x in raw)

    if not values:
        # fallback to scalar fields
        for key in ("avg_drift", "drift_avg", "drift"):
            if key in reasoner_daily:
                values.append(_safe_float(reasoner_daily.get(key), 0.0))
                break

    if not values:
        return {"median": 0.0, "variance": 0.0}

    return {
        "median": float(median(values)),
        "variance": float(pvariance(values)) if len(values) >= 2 else 0.0,
    }


def _extract_role_ratios(role_impact: Dict[str, Any]) -> Dict[str, float]:
    rs = role_impact.get("role_summary", {})
    rs = rs if isinstance(rs, dict) else {}
    explorer = _safe_int((rs.get("explorer") or {}).get("count"), 0)
    stabilizer = _safe_int((rs.get("stabilizer") or {}).get("count"), 0)
    evaluator = _safe_int((rs.get("evaluator") or {}).get("count"), 0)
    total = max(1, explorer + stabilizer + evaluator)
    return {
        "explorer": explorer / total,
        "stabilizer": stabilizer / total,
        "evaluator": evaluator / total,
    }


def _extract_revision_metrics(decision: Dict[str, Any], apply_result: Dict[str, Any]) -> Dict[str, float]:
    dec = str(decision.get("decision", "")).strip().lower()
    applied = bool(apply_result.get("applied", False))
    return {
        "applied": 1.0 if applied else 0.0,
        "approved": 1.0 if dec == "approve" else 0.0,
        "rejected": 1.0 if dec == "reject" else 0.0,
        "held": 1.0 if dec == "hold" else 0.0,
    }


def _extract_law_weights(kernel_state: Dict[str, Any]) -> Dict[str, float]:
    laws = kernel_state.get("laws", {})
    laws = laws if isinstance(laws, dict) else {}
    out: Dict[str, float] = {}
    for name in ("drift_correction_law", "consistency_law", "mode_selection_law"):
        out[name] = _safe_float((laws.get(name) or {}).get("weight"), 0.0)
    return out


def build_kernel_longitudinal_stats(
    *,
    kernel_state_path: Path | None = None,
    zero_api_daily_path: Path | None = None,
    reasoner_daily_path: Path | None = None,
    role_impact_path: Path | None = None,
    revision_decision_path: Path | None = None,
    revision_apply_path: Path | None = None,
    attractor_data_path: Path | None = None,
    history_path: Path | None = None,
    output_json: Path | None = None,
    window_days: int = 7,
) -> Path:
    ks = _read_json(kernel_state_path or DEFAULT_KERNEL_STATE_PATH)
    za = _read_json(zero_api_daily_path or DEFAULT_ZERO_API_DAILY_PATH)
    rd = _read_json(reasoner_daily_path or DEFAULT_REASONER_DAILY_PATH)
    ri = _read_json(role_impact_path or DEFAULT_ROLE_IMPACT_PATH)
    kd = _read_json(revision_decision_path or DEFAULT_REVISION_DECISION_PATH)
    ka = _read_json(revision_apply_path or DEFAULT_REVISION_APPLY_PATH)
    ad = _read_json(attractor_data_path or DEFAULT_ATTRACTOR_DATA_PATH)

    day = datetime.now(timezone.utc).date().isoformat()
    snapshot = {
        "date": day,
        "law_weights": _extract_law_weights(ks),
        "zero_api_match_rate": _safe_float(za.get("match_rate"), 0.0),
        "drift": _extract_drift_metrics(rd),
        "role_ratios": _extract_role_ratios(ri),
        "revision": _extract_revision_metrics(kd, ka),
        "attractor": str(ad.get("attractor", "stability")),
    }

    hist_path = history_path or DEFAULT_HISTORY_PATH
    hist = _read_jsonl(hist_path)
    # replace same date snapshot
    hist = [h for h in hist if str(h.get("date", "")) != day]
    hist.append(snapshot)
    hist.sort(key=lambda x: str(x.get("date", "")))
    if window_days > 0:
        hist = hist[-window_days:]
    _write_jsonl(hist_path, hist)

    # Build timelines
    dates = [str(h.get("date", "")) for h in hist]
    law_weights = {
        "drift_correction_law": [ _safe_float((h.get("law_weights") or {}).get("drift_correction_law"), 0.0) for h in hist ],
        "consistency_law": [ _safe_float((h.get("law_weights") or {}).get("consistency_law"), 0.0) for h in hist ],
        "mode_selection_law": [ _safe_float((h.get("law_weights") or {}).get("mode_selection_law"), 0.0) for h in hist ],
    }
    zero_api_match_rate = [_safe_float(h.get("zero_api_match_rate"), 0.0) for h in hist]
    drift = {
        "median": [_safe_float((h.get("drift") or {}).get("median"), 0.0) for h in hist],
        "variance": [_safe_float((h.get("drift") or {}).get("variance"), 0.0) for h in hist],
    }
    role_ratios = {
        "explorer": [_safe_float((h.get("role_ratios") or {}).get("explorer"), 0.0) for h in hist],
        "stabilizer": [_safe_float((h.get("role_ratios") or {}).get("stabilizer"), 0.0) for h in hist],
        "evaluator": [_safe_float((h.get("role_ratios") or {}).get("evaluator"), 0.0) for h in hist],
    }
    revision = {
        "applied": [_safe_float((h.get("revision") or {}).get("applied"), 0.0) for h in hist],
        "approved": [_safe_float((h.get("revision") or {}).get("approved"), 0.0) for h in hist],
        "rejected": [_safe_float((h.get("revision") or {}).get("rejected"), 0.0) for h in hist],
        "held": [_safe_float((h.get("revision") or {}).get("held"), 0.0) for h in hist],
    }
    attractor_sequence = [str(h.get("attractor", "stability")) for h in hist]

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "window_days": window_days,
        "dates": dates,
        "law_weights": law_weights,
        "zero_api_match_rate": zero_api_match_rate,
        "drift": drift,
        "role_ratios": role_ratios,
        "revision": revision,
        "attractor_sequence": attractor_sequence,
        "history_count": len(hist),
    }

    out = output_json or DEFAULT_OUTPUT_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Build C9 kernel longitudinal (7-day) stats.")
    p.add_argument("--kernel-state-path", default=str(DEFAULT_KERNEL_STATE_PATH))
    p.add_argument("--zero-api-daily-path", default=str(DEFAULT_ZERO_API_DAILY_PATH))
    p.add_argument("--reasoner-daily-path", default=str(DEFAULT_REASONER_DAILY_PATH))
    p.add_argument("--role-impact-path", default=str(DEFAULT_ROLE_IMPACT_PATH))
    p.add_argument("--revision-decision-path", default=str(DEFAULT_REVISION_DECISION_PATH))
    p.add_argument("--revision-apply-path", default=str(DEFAULT_REVISION_APPLY_PATH))
    p.add_argument("--attractor-data-path", default=str(DEFAULT_ATTRACTOR_DATA_PATH))
    p.add_argument("--history-path", default=str(DEFAULT_HISTORY_PATH))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    p.add_argument("--window-days", type=int, default=7)
    args = p.parse_args()
    out = build_kernel_longitudinal_stats(
        kernel_state_path=Path(args.kernel_state_path),
        zero_api_daily_path=Path(args.zero_api_daily_path),
        reasoner_daily_path=Path(args.reasoner_daily_path),
        role_impact_path=Path(args.role_impact_path),
        revision_decision_path=Path(args.revision_decision_path),
        revision_apply_path=Path(args.revision_apply_path),
        attractor_data_path=Path(args.attractor_data_path),
        history_path=Path(args.history_path),
        output_json=Path(args.output_json),
        window_days=max(1, args.window_days),
    )
    print(f"kernel_longitudinal_stats={out}")


if __name__ == "__main__":
    main()
