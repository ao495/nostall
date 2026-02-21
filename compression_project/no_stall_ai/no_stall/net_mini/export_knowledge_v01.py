from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple


DRIFT_MAX = 0.35
CONFIDENCE_MIN = 0.60
CLAIM_MIN_LEN = 12


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _read_json(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _iter_entries(obj: Any) -> Iterable[Dict[str, Any]]:
    if isinstance(obj, list):
        for x in obj:
            if isinstance(x, dict):
                yield x
        return
    if isinstance(obj, dict):
        entries = obj.get("entries")
        if isinstance(entries, list):
            for x in entries:
                if isinstance(x, dict):
                    yield x
            return
        # single entry fallback
        yield obj


def _looks_like_parallel_output_entry(entry: Dict[str, Any]) -> bool:
    return (
        isinstance(entry, dict)
        and isinstance(entry.get("meta"), dict)
        and "claim" in entry
        and "patterns" in entry
        and "rationale" in entry
    )


def _normalize_pattern(p: Dict[str, Any]) -> Dict[str, Any]:
    structure = p.get("structure", [])
    if not isinstance(structure, list):
        structure = []
    return {
        "name": str(p.get("name", "")).strip(),
        "structure": [str(x).strip() for x in structure if str(x).strip()],
        "example": str(p.get("example", "")).strip(),
    }


def _pattern_key(p: Dict[str, Any]) -> str:
    structure = p.get("structure", []) if isinstance(p.get("structure"), list) else []
    return f"{str(p.get('name', '')).strip()}|{'/'.join(str(x) for x in structure)}"


def _normalize_raw_entry(entry: Dict[str, Any]) -> Dict[str, Any]:
    core = entry.get("core", {}) if isinstance(entry.get("core"), dict) else {}
    meta = entry.get("meta", {}) if isinstance(entry.get("meta"), dict) else {}
    # v0.1 compatibility:
    # - nested (core/meta) from old flow
    # - top-level (claim/patterns/rationale/meta) from parallel_outputs.json
    if not core:
        core = {
            "claim": entry.get("claim", ""),
            "rationale": entry.get("rationale", []),
            "patterns": entry.get("patterns", []),
            "counter_examples": entry.get("counter_examples", []),
        }
    if not meta:
        meta = {
            "drift_score": entry.get("drift_score", None),
            "confidence": entry.get("confidence", None),
            "novelty_score": entry.get("novelty_score", 0.5),
            "timestamp": entry.get("timestamp", None),
            "source": entry.get("source", "net_mini_parallel"),
        }

    patterns_raw = core.get("patterns", [])
    patterns: List[Dict[str, Any]] = []
    if isinstance(patterns_raw, list):
        for p in patterns_raw:
            if isinstance(p, dict):
                patterns.append(_normalize_pattern(p))

    rationale = core.get("rationale", [])
    if not isinstance(rationale, list):
        rationale = []

    counter_examples = core.get("counter_examples", [])
    if not isinstance(counter_examples, list):
        counter_examples = []

    topic = str(entry.get("topic", "")).strip()
    domain = str(entry.get("domain", "concept")).strip() or "concept"
    claim = str(core.get("claim", "")).strip()
    return {
        "topic": topic,
        "domain": domain,
        "core": {
            "claim": claim,
            "rationale": [str(x).strip() for x in rationale if str(x).strip()],
            "patterns": patterns,
            "counter_examples": [str(x).strip() for x in counter_examples if str(x).strip()],
        },
        "meta": {
            "drift_score": _to_float(meta.get("drift_score", 1.0), 1.0),
            "confidence": _to_float(meta.get("confidence", 0.0), 0.0),
            "novelty_score": _to_float(meta.get("novelty_score", 0.5), 0.5),
            "timestamp": str(meta.get("timestamp", entry.get("timestamp", _now_iso()))),
            "source": str(meta.get("source", "net_mini_parallel")).strip() or "net_mini_parallel",
        },
    }


def _valid_for_export(e: Dict[str, Any]) -> bool:
    claim = str(e.get("core", {}).get("claim", ""))
    patterns = e.get("core", {}).get("patterns", [])
    drift = _to_float(e.get("meta", {}).get("drift_score", 1.0), 1.0)
    conf = _to_float(e.get("meta", {}).get("confidence", 0.0), 0.0)
    return (
        drift <= DRIFT_MAX
        and conf >= CONFIDENCE_MIN
        and len(claim) >= CLAIM_MIN_LEN
        and isinstance(patterns, list)
        and len(patterns) >= 1
    )


def _most_frequent(values: List[str], default: str = "") -> str:
    vals = [v for v in values if v]
    if not vals:
        return default
    return Counter(vals).most_common(1)[0][0]


def _merge_patterns_majority(group: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    all_patterns: Dict[str, Tuple[Dict[str, Any], int]] = {}
    for g in group:
        for p in g.get("core", {}).get("patterns", []):
            if not isinstance(p, dict):
                continue
            key = _pattern_key(p)
            if key not in all_patterns:
                all_patterns[key] = (p, 1)
            else:
                all_patterns[key] = (all_patterns[key][0], all_patterns[key][1] + 1)

    votes_needed = max(1, math.ceil(len(group) / 2.0))
    out: List[Dict[str, Any]] = []
    for _k, (pattern, votes) in all_patterns.items():
        if votes >= votes_needed:
            out.append(pattern)
    return out


def consolidate_parallel_outputs(raw_outputs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    normalized = [_normalize_raw_entry(x) for x in raw_outputs]
    filtered = [x for x in normalized if _valid_for_export(x)]
    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for e in filtered:
        claim = str(e.get("core", {}).get("claim", "")).strip()
        domain = str(e.get("domain", "concept")).strip() or "concept"
        grouped[(domain, claim)].append(e)

    consolidated: List[Dict[str, Any]] = []
    for (domain, claim), group in grouped.items():
        votes = len(group)
        if votes < 3:
            # v0.1: require at least 3/5-ish support
            continue

        drift_values = [_to_float(g.get("meta", {}).get("drift_score", 1.0), 1.0) for g in group]
        conf_values = [_to_float(g.get("meta", {}).get("confidence", 0.0), 0.0) for g in group]
        drift = sum(drift_values) / float(max(1, len(drift_values)))
        conf = sum(conf_values) / float(max(1, len(conf_values)))
        if drift > DRIFT_MAX:
            continue

        topic = _most_frequent([str(g.get("topic", "")).strip() for g in group], default="general")
        rationale_pool: List[str] = []
        for g in group:
            rationale_pool.extend(g.get("core", {}).get("rationale", []))
        rationale = list(dict.fromkeys([r for r in rationale_pool if r]))
        patterns = _merge_patterns_majority(group)
        if not patterns:
            continue

        novelty_values = [_to_float(g.get("meta", {}).get("novelty_score", 0.0), 0.0) for g in group]
        novelty = sum(novelty_values) / float(max(1, len(novelty_values)))
        consolidated.append(
            {
                "topic": topic,
                "domain": domain,
                "core": {
                    "claim": claim,
                    "rationale": rationale,
                    "patterns": patterns,
                    "counter_examples": [],
                },
                "meta": {
                    "drift_score": drift,
                    "novelty_score": novelty,
                    "confidence": conf,
                    "source": "net_mini_parallel",
                    "mini_votes": votes,
                    "timestamp": _now_iso(),
                },
            }
        )
    return consolidated


def export_knowledge_v01(*, input_json: Path, output_json: Path, log_json: Path) -> Dict[str, Any]:
    raw = _read_json(input_json)
    entries = list(_iter_entries(raw))
    if entries and all(_looks_like_parallel_output_entry(e) for e in entries):
        # Input already canonicalized by build_parallel_outputs_v01.
        # Normalize and keep only basic quality gates.
        consolidated = []
        for e in entries:
            n = _normalize_raw_entry(e)
            if _valid_for_export(n):
                consolidated.append(n)
    else:
        consolidated = consolidate_parallel_outputs(entries)

    if consolidated:
        payload = {"entries": consolidated}
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        # empty のときは古い出力を消して safe-skip を誘発
        if output_json.exists():
            output_json.unlink()

    log_payload = {
        "version": "v0.1",
        "timestamp": _now_iso(),
        "input_path": str(input_json),
        "output_path": str(output_json),
        "input_entries": len(entries),
        "exported_entries": len(consolidated),
        "status": "ok" if consolidated else "skipped_empty",
    }
    _write_json(log_json, log_payload)
    return log_payload


def main() -> None:
    p = argparse.ArgumentParser(description="Export net-mini knowledge canonical entries (v0.1).")
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--log", required=True)
    args = p.parse_args()

    res = export_knowledge_v01(
        input_json=Path(args.input),
        output_json=Path(args.output),
        log_json=Path(args.log),
    )
    print(f"net_mini_knowledge_export_status={res['status']}")
    print(f"net_mini_knowledge_exported_entries={res['exported_entries']}")


if __name__ == "__main__":
    main()
