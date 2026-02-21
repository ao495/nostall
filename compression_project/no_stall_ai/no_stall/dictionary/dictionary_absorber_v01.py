from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


QUALITY_THRESHOLD = 0.62
MAX_DRIFT_SCORE = 0.35
MIN_CLAIM_LEN = 12


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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
    out: List[Dict[str, Any]] = []
    try:
        for ln in path.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            try:
                obj = json.loads(ln)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                out.append(obj)
    except OSError:
        return []
    return out


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _normalize_patterns(patterns: Any) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    if not isinstance(patterns, list):
        return out
    for p in patterns:
        if not isinstance(p, dict):
            continue
        structure = p.get("structure", [])
        if not isinstance(structure, list):
            structure = []
        out.append(
            {
                "name": str(p.get("name", "")).strip(),
                "structure": [str(x).strip() for x in structure if str(x).strip()],
                "example": str(p.get("example", "")).strip(),
            }
        )
    return out


def normalize_network_output(entry: Dict[str, Any]) -> Dict[str, Any]:
    core = entry.get("core", {}) if isinstance(entry.get("core"), dict) else {}
    meta = entry.get("meta", {}) if isinstance(entry.get("meta"), dict) else {}
    out = {
        "source": str(entry.get("source", "unknown")),
        "timestamp": str(entry.get("timestamp", _now_iso())),
        "topic": str(entry.get("topic", "")).strip(),
        "domain": str(entry.get("domain", "concept")).strip() or "concept",
        "core": {
            "claim": str(core.get("claim", "")).strip(),
            "rationale": [str(x).strip() for x in (core.get("rationale", []) if isinstance(core.get("rationale"), list) else []) if str(x).strip()],
            "patterns": _normalize_patterns(core.get("patterns", [])),
            "counter_examples": [str(x).strip() for x in (core.get("counter_examples", []) if isinstance(core.get("counter_examples"), list) else []) if str(x).strip()],
        },
        "meta": {
            "drift_score": _to_float(meta.get("drift_score", 1.0), 1.0),
            "novelty_score": _to_float(meta.get("novelty_score", 0.0), 0.0),
            "confidence": _to_float(meta.get("confidence", 0.0), 0.0),
            "source_url": str(meta.get("source_url", "")).strip(),
        },
    }
    return out


def _pattern_strength(patterns: List[Dict[str, Any]]) -> float:
    if not patterns:
        return 0.0
    score = 0.0
    multi = len(patterns) >= 2
    for p in patterns:
        structure = p.get("structure", []) if isinstance(p.get("structure"), list) else []
        if len(structure) >= 3:
            score += 0.6
        elif len(structure) >= 1:
            score += 0.4
        if str(p.get("example", "")).strip():
            score += 0.2
        if str(p.get("name", "")).strip():
            score += 0.1
    score = score / float(max(1, len(patterns)))
    if multi:
        score += 0.1
    return max(0.0, min(1.0, score))


def compute_quality(entry: Dict[str, Any]) -> float:
    meta = entry.get("meta", {}) if isinstance(entry.get("meta"), dict) else {}
    core = entry.get("core", {}) if isinstance(entry.get("core"), dict) else {}
    pattern_strength = _pattern_strength(
        core.get("patterns", []) if isinstance(core.get("patterns"), list) else []
    )
    score = (
        0.35 * _to_float(meta.get("confidence", 0.0), 0.0)
        + 0.25 * _to_float(meta.get("novelty_score", 0.0), 0.0)
        + 0.20 * (1.0 - _to_float(meta.get("drift_score", 1.0), 1.0))
        + 0.20 * pattern_strength
    )
    return max(0.0, min(1.0, score))


def should_absorb(entry: Dict[str, Any]) -> Tuple[bool, str, float]:
    core = entry.get("core", {}) if isinstance(entry.get("core"), dict) else {}
    meta = entry.get("meta", {}) if isinstance(entry.get("meta"), dict) else {}
    claim = str(core.get("claim", ""))
    patterns = core.get("patterns", []) if isinstance(core.get("patterns"), list) else []
    drift = _to_float(meta.get("drift_score", 1.0), 1.0)
    if drift > MAX_DRIFT_SCORE:
        return False, "drift_too_high", 0.0
    if len(claim) < MIN_CLAIM_LEN:
        return False, "claim_too_short", 0.0
    if len(patterns) == 0:
        return False, "patterns_missing", 0.0
    q = compute_quality(entry)
    if q < QUALITY_THRESHOLD:
        return False, "quality_too_low", q
    return True, "ok", q


def _pattern_key(p: Dict[str, Any]) -> str:
    name = str(p.get("name", "")).strip()
    structure = p.get("structure", []) if isinstance(p.get("structure"), list) else []
    return f"{name}|{'/'.join(str(x) for x in structure)}"


def _detect_conflict(existing: Dict[str, Any], new_entry: Dict[str, Any]) -> bool:
    ex_core = existing.get("core", {}) if isinstance(existing.get("core"), dict) else {}
    nw_core = new_entry.get("core", {}) if isinstance(new_entry.get("core"), dict) else {}
    ex_claim = str(ex_core.get("claim", "")).strip()
    nw_claim = str(nw_core.get("claim", "")).strip()
    ex_counter = ex_core.get("counter_examples", []) if isinstance(ex_core.get("counter_examples"), list) else []
    nw_counter = nw_core.get("counter_examples", []) if isinstance(nw_core.get("counter_examples"), list) else []
    return nw_claim in [str(x) for x in ex_counter] or ex_claim in [str(x) for x in nw_counter]


def _least_common_abstraction(a: str, b: str) -> str:
    aa = a.split("-")
    bb = b.split("-")
    common: List[str] = []
    for x, y in zip(aa, bb):
        if x == y:
            common.append(x)
        else:
            break
    if not common:
        return ""
    return "-".join(common) + "-*"


def _merge_partial(existing: Dict[str, Any], new_entry: Dict[str, Any]) -> Dict[str, Any]:
    ex_core = existing.get("core", {}) if isinstance(existing.get("core"), dict) else {}
    nw_core = new_entry.get("core", {}) if isinstance(new_entry.get("core"), dict) else {}
    ex_patterns = ex_core.get("patterns", []) if isinstance(ex_core.get("patterns"), list) else []
    nw_patterns = nw_core.get("patterns", []) if isinstance(nw_core.get("patterns"), list) else []

    merged = list(ex_patterns)
    seen = {_pattern_key(p) for p in ex_patterns if isinstance(p, dict)}
    for p in nw_patterns:
        if not isinstance(p, dict):
            continue
        pk = _pattern_key(p)
        if pk not in seen:
            merged.append(p)
            seen.add(pk)

    # abstract merge node (v0.1 heuristic)
    names = [str(p.get("name", "")).strip() for p in merged if isinstance(p, dict) and str(p.get("name", "")).strip()]
    if len(names) >= 2:
        lca = _least_common_abstraction(names[0], names[1])
        if lca and all(str(p.get("name", "")).strip() != lca for p in merged if isinstance(p, dict)):
            merged.append({"name": lca, "structure": [], "example": ""})

    out = dict(existing)
    out_core = dict(ex_core)
    out_core["patterns"] = merged
    # merge counter examples unique
    ex_counter = ex_core.get("counter_examples", []) if isinstance(ex_core.get("counter_examples"), list) else []
    nw_counter = nw_core.get("counter_examples", []) if isinstance(nw_core.get("counter_examples"), list) else []
    merged_counter: List[str] = []
    for x in ex_counter + nw_counter:
        sx = str(x).strip()
        if sx and sx not in merged_counter:
            merged_counter.append(sx)
    out_core["counter_examples"] = merged_counter
    out["core"] = out_core
    return out


def absorb_entry(raw_entry: Dict[str, Any], *, dictionary_dir: Path) -> Dict[str, Any]:
    entry = normalize_network_output(raw_entry)
    ok, reason, quality_score = should_absorb(entry)
    domain = str(entry.get("domain", "concept"))
    buckets_dir = dictionary_dir / "knowledge_buckets"
    bucket_path = buckets_dir / f"{domain}.jsonl"
    patterns_path = dictionary_dir / "patterns" / f"{domain}_patterns.jsonl"
    meta_path = dictionary_dir / "dictionary_meta.json"
    conflict_log = dictionary_dir / "dictionary_conflict_log.jsonl"
    dictionary_dir.mkdir(parents=True, exist_ok=True)
    (dictionary_dir / "patterns").mkdir(parents=True, exist_ok=True)
    buckets_dir.mkdir(parents=True, exist_ok=True)

    if not ok:
        return {"status": "rejected", "reason": reason, "quality_score": quality_score}

    existing = _read_jsonl(bucket_path)
    new_claim = str(entry.get("core", {}).get("claim", ""))
    new_patterns = entry.get("core", {}).get("patterns", [])
    if not isinstance(new_patterns, list):
        new_patterns = []

    # conflict check first
    for ex in existing:
        if _detect_conflict(ex, entry):
            _append_jsonl(
                conflict_log,
                {
                    "timestamp": _now_iso(),
                    "domain": domain,
                    "reason": "logical_conflict",
                    "existing_claim": str(ex.get("core", {}).get("claim", "")),
                    "incoming_claim": new_claim,
                },
            )
            return {"status": "rejected", "reason": "logical_conflict", "quality_score": quality_score}

    # exact duplicate / partial merge
    updated_rows = list(existing)
    action = "absorbed_new"
    for i, ex in enumerate(existing):
        ex_claim = str(ex.get("core", {}).get("claim", ""))
        if ex_claim != new_claim:
            continue
        ex_patterns = ex.get("core", {}).get("patterns", [])
        if not isinstance(ex_patterns, list):
            ex_patterns = []
        ex_keys = {_pattern_key(p) for p in ex_patterns if isinstance(p, dict)}
        nw_keys = {_pattern_key(p) for p in new_patterns if isinstance(p, dict)}
        if nw_keys and nw_keys.issubset(ex_keys):
            return {"status": "skipped", "reason": "exact_duplicate", "quality_score": quality_score}
        updated_rows[i] = _merge_partial(ex, entry)
        action = "merged_partial"
        break
    else:
        # add new entry
        to_store = dict(entry)
        to_store["quality"] = {
            "score": quality_score,
            "confidence": _to_float(entry.get("meta", {}).get("confidence", 0.0), 0.0),
            "stability": 1.0 - _to_float(entry.get("meta", {}).get("drift_score", 1.0), 1.0),
            "novelty": _to_float(entry.get("meta", {}).get("novelty_score", 0.0), 0.0),
            "pattern_strength": _pattern_strength(new_patterns),
        }
        to_store["audit"] = {
            "absorbed_at": _now_iso(),
            "origin": "net_mini",
            "version": "v0.1",
        }
        updated_rows.append(to_store)

    # rewrite bucket
    bucket_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in updated_rows) + ("\n" if updated_rows else ""),
        encoding="utf-8",
    )

    # append patterns file
    for p in new_patterns:
        if isinstance(p, dict):
            _append_jsonl(
                patterns_path,
                {
                    "timestamp": _now_iso(),
                    "domain": domain,
                    "claim": new_claim,
                    "pattern": p,
                },
            )

    # update meta
    meta = _read_json(meta_path)
    if not meta:
        meta = {"version": "v0.1", "total_entries": 0, "domain_stats": {}, "updated_at": _now_iso()}
    meta["updated_at"] = _now_iso()
    domain_stats = meta.get("domain_stats", {}) if isinstance(meta.get("domain_stats"), dict) else {}
    domain_rows = _read_jsonl(bucket_path)
    domain_stats[domain] = {
        "entries": len(domain_rows),
        "avg_quality": (
            sum(_to_float(r.get("quality", {}).get("score", 0.0), 0.0) for r in domain_rows if isinstance(r, dict))
            / float(max(1, len(domain_rows)))
        ),
    }
    meta["domain_stats"] = domain_stats
    meta["total_entries"] = sum(_to_float(v.get("entries", 0), 0) for v in domain_stats.values() if isinstance(v, dict))
    _write_json(meta_path, meta)

    return {"status": action, "reason": "ok", "quality_score": quality_score}

