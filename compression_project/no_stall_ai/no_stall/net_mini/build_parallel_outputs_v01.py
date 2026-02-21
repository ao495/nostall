from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple
import re
import math
import hashlib


DRIFT_MAX = 0.40
CONFIDENCE_MIN = 0.50
CLAIM_MIN_LEN = 10
CLAIM_SIMILARITY_THRESHOLD = 0.75
EMBEDDING_SIMILARITY_THRESHOLD = 0.20
HYBRID_SIMILARITY_THRESHOLD = 0.20
SEMANTIC_INTEGRATION_DISTANCE_THRESHOLD = 0.18
SEMANTIC_INTEGRATION_MAX_STD = 0.35
DEFAULT_CONFIG_JSON = Path("no_stall/net_mini/config/parallel_thresholds_v031.json")
DEFAULT_HISTORY_JSONL = Path("no_stall/research/net_mini_outputs/parallel_outputs_history_v05.jsonl")
DEFAULT_INTEGRATION_TREE_JSON = Path("no_stall/research/net_mini_outputs/parallel_integration_tree_v051.json")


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


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, ensure_ascii=False)
    with path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def _load_parallel_thresholds(config_json: Path | None) -> Dict[str, float]:
    defaults = {
        "claim_similarity_threshold": float(CLAIM_SIMILARITY_THRESHOLD),
        "embedding_similarity_threshold": float(EMBEDDING_SIMILARITY_THRESHOLD),
        "hybrid_similarity_threshold": float(HYBRID_SIMILARITY_THRESHOLD),
        "semantic_integration_distance_threshold": float(SEMANTIC_INTEGRATION_DISTANCE_THRESHOLD),
        "semantic_integration_max_std": float(SEMANTIC_INTEGRATION_MAX_STD),
    }
    if config_json is None or (not config_json.exists()):
        return defaults
    try:
        raw = json.loads(config_json.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return defaults
    if not isinstance(raw, dict):
        return defaults
    out = dict(defaults)
    for key in defaults:
        if key in raw:
            out[key] = _to_float(raw.get(key), defaults[key])
    return out


def _iter_patterns(raw: Any) -> Iterable[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, Any]] = []
    for p in raw:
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


def _pattern_key(p: Dict[str, Any]) -> str:
    structure = p.get("structure", []) if isinstance(p.get("structure"), list) else []
    return f"{str(p.get('name', '')).strip()}|{'/'.join(str(x) for x in structure)}"


def _normalize_raw_entry(e: Dict[str, Any]) -> Dict[str, Any]:
    # v0.1 raw format uses top-level fields
    domain = str(e.get("domain", "")).strip()
    claim = str(e.get("claim", "")).strip()
    rationale_raw = e.get("rationale", [])
    rationale = [str(x).strip() for x in rationale_raw] if isinstance(rationale_raw, list) else []
    rationale = [x for x in rationale if x]
    patterns = list(_iter_patterns(e.get("patterns", [])))
    return {
        "domain": domain,
        "claim": claim,
        "rationale": rationale,
        "patterns": patterns,
        "drift_score": _to_float(e.get("drift_score", None), -1.0),
        "confidence": _to_float(e.get("confidence", None), -1.0),
        "timestamp": str(e.get("timestamp", _now_iso())).strip() or _now_iso(),
    }


def _merge_patterns_majority(group: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    counts: Dict[str, int] = {}
    keep: Dict[str, Dict[str, Any]] = {}
    for g in group:
        for p in g.get("patterns", []):
            if not isinstance(p, dict):
                continue
            key = _pattern_key(p)
            counts[key] = counts.get(key, 0) + 1
            keep[key] = p
    if not counts:
        return []
    top = max(counts.values())
    return [keep[k] for k, v in counts.items() if v == top]


def _merge_rationale(group: List[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for g in group:
        for r in g.get("rationale", []):
            s = str(r).strip()
            if s and s not in out:
                out.append(s)
    return out


def _is_invalid(row: Dict[str, Any]) -> Tuple[bool, str]:
    if _to_float(row.get("drift_score", -1.0), -1.0) < 0:
        return True, "missing_drift"
    if _to_float(row.get("confidence", -1.0), -1.0) < 0:
        return True, "missing_confidence"
    if not str(row.get("domain", "")).strip():
        return True, "missing_domain"
    if not str(row.get("claim", "")).strip():
        return True, "missing_claim"
    if not isinstance(row.get("patterns", []), list) or len(row.get("patterns", [])) == 0:
        return True, "missing_patterns"
    return False, ""


def _normalize_claim_for_similarity(text: str) -> str:
    s = str(text).strip().lower()
    # 空白と記号を落として比較を安定化
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"[\"'`.,:;!?(){}\[\]<>/\\|@#$%^&*_+=~-]+", "", s)
    return s


def _char_ngrams(text: str, n: int = 2) -> set[str]:
    if not text:
        return set()
    if len(text) <= n:
        return {text}
    return {text[i : i + n] for i in range(len(text) - n + 1)}


def _claim_similarity(a: str, b: str) -> float:
    aa = _normalize_claim_for_similarity(a)
    bb = _normalize_claim_for_similarity(b)
    if not aa or not bb:
        return 0.0
    ga = _char_ngrams(aa, 2)
    gb = _char_ngrams(bb, 2)
    if not ga or not gb:
        return 0.0
    inter = len(ga & gb)
    union = len(ga | gb)
    if union == 0:
        return 0.0
    return inter / float(union)


def _tokenize_claim(text: str) -> List[str]:
    s = _normalize_claim_for_similarity(text)
    if not s:
        return []
    # 簡易トークナイズ: 連続3文字チャンク + 記号除去済み単語相当
    toks: List[str] = []
    if len(s) <= 3:
        return [s]
    for i in range(len(s) - 2):
        toks.append(s[i : i + 3])
    return toks


def _claim_embedding(text: str, dims: int = 128) -> List[float]:
    vec = [0.0] * dims
    toks = _tokenize_claim(text)
    if not toks:
        return vec
    for t in toks:
        h = hashlib.blake2b(t.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(h, byteorder="big", signed=False) % dims
        vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-12:
        return vec
    return [v / norm for v in vec]


def _cosine(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def _claim_similarity_v03(a: str, b: str) -> float:
    # v0.3: 文字 n-gram Jaccard と軽量埋め込み cosine のハイブリッド
    jaccard = _claim_similarity(a, b)
    emb = _cosine(_claim_embedding(a), _claim_embedding(b))
    return 0.45 * jaccard + 0.55 * emb


def _centroid(vecs: List[List[float]]) -> List[float]:
    if not vecs:
        return []
    dims = len(vecs[0]) if vecs and vecs[0] else 0
    if dims == 0:
        return []
    out = [0.0] * dims
    for v in vecs:
        if len(v) != dims:
            continue
        for i, x in enumerate(v):
            out[i] += x
    scale = 1.0 / float(max(1, len(vecs)))
    out = [x * scale for x in out]
    norm = math.sqrt(sum(x * x for x in out))
    if norm <= 1e-12:
        return out
    return [x / norm for x in out]


def _mean_std(values: List[float]) -> Tuple[float, float]:
    if not values:
        return 0.0, 0.0
    m = sum(values) / float(len(values))
    var = sum((x - m) * (x - m) for x in values) / float(len(values))
    return m, math.sqrt(var)


def _select_centroid_claim(claims: List[str]) -> str:
    if not claims:
        return ""
    uniq: List[str] = []
    freq: Dict[str, int] = {}
    for c in claims:
        s = str(c).strip()
        if not s:
            continue
        if s not in freq:
            uniq.append(s)
            freq[s] = 0
        freq[s] += 1
    if not uniq:
        return ""
    if len(uniq) == 1:
        return uniq[0]

    embs = {c: _claim_embedding(c) for c in uniq}
    center = _centroid(list(embs.values()))
    # v0.4: セントロイドに最も近いclaimを代表とする（同点時は頻度優先）
    ranked = sorted(
        uniq,
        key=lambda c: (
            _cosine(embs[c], center),
            float(freq.get(c, 0)),
            -float(len(_normalize_claim_for_similarity(c))),
        ),
        reverse=True,
    )
    return ranked[0]


def _compute_cluster_metrics_for_claims(claims: List[str]) -> Tuple[List[float], float, float, float]:
    if not claims:
        return [], 0.0, 0.0, 0.0
    embs = [_claim_embedding(c) for c in claims]
    center = _centroid(embs)
    distances = [1.0 - _cosine(v, center) for v in embs]
    mean_d, std_d = _mean_std(distances)
    rep = _select_centroid_claim(claims)
    rep_distance = 1.0 - _cosine(_claim_embedding(rep), center) if rep else 0.0
    return center, mean_d, std_d, rep_distance


def _build_cluster_record(domain: str, rows: List[Dict[str, Any]], cluster_id: str) -> Dict[str, Any]:
    claims = [str(r.get("claim", "")).strip() for r in rows if str(r.get("claim", "")).strip()]
    rep = _select_centroid_claim(claims)
    center, mean_d, std_d, rep_d = _compute_cluster_metrics_for_claims(claims)
    return {
        "cluster_id": cluster_id,
        "domain": domain,
        "representative_claim": rep,
        "rows": list(rows),
        "centroid": center,
        "centroid_distance_mean": mean_d,
        "centroid_distance_std": std_d,
        "centroid_representative_distance": rep_d,
        "cluster_size": len(claims),
        "parent_id": None,
        "children_ids": [],
        "merge_distance": None,
    }


def _integrate_clusters_v05(
    clusters: List[Dict[str, Any]],
    *,
    integration_distance_threshold: float,
    integration_max_std: float,
) -> Tuple[List[Dict[str, Any]], int, List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    if integration_distance_threshold < 0:
        node_map = {
            str(c.get("cluster_id", "")): {
                "cluster_id": str(c.get("cluster_id", "")),
                "domain": str(c.get("domain", "")),
                "representative_claim": str(c.get("representative_claim", "")),
                "cluster_size": int(c.get("cluster_size", 0)),
                "centroid_distance_mean": float(c.get("centroid_distance_mean", 0.0)),
                "centroid_distance_std": float(c.get("centroid_distance_std", 0.0)),
                "centroid_representative_distance": float(c.get("centroid_representative_distance", 0.0)),
                "parent_id": None,
                "children_ids": [],
                "merge_distance": None,
            }
            for c in clusters
        }
        return clusters, 0, [], node_map

    merged = list(clusters)
    merges = 0
    events: List[Dict[str, Any]] = []
    node_map: Dict[str, Dict[str, Any]] = {}
    merge_seq = 1

    for c in merged:
        cid = str(c.get("cluster_id", ""))
        if not cid:
            continue
        node_map[cid] = {
            "cluster_id": cid,
            "domain": str(c.get("domain", "")),
            "representative_claim": str(c.get("representative_claim", "")),
            "cluster_size": int(c.get("cluster_size", 0)),
            "centroid_distance_mean": float(c.get("centroid_distance_mean", 0.0)),
            "centroid_distance_std": float(c.get("centroid_distance_std", 0.0)),
            "centroid_representative_distance": float(c.get("centroid_representative_distance", 0.0)),
            "parent_id": None,
            "children_ids": [],
            "merge_distance": None,
        }

    changed = True
    while changed:
        changed = False
        for i in range(len(merged)):
            if changed:
                break
            for j in range(i + 1, len(merged)):
                a = merged[i]
                b = merged[j]
                if a["domain"] != b["domain"]:
                    continue
                if (
                    float(a["centroid_distance_std"]) > integration_max_std
                    or float(b["centroid_distance_std"]) > integration_max_std
                ):
                    continue
                d = 1.0 - _cosine(a["centroid"], b["centroid"])
                if d <= integration_distance_threshold:
                    combined_rows = list(a["rows"]) + list(b["rows"])
                    new_id = f"M{merge_seq:04d}"
                    merge_seq += 1
                    combined = _build_cluster_record(str(a["domain"]), combined_rows, cluster_id=new_id)
                    left_id = str(a.get("cluster_id", ""))
                    right_id = str(b.get("cluster_id", ""))
                    combined["children_ids"] = [left_id, right_id]
                    combined["merge_distance"] = float(d)
                    merged.pop(j)
                    merged.pop(i)
                    merged.append(combined)
                    merges += 1
                    node_map[new_id] = {
                        "cluster_id": new_id,
                        "domain": str(combined.get("domain", "")),
                        "representative_claim": str(combined.get("representative_claim", "")),
                        "cluster_size": int(combined.get("cluster_size", 0)),
                        "centroid_distance_mean": float(combined.get("centroid_distance_mean", 0.0)),
                        "centroid_distance_std": float(combined.get("centroid_distance_std", 0.0)),
                        "centroid_representative_distance": float(
                            combined.get("centroid_representative_distance", 0.0)
                        ),
                        "parent_id": None,
                        "children_ids": [left_id, right_id],
                        "merge_distance": float(d),
                    }
                    for child_id in [left_id, right_id]:
                        if child_id in node_map:
                            node_map[child_id]["parent_id"] = new_id
                    events.append(
                        {
                            "merge_id": new_id,
                            "left_id": left_id,
                            "right_id": right_id,
                            "distance": float(d),
                            "domain": str(combined.get("domain", "")),
                            "cluster_size": int(combined.get("cluster_size", 0)),
                        }
                    )
                    changed = True
                    break
    return merged, merges, events, node_map


def _cluster_claims(
    valid_rows: List[Dict[str, Any]],
    *,
    claim_similarity_threshold: float,
    embedding_similarity_threshold: float,
    hybrid_similarity_threshold: float,
) -> Dict[Tuple[str, str], List[Dict[str, Any]]]:
    # domainごとに似たclaimを統合してグループ化
    by_domain: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in valid_rows:
        by_domain[str(row.get("domain", "")).strip()].append(row)

    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for domain, rows in by_domain.items():
        clusters: List[Dict[str, Any]] = []
        for row in rows:
            claim = str(row.get("claim", "")).strip()
            assigned = False
            for c in clusters:
                jaccard = _claim_similarity(claim, str(c["rep_claim"]))
                hybrid = _claim_similarity_v03(claim, str(c["rep_claim"]))
                if (
                    jaccard >= claim_similarity_threshold
                    or hybrid >= embedding_similarity_threshold
                    or hybrid >= hybrid_similarity_threshold
                ):
                    c["rows"].append(row)
                    assigned = True
                    break
            if not assigned:
                clusters.append({"rep_claim": claim, "rows": [row]})

        for c in clusters:
            claims = [str(r.get("claim", "")).strip() for r in c["rows"] if str(r.get("claim", "")).strip()]
            rep_claim = _select_centroid_claim(claims) or str(c["rep_claim"])
            grouped[(domain, rep_claim)] = list(c["rows"])
    return grouped


def build_parallel_outputs_v01(
    *,
    input_jsonl: Path,
    output_json: Path,
    log_json: Path,
    config_json: Path | None = None,
    history_jsonl: Path | None = None,
    integration_tree_json: Path | None = None,
) -> Dict[str, Any]:
    rows = [_normalize_raw_entry(x) for x in _read_jsonl(input_jsonl)]
    valid_rows: List[Dict[str, Any]] = []
    filtered_groups: List[Dict[str, str]] = []
    for row in rows:
        invalid, reason = _is_invalid(row)
        if invalid:
            filtered_groups.append({"claim": str(row.get("claim", "")), "reason": reason})
            continue
        valid_rows.append(row)

    thresholds = _load_parallel_thresholds(config_json)
    grouped = _cluster_claims(
        valid_rows,
        claim_similarity_threshold=thresholds["claim_similarity_threshold"],
        embedding_similarity_threshold=thresholds["embedding_similarity_threshold"],
        hybrid_similarity_threshold=thresholds["hybrid_similarity_threshold"],
    )
    pre_group_count = len(grouped)

    cluster_records: List[Dict[str, Any]] = []
    for idx, ((domain, _claim), rows) in enumerate(grouped.items(), start=1):
        cluster_records.append(_build_cluster_record(domain, rows, cluster_id=f"C{idx:04d}"))

    integrated_clusters, integration_merges, integration_events, integration_nodes = _integrate_clusters_v05(
        cluster_records,
        integration_distance_threshold=thresholds["semantic_integration_distance_threshold"],
        integration_max_std=thresholds["semantic_integration_max_std"],
    )

    out_entries: List[Dict[str, Any]] = []
    for rec in integrated_clusters:
        domain = str(rec["domain"])
        claim = str(rec["representative_claim"])
        group = list(rec["rows"])
        drift = sum(_to_float(g.get("drift_score", 0.0), 0.0) for g in group) / float(max(1, len(group)))
        confidence = sum(_to_float(g.get("confidence", 0.0), 0.0) for g in group) / float(max(1, len(group)))
        patterns = _merge_patterns_majority(group)
        rationale = _merge_rationale(group)

        if drift > DRIFT_MAX:
            filtered_groups.append({"claim": claim, "reason": "high_drift"})
            continue
        if confidence < CONFIDENCE_MIN:
            filtered_groups.append({"claim": claim, "reason": "low_confidence"})
            continue
        if len(claim) < CLAIM_MIN_LEN:
            filtered_groups.append({"claim": claim, "reason": "claim_too_short"})
            continue
        if len(patterns) == 0:
            filtered_groups.append({"claim": claim, "reason": "patterns_empty"})
            continue

        out_entries.append(
            {
                "domain": domain,
                "claim": claim,
                "patterns": patterns,
                "rationale": rationale,
                "meta": {
                    "drift_score": drift,
                    "confidence": confidence,
                    "votes": len(group),
                    "source": "net_mini_parallel",
                    "timestamp": _now_iso(),
                },
            }
        )

    if out_entries:
        _write_json(output_json, {"entries": out_entries})
    elif output_json.exists():
        output_json.unlink()

    if integration_tree_json is not None:
        roots = [str(c.get("cluster_id", "")) for c in integrated_clusters if str(c.get("cluster_id", ""))]
        tree_payload = {
            "version": "v0.5.1",
            "timestamp": _now_iso(),
            "pre_group_count": pre_group_count,
            "group_count": len(integrated_clusters),
            "integration_merges": integration_merges,
            "roots": roots,
            "events": integration_events,
            "nodes": [integration_nodes[k] for k in sorted(integration_nodes.keys())],
            "thresholds": {
                "semantic_integration_distance_threshold": thresholds["semantic_integration_distance_threshold"],
                "semantic_integration_max_std": thresholds["semantic_integration_max_std"],
            },
        }
        _write_json(integration_tree_json, tree_payload)

    cluster_metrics: List[Dict[str, Any]] = []
    for rec in integrated_clusters:
        cluster_metrics.append(
            {
                "domain": rec["domain"],
                "representative_claim": rec["representative_claim"],
                "cluster_size": rec["cluster_size"],
                "centroid_distance_mean": rec["centroid_distance_mean"],
                "centroid_distance_std": rec["centroid_distance_std"],
                "centroid_representative_distance": rec["centroid_representative_distance"],
            }
        )

    log_payload = {
        "version": "v0.5",
        "timestamp": _now_iso(),
        "input_count": len(rows),
        "pre_group_count": pre_group_count,
        "group_count": len(integrated_clusters),
        "integration_merges": integration_merges,
        "output_count": len(out_entries),
        "filtered_groups": filtered_groups,
        "input_path": str(input_jsonl),
        "output_path": str(output_json),
        "thresholds": thresholds,
        "cluster_metrics": cluster_metrics,
    }
    _write_json(log_json, log_payload)
    if history_jsonl is not None:
        history_row = {
            "timestamp": str(log_payload.get("timestamp", _now_iso())),
            "version": str(log_payload.get("version", "v0.5")),
            "input_count": int(log_payload.get("input_count", 0)),
            "pre_group_count": int(log_payload.get("pre_group_count", 0)),
            "group_count": int(log_payload.get("group_count", 0)),
            "integration_merges": int(log_payload.get("integration_merges", 0)),
            "output_count": int(log_payload.get("output_count", 0)),
            "cluster_count": int(len(cluster_metrics)),
            "centroid_distance_mean_avg": _to_float(
                (
                    sum(_to_float(x.get("centroid_distance_mean", 0.0), 0.0) for x in cluster_metrics)
                    / float(max(1, len(cluster_metrics)))
                ),
                0.0,
            ),
            "centroid_distance_std_avg": _to_float(
                (
                    sum(_to_float(x.get("centroid_distance_std", 0.0), 0.0) for x in cluster_metrics)
                    / float(max(1, len(cluster_metrics)))
                ),
                0.0,
            ),
            "centroid_representative_distance_avg": _to_float(
                (
                    sum(_to_float(x.get("centroid_representative_distance", 0.0), 0.0) for x in cluster_metrics)
                    / float(max(1, len(cluster_metrics)))
                ),
                0.0,
            ),
        }
        _append_jsonl(history_jsonl, history_row)
    return log_payload


def main() -> None:
    p = argparse.ArgumentParser(description="Build canonical parallel_outputs.json from raw jsonl (v0.1).")
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--log", required=True)
    p.add_argument("--config-json", default=str(DEFAULT_CONFIG_JSON))
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_JSONL))
    p.add_argument("--integration-tree-json", default=str(DEFAULT_INTEGRATION_TREE_JSON))
    args = p.parse_args()
    res = build_parallel_outputs_v01(
        input_jsonl=Path(args.input),
        output_json=Path(args.output),
        log_json=Path(args.log),
        config_json=Path(args.config_json) if args.config_json else None,
        history_jsonl=Path(args.history_jsonl) if args.history_jsonl else None,
        integration_tree_json=Path(args.integration_tree_json) if args.integration_tree_json else None,
    )
    print(f"parallel_outputs_input_count={res['input_count']}")
    print(f"parallel_outputs_group_count={res['group_count']}")
    print(f"parallel_outputs_output_count={res['output_count']}")


if __name__ == "__main__":
    main()
