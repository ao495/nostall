"""Insight Injection / Auto-Genesis engine (22nd line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                rows.append(payload)
    return rows


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp01(v: float) -> float:
    if v < 0.0:
        return 0.0
    if v > 1.0:
        return 1.0
    return v


def _priority_count(priority: float) -> int:
    if priority >= 0.75:
        return 3
    if priority >= 0.60:
        return 2
    if priority >= 0.40:
        return 1
    return 0


def _signal_kind(signal: str) -> str:
    s = signal.lower()
    if "risk" in s or "fail" in s:
        return "risk"
    if "hyper" in s:
        return "hyper"
    if "stability" in s:
        return "stability"
    if "comment" in s:
        return "comment"
    return "generic"


def _make_priority_text(signal: str, category: str, idx: int) -> str:
    kind = _signal_kind(signal)
    if kind == "risk":
        return f"{signal} の再発条件を分解し、{category} 向けの予防制約を段階化する。"
    if kind == "hyper":
        return f"{signal} 周辺で閾値を小刻みに探索し、{category} の有効帯域を再計測する。"
    if kind == "stability":
        return f"{signal} を拡張し、{category} で安定化に効く前提条件を抽出する。"
    if kind == "comment":
        return f"{signal} の背景要因を因果候補へ展開し、{category} の検証仮説を追加する。"
    return f"{signal} を起点に {category} の派生Insight-{idx+1} を生成する。"


def _make_novelty_text(signal: str, category: str) -> str:
    return f"{signal} と {category} の交差領域で未観測パターンを探索し、低拘束の仮説を追加する。"


def _make_repair_text(signal: str, category: str) -> str:
    return f"{signal} の退潮要因を逆向きに検証し、{category} の制約過多を緩和する改善仮説を投入する。"


def _injection_weight(priority: float, novelty: float, decline_ratio: float, density: float) -> float:
    # Lower-density concepts get exploration boost.
    concept_density_boost = _clamp01(1.0 / max(density, 1.0))
    w = (
        0.50 * _clamp01(priority)
        + 0.25 * _clamp01(novelty)
        + 0.15 * (1.0 - _clamp01(decline_ratio))
        + 0.10 * concept_density_boost
    )
    return _clamp01(w)


def _injection_to_insight_item(row: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    category = str(row.get("category", "emerging_patterns"))
    text = str(row.get("generated_insight", ""))
    score = _safe_float(row.get("score"), 0.0)
    origin = str(row.get("injection_type", "priority"))
    origin_concept = str(row.get("origin_concept", ""))

    if category == "action_recommendation":
        return category, text
    if category == "risk_flags":
        return category, {"risk": "injection_repair", "detail": text, "score": score, "origin": origin, "origin_concept": origin_concept}
    if category in {"trend_up", "trend_down"}:
        return category, {"type": "injection_priority", "detail": text, "score": score, "origin": origin, "origin_concept": origin_concept}
    if category == "emerging_patterns":
        return category, {"pattern": "injection_novelty", "detail": text, "score": score, "origin": origin, "origin_concept": origin_concept}
    return "emerging_patterns", {"pattern": "injection_generic", "detail": text, "score": score, "origin": origin, "origin_concept": origin_concept}


def _build_augmented_insights(base_insights: Dict[str, Any], injections: List[Dict[str, Any]]) -> Dict[str, Any]:
    out = dict(base_insights) if isinstance(base_insights, dict) else {}
    for key in ("trend_up", "trend_down", "risk_flags", "emerging_patterns", "action_recommendation"):
        if not isinstance(out.get(key), list):
            out[key] = []

    for inj in injections:
        category, item = _injection_to_insight_item(inj)
        out[category].append(item)

    out["injection_snapshot"] = {
        "generated_utc": _iso_now(),
        "count": len(injections),
        "types": {
            "priority": sum(1 for x in injections if x.get("injection_type") == "priority"),
            "novelty": sum(1 for x in injections if x.get("injection_type") == "novelty"),
            "repair": sum(1 for x in injections if x.get("injection_type") == "repair"),
        },
    }
    out["generated_utc"] = _iso_now()
    return out


def generate_injections(
    priority_rows: List[Dict[str, Any]],
    starmap: Dict[str, Any],
    concepts: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    node_map = {
        str(n.get("id", "")): n
        for n in (starmap.get("nodes", []) if isinstance(starmap.get("nodes"), list) else [])
    }

    concept_map = {str(c.get("id", "")): c for c in concepts if str(c.get("id", "")).strip()}
    total_nodes = max(1, len(node_map))
    decline_nodes = sum(
        1 for n in node_map.values() if str(n.get("status", "UNLINKED")) in {"DECLINE", "RETIRED"}
    )
    decline_ratio = decline_nodes / total_nodes

    generated: List[Dict[str, Any]] = []
    for row in priority_rows:
        concept_id = str(row.get("concept", "")).strip()
        if not concept_id:
            continue
        node = node_map.get(concept_id, {})
        concept = concept_map.get(concept_id, {})
        status = str(node.get("status", "UNLINKED"))
        category = str(concept.get("category", "emerging_patterns"))
        signal = str(row.get("signal", concept.get("signal", "insight")))
        priority = _safe_float(row.get("priority"), 0.0)
        novelty = _safe_float((row.get("scores", {}) if isinstance(row.get("scores"), dict) else {}).get("novelty"), 0.0)
        density = _safe_float(concept.get("density"), 1.0)
        weight = _injection_weight(priority, novelty, decline_ratio, density)
        score = round(_clamp01((priority + weight) / 2.0), 6)

        # 1) Priority-driven injection
        count = _priority_count(priority)
        for i in range(count):
            generated.append(
                {
                    "timestamp": _iso_now(),
                    "injection_type": "priority",
                    "origin_concept": concept_id,
                    "cluster_id": str(row.get("cluster_id", "")),
                    "concept_status": status,
                    "category": category,
                    "signal": signal,
                    "injection_weight": round(weight, 6),
                    "generated_insight": _make_priority_text(signal, category, i),
                    "score": score,
                }
            )

        # 2) Novelty injection for unexplored zone
        if novelty >= 0.8 and status == "UNLINKED":
            generated.append(
                {
                    "timestamp": _iso_now(),
                    "injection_type": "novelty",
                    "origin_concept": concept_id,
                    "cluster_id": str(row.get("cluster_id", "")),
                    "concept_status": status,
                    "category": "emerging_patterns",
                    "signal": signal,
                    "injection_weight": round(weight, 6),
                    "generated_insight": _make_novelty_text(signal, category),
                    "score": round(_clamp01(score + 0.05), 6),
                }
            )

        # 3) Decline repair injection
        if status in {"DECLINE", "RETIRED"} and priority >= 0.3:
            repair_category = "action_recommendation" if category != "risk_flags" else "risk_flags"
            generated.append(
                {
                    "timestamp": _iso_now(),
                    "injection_type": "repair",
                    "origin_concept": concept_id,
                    "cluster_id": str(row.get("cluster_id", "")),
                    "concept_status": status,
                    "category": repair_category,
                    "signal": signal,
                    "injection_weight": round(weight, 6),
                    "generated_insight": _make_repair_text(signal, category),
                    "score": round(_clamp01(score + 0.03), 6),
                }
            )

    # Dedupe by text/category/concept
    seen = set()
    deduped: List[Dict[str, Any]] = []
    for row in generated:
        key = (row.get("origin_concept"), row.get("category"), row.get("generated_insight"))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)

    summary = {
        "generated_utc": _iso_now(),
        "count": len(deduped),
        "type_breakdown": {
            "priority": sum(1 for x in deduped if x.get("injection_type") == "priority"),
            "novelty": sum(1 for x in deduped if x.get("injection_type") == "novelty"),
            "repair": sum(1 for x in deduped if x.get("injection_type") == "repair"),
        },
        "cluster_distribution": {},
        "novelty_histogram": {
            "ge_0_8": sum(
                1 for x in priority_rows
                if _safe_float((x.get("scores", {}) if isinstance(x.get("scores"), dict) else {}).get("novelty"), 0.0) >= 0.8
            ),
            "lt_0_8": sum(
                1 for x in priority_rows
                if _safe_float((x.get("scores", {}) if isinstance(x.get("scores"), dict) else {}).get("novelty"), 0.0) < 0.8
            ),
        },
        "average_injection_weight": round(
            sum(_safe_float(x.get("injection_weight"), 0.0) for x in deduped) / len(deduped)
            if deduped else 0.0,
            6,
        ),
        "decline_ratio": round(decline_ratio, 6),
    }

    cluster_dist: Dict[str, int] = {}
    for row in deduped:
        c = str(row.get("cluster_id", ""))
        cluster_dist[c] = cluster_dist.get(c, 0) + 1
    summary["cluster_distribution"] = cluster_dist
    return deduped, summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Insight Injection / Auto-Genesis engine.")
    parser.add_argument("--priority-ranked-jsonl", default="no_stall/research/insight_priority_ranked.jsonl")
    parser.add_argument("--concept-starmap-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--insight-concepts-jsonl", default="no_stall/research/insight_concepts.jsonl")
    parser.add_argument("--insights-json", default="no_stall/research/insights.json")
    parser.add_argument("--out-generated-jsonl", default="no_stall/research/generated_insights.jsonl")
    parser.add_argument("--out-summary-json", default="no_stall/research/generated_insights_summary.json")
    parser.add_argument("--out-insights-generated-json", default="no_stall/research/insights_generated.json")
    args = parser.parse_args()

    priority_rows = _read_jsonl(Path(args.priority_ranked_jsonl))
    starmap = _read_json(Path(args.concept_starmap_json))
    concepts = _read_jsonl(Path(args.insight_concepts_jsonl))
    base_insights = _read_json(Path(args.insights_json))

    generated, summary = generate_injections(priority_rows, starmap, concepts)

    out_jsonl = Path(args.out_generated_jsonl)
    out_summary = Path(args.out_summary_json)
    out_merged = Path(args.out_insights_generated_json)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_merged.parent.mkdir(parents=True, exist_ok=True)

    with out_jsonl.open("a", encoding="utf-8") as f:
        for row in generated:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    merged_insights = _build_augmented_insights(base_insights, generated)
    out_merged.write_text(json.dumps(merged_insights, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"generated_insights_jsonl={out_jsonl}")
    print(f"generated_insights_summary_json={out_summary}")
    print(f"insights_generated_json={out_merged}")
    print(f"count={len(generated)}")


if __name__ == "__main__":
    main()
