"""Civilization Meta-Causality engine (37th line)."""

from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _extract_series(
    ci_history: List[Dict[str, Any]],
    autodrive_history: List[Dict[str, Any]],
    actuator_history: List[Dict[str, Any]],
    judge_history: List[Dict[str, Any]],
    lattice: Dict[str, Any],
    forecast: Dict[str, Any],
    navigation: Dict[str, Any],
    flow: Dict[str, Any],
    priority: Dict[str, Any],
    steering: Dict[str, Any],
) -> Dict[str, List[float]]:
    s: Dict[str, List[float]] = {
        "ci": [],
        "growth_rate": [],
        "stability": [],
        "diversity": [],
        "priority_strength": [],
        "flow_efficiency": [],
        "novelty_rate": [],
        "decline_pressure": [],
        "repair_mix": [],
        "novelty_mix": [],
        "priority_mix": [],
        "generation": [],
        "judge_score": [],
        "decline_risk": [],
        "tension": [],
        "entropy": [],
        "cohesion": [],
        "nav_signal": [],
        "nav_constraint": [],
        "nav_delta": [],
    }

    for row in ci_history:
        s["ci"].append(_safe_float(row.get("ci"), 0.0))
        metrics = row.get("metrics", {}) if isinstance(row.get("metrics"), dict) else {}
        s["growth_rate"].append(_safe_float(metrics.get("growth_rate"), 0.0))
        s["stability"].append(_safe_float(metrics.get("stability"), 0.0))
        s["diversity"].append(_safe_float(metrics.get("diversity"), 0.0))
        s["priority_strength"].append(_safe_float(metrics.get("priority_strength"), 0.0))
        s["flow_efficiency"].append(_safe_float(metrics.get("flow_efficiency"), 0.0))
        s["novelty_rate"].append(_safe_float(metrics.get("novelty_rate"), 0.0))
        s["decline_pressure"].append(_safe_float(metrics.get("decline_pressure"), 0.0))

    for row in autodrive_history:
        mix = row.get("mix_after", {}) if isinstance(row.get("mix_after"), dict) else {}
        s["repair_mix"].append(_safe_float(mix.get("repair"), 0.0))
        s["novelty_mix"].append(_safe_float(mix.get("novelty"), 0.0))
        s["priority_mix"].append(_safe_float(mix.get("priority"), 0.0))
        s["generation"].append(_safe_float(row.get("generation_after"), 0.0))

    for row in actuator_history:
        mix = row.get("mix", {}) if isinstance(row.get("mix"), dict) else {}
        if mix:
            s["repair_mix"].append(_safe_float(mix.get("repair"), 0.0))
            s["novelty_mix"].append(_safe_float(mix.get("novelty"), 0.0))
            s["priority_mix"].append(_safe_float(mix.get("priority"), 0.0))
        s["generation"].append(_safe_float(row.get("target_generation"), 0.0))

    for row in judge_history:
        s["judge_score"].append(_safe_float(row.get("judge_score"), 0.0))
        s["decline_risk"].append(_safe_float(row.get("decline_risk"), 0.0))

    lmetrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    fsum = forecast.get("summary", {}) if isinstance(forecast.get("summary"), dict) else {}
    nav = navigation.get("navigation_vector", {}) if isinstance(navigation.get("navigation_vector"), dict) else {}
    fratio = flow.get("ratio", {}) if isinstance(flow.get("ratio"), dict) else {}
    for _ in range(max(3, len(s["ci"]) or 1)):
        s["tension"].append(_safe_float(lmetrics.get("tension"), 0.0))
        s["entropy"].append(_safe_float(lmetrics.get("entropy"), 0.0))
        s["cohesion"].append(_safe_float(lmetrics.get("cohesion"), 0.0))
        s["decline_risk"].append(_safe_float(fsum.get("decline_risk"), 0.0))
        s["nav_signal"].append(_safe_float(nav.get("signal"), 0.0))
        s["nav_constraint"].append(_safe_float(nav.get("constraint"), 0.0))
        s["nav_delta"].append(_safe_float(nav.get("delta"), 0.0))
        s["flow_efficiency"].append(_safe_float(flow.get("flow_rate"), 0.0))
        s["novelty_rate"].append(_safe_float(fratio.get("novelty"), 0.0))
        s["repair_mix"].append(_safe_float(fratio.get("repair"), 0.0))
        s["priority_mix"].append(_safe_float(fratio.get("priority"), 0.0))

    pclusters = priority.get("concept_clusters", {}) if isinstance(priority.get("concept_clusters"), dict) else {}
    if pclusters:
        top_avg = sum(_safe_float(v, 0.0) for v in pclusters.values()) / max(1, len(pclusters))
        s["priority_strength"].append(top_avg)

    st_dir = steering.get("direction", {}) if isinstance(steering.get("direction"), dict) else {}
    if st_dir:
        s["nav_signal"].append(_safe_float(st_dir.get("signal"), 0.0))
        s["nav_constraint"].append(_safe_float(st_dir.get("constraint"), 0.0))
        s["nav_delta"].append(_safe_float(st_dir.get("delta"), 0.0))

    return s


def _delta(values: List[float]) -> List[float]:
    if len(values) < 2:
        return []
    return [values[i] - values[i - 1] for i in range(1, len(values))]


def _pearson(xs: List[float], ys: List[float]) -> float:
    n = min(len(xs), len(ys))
    if n < 3:
        return 0.0
    a = xs[-n:]
    b = ys[-n:]
    ma = sum(a) / n
    mb = sum(b) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den_a = math.sqrt(sum((x - ma) ** 2 for x in a))
    den_b = math.sqrt(sum((y - mb) ** 2 for y in b))
    den = den_a * den_b
    if den <= 1e-12:
        return 0.0
    return _clip(num / den, -1.0, 1.0)


def _counterfactual_score(dx: List[float], dy: List[float]) -> float:
    n = min(len(dx), len(dy))
    if n < 3:
        return 0.5
    eps = 1e-6
    penalty = 0
    bonus = 0
    for x, y in zip(dx[-n:], dy[-n:]):
        if abs(x) > eps and abs(y) <= eps:
            penalty += 1
        if x * y > eps:
            bonus += 1
    base = 0.5 + 0.4 * (bonus / n) - 0.4 * (penalty / n)
    return _clip(base, 0.0, 1.0)


def _recommendation(source: str, target: str, sign: float) -> str:
    if target == "ci":
        return f"{source} を {'増加' if sign >= 0 else '抑制'}して CI を改善"
    if target in {"decline_risk", "tension", "entropy"}:
        return f"{source} を {'抑制' if sign >= 0 else '増加'}して {target} を低減"
    if target in {"cohesion", "growth_rate"}:
        return f"{source} を {'増加' if sign >= 0 else '抑制'}して {target} を強化"
    return f"{source} を調整して {target} を最適化"


def build_meta_causality(
    ci_history: List[Dict[str, Any]],
    lattice: Dict[str, Any],
    forecast: Dict[str, Any],
    navigation: Dict[str, Any],
    actuator: Dict[str, Any],
    judge: Dict[str, Any],
    metasupervisor: Dict[str, Any],
    metapolicy: Dict[str, Any],
    flow: Dict[str, Any],
    priority: Dict[str, Any],
    steering: Dict[str, Any],
    autodrive_history: List[Dict[str, Any]],
    actuator_history: List[Dict[str, Any]],
    judge_history: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    series = _extract_series(
        ci_history,
        autodrive_history,
        actuator_history,
        judge_history,
        lattice,
        forecast,
        navigation,
        flow,
        priority,
        steering,
    )
    deltas = {k: _delta(v) for k, v in series.items()}
    keys = [k for k, v in deltas.items() if len(v) >= 2]

    edges: List[Dict[str, Any]] = []
    for x in keys:
        for y in keys:
            if x == y:
                continue
            dx = deltas[x]
            dy = deltas[y]
            n = min(len(dx), len(dy))
            if n < 3:
                continue
            corr = _pearson(dx[-n:], dy[-n:])
            impact = abs(corr) * abs(sum(dx[-n:]) / n)
            impact_norm = _clip(impact * 4.0, 0.0, 1.0)
            counter = _counterfactual_score(dx[-n:], dy[-n:])
            causality = _clip(0.5 * abs(corr) + 0.3 * impact_norm + 0.2 * counter, 0.0, 1.0)
            if causality < 0.25:
                continue
            sign = 1.0 if corr >= 0 else -1.0
            edges.append(
                {
                    "source": x,
                    "target": y,
                    "causality": round(causality, 4),
                    "sign": "positive" if sign > 0 else "negative",
                    "confidence": round(_clip(0.6 * abs(corr) + 0.4 * counter, 0.0, 1.0), 4),
                    "evidence": {
                        "corr": round(corr, 4),
                        "impact": round(impact_norm, 4),
                        "counterfactual": round(counter, 4),
                    },
                    "recommendation": _recommendation(x, y, sign),
                }
            )

    edges.sort(key=lambda e: (e["causality"], e["confidence"]), reverse=True)
    top_edges = edges[:10]

    # Build node scores.
    out_strength: Dict[str, float] = {}
    for e in edges:
        out_strength[e["source"]] = out_strength.get(e["source"], 0.0) + _safe_float(e["causality"], 0.0)
    dominant_factor = max(out_strength, key=out_strength.get) if out_strength else "repair_mix"
    causal_priority = [k for k, _ in sorted(out_strength.items(), key=lambda kv: kv[1], reverse=True)]

    recommended_policy_adjustment: Dict[str, Any]
    if dominant_factor in {"repair_mix", "decline_risk", "tension"}:
        recommended_policy_adjustment = {
            "insight_mix": {"priority": -0.02, "novelty": -0.03, "repair": 0.05},
            "steering": {"signal": 0.0, "constraint": 0.02, "delta": -0.01},
            "generation_step": 0,
        }
    elif dominant_factor in {"novelty_mix", "entropy", "nav_delta"}:
        recommended_policy_adjustment = {
            "insight_mix": {"priority": 0.0, "novelty": 0.03, "repair": -0.03},
            "steering": {"signal": 0.02, "constraint": -0.01, "delta": 0.02},
            "generation_step": 1,
        }
    else:
        recommended_policy_adjustment = {
            "insight_mix": {"priority": 0.03, "novelty": 0.0, "repair": -0.03},
            "steering": {"signal": 0.02, "constraint": 0.0, "delta": 0.01},
            "generation_step": 1,
        }

    node_set = set()
    for e in edges:
        node_set.add(e["source"])
        node_set.add(e["target"])
    nodes = sorted(node_set)

    summary = {
        "dominant_factor": dominant_factor,
        "causal_priority": causal_priority[:8],
        "top_causal_rules": [
            {
                "rule": f"{e['source']} -> {e['target']}",
                "causality": e["causality"],
                "confidence": e["confidence"],
                "recommendation": e["recommendation"],
            }
            for e in top_edges[:5]
        ],
        "edge_count": len(edges),
        "node_count": len(nodes),
        "recommended_policy_adjustment": recommended_policy_adjustment,
    }

    output = {
        "timestamp": ts,
        "nodes": [{"id": n} for n in nodes],
        "edges": edges,
        "top_edges": top_edges,
        "dominant_factor": dominant_factor,
        "causal_priority": causal_priority[:8],
        "recommended_policy_adjustment": recommended_policy_adjustment,
        "context": {
            "meta_phase": str(metasupervisor.get("meta_phase", "")),
            "policy_phase": str(metapolicy.get("policy_phase", "")),
            "judge_level": str(judge.get("judge_level", "")),
            "actuator_mode": str(actuator.get("actuator_mode", "")),
        },
    }

    history = {
        "timestamp": ts,
        "dominant_factor": dominant_factor,
        "edge_count": len(edges),
        "node_count": len(nodes),
        "top_rule": summary["top_causal_rules"][0]["rule"] if summary["top_causal_rules"] else "",
    }
    return {"output": output, "summary": summary, "history": history}


def _write_graph_csv(path: Path, edges: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "source",
                "target",
                "causality",
                "sign",
                "confidence",
                "corr",
                "impact",
                "counterfactual",
                "recommendation",
            ],
        )
        writer.writeheader()
        for e in edges:
            ev = e.get("evidence", {}) if isinstance(e.get("evidence"), dict) else {}
            writer.writerow(
                {
                    "source": e.get("source", ""),
                    "target": e.get("target", ""),
                    "causality": e.get("causality", 0.0),
                    "sign": e.get("sign", ""),
                    "confidence": e.get("confidence", 0.0),
                    "corr": ev.get("corr", 0.0),
                    "impact": ev.get("impact", 0.0),
                    "counterfactual": ev.get("counterfactual", 0.0),
                    "recommendation": e.get("recommendation", ""),
                }
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Meta-Causality engine.")
    parser.add_argument("--civilization-index-history-jsonl", default="no_stall/research/civilization_index_history.jsonl")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-forecast-json", default="no_stall/research/civilization_forecast.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--civilization-actuator-output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--civilization-judge-output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--civilization-metasupervisor-output-json", default="no_stall/research/civilization_metasupervisor_output.json")
    parser.add_argument("--civilization-metapolicy-json", default="no_stall/research/civilization_metapolicy.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--insight-priority-json", default="no_stall/research/insight_priority.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--civilization-autodrive-history-jsonl", default="no_stall/research/civilization_autodrive_history.jsonl")
    parser.add_argument("--civilization-actuator-history-jsonl", default="no_stall/research/civilization_actuator_history.jsonl")
    parser.add_argument("--civilization-judge-history-jsonl", default="no_stall/research/civilization_judge_history.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_meta_causality_summary.json")
    parser.add_argument("--output-graph-csv", default="no_stall/research/civilization_meta_causality_graph.csv")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_meta_causality_history.jsonl")
    args = parser.parse_args()

    ci_history = _read_jsonl(Path(args.civilization_index_history_jsonl))
    lattice = _read_json(Path(args.civilization_lattice_json))
    forecast = _read_json(Path(args.civilization_forecast_json))
    navigation = _read_json(Path(args.civilization_navigation_json))
    actuator = _read_json(Path(args.civilization_actuator_output_json))
    judge = _read_json(Path(args.civilization_judge_output_json))
    metasupervisor = _read_json(Path(args.civilization_metasupervisor_output_json))
    metapolicy = _read_json(Path(args.civilization_metapolicy_json))
    flow = _read_json(Path(args.insight_flow_profile_json))
    priority = _read_json(Path(args.insight_priority_json))
    steering = _read_json(Path(args.insight_steering_profile_json))
    autodrive_history = _read_jsonl(Path(args.civilization_autodrive_history_jsonl))
    actuator_history = _read_jsonl(Path(args.civilization_actuator_history_jsonl))
    judge_history = _read_jsonl(Path(args.civilization_judge_history_jsonl))

    rows = build_meta_causality(
        ci_history=ci_history,
        lattice=lattice,
        forecast=forecast,
        navigation=navigation,
        actuator=actuator,
        judge=judge,
        metasupervisor=metasupervisor,
        metapolicy=metapolicy,
        flow=flow,
        priority=priority,
        steering=steering,
        autodrive_history=autodrive_history,
        actuator_history=actuator_history,
        judge_history=judge_history,
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.output_summary_json)
    p_graph = Path(args.output_graph_csv)
    p_history = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _write_graph_csv(p_graph, rows["output"]["edges"])
    with p_history.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_meta_causality_json={p_out}")
    print(f"civilization_meta_causality_summary_json={p_summary}")
    print(f"civilization_meta_causality_graph_csv={p_graph}")
    print(f"civilization_meta_causality_history_jsonl={p_history}")


if __name__ == "__main__":
    main()
