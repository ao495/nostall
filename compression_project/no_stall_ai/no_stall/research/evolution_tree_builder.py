"""Build law evolution tree from hyper, lifecycle, and retire logs."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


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
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _stable_point(node_id: str, radius: float) -> Tuple[float, float]:
    h = int(hashlib.sha1(node_id.encode("utf-8")).hexdigest()[:8], 16)
    angle = (h % 3600) / 3600.0 * 2.0 * math.pi
    r = radius + ((h % 100) / 100.0) * 0.7
    return (r * math.cos(angle), r * math.sin(angle))


def _concept_name_map(concept_rows: List[Dict[str, Any]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for row in concept_rows:
        cid = str(row.get("id", ""))
        if not cid:
            continue
        concept = row.get("concept", {}) if isinstance(row.get("concept"), dict) else {}
        out[cid] = str(concept.get("name", cid))
    return out


def build_tree(
    concept_rows: List[Dict[str, Any]],
    hyper_candidates: Dict[str, Any],
    lifecycle_rows: List[Dict[str, Any]],
    retire_rows: List[Dict[str, Any]],
    rule_files: List[Path],
) -> Dict[str, Any]:
    concept_name = _concept_name_map(concept_rows)
    nodes: Dict[str, Dict[str, Any]] = {}
    edges: List[Dict[str, Any]] = []
    events: List[Dict[str, Any]] = []

    def upsert_node(node_id: str, label: str, kind: str, state: str = "") -> None:
        if node_id in nodes:
            if state:
                nodes[node_id]["state"] = state
            return
        nodes[node_id] = {
            "id": node_id,
            "label": label,
            "kind": kind,
            "state": state,
        }

    # Concepts and hyper-derived law nodes.
    candidate_rows = hyper_candidates.get("hyper_law_candidates", [])
    if not isinstance(candidate_rows, list):
        candidate_rows = []
    for c in candidate_rows:
        law_id = str(c.get("id", ""))
        if not law_id:
            continue
        upsert_node(law_id, law_id, "law_hyper", "candidate")
        triad = c.get("triad_ids", [])
        if isinstance(triad, list):
            for cid in triad:
                cid_s = str(cid)
                if not cid_s:
                    continue
                upsert_node(cid_s, concept_name.get(cid_s, cid_s), "concept")
                edges.append(
                    {
                        "source": cid_s,
                        "target": law_id,
                        "relation": "concept_to_law",
                        "weight": _safe_float(c.get("confidence"), 0.0),
                    }
                )
        events.append(
            {
                "timestamp": str(hyper_candidates.get("generated_utc", "")),
                "event": "hyper_law_candidate",
                "law_id": law_id,
                "triad_ids": triad,
                "confidence": _safe_float(c.get("confidence"), 0.0),
            }
        )

    # Base law file nodes.
    for rf in rule_files:
        if not rf.exists():
            continue
        payload = _read_json(rf)
        lifecycle = payload.get("lifecycle", {}) if isinstance(payload.get("lifecycle"), dict) else {}
        state = str(lifecycle.get("state", "candidate"))
        upsert_node(f"file:{rf.name}", rf.name, "law_file", state)

    # Lifecycle events (snapshots).
    for row in lifecycle_rows:
        events.append(
            {
                "timestamp": str(row.get("generated_utc", "")),
                "event": "lifecycle_snapshot",
                "state_counts": row.get("state_counts", {}),
                "maturity": row.get("maturity", {}),
            }
        )

    # Retire edges/events.
    for row in retire_rows:
        law_file = str(row.get("law_file", ""))
        archived = str(row.get("archived_path", ""))
        if law_file and archived:
            src = f"file:{Path(law_file).name}"
            tgt = f"archive:{Path(archived).name}"
            upsert_node(src, Path(law_file).name, "law_file", str(row.get("from_state", "")))
            upsert_node(tgt, Path(archived).name, "archive", "deprecated")
            edges.append({"source": src, "target": tgt, "relation": "retire_to_archive", "weight": 1.0})
        events.append(
            {
                "timestamp": str(row.get("timestamp", "")),
                "event": "law_retire",
                "law_file": law_file,
                "from_state": str(row.get("from_state", "")),
                "to_state": str(row.get("to_state", "")),
                "maturity_score": _safe_float(row.get("maturity_score"), 0.0),
                "regression_rate": _safe_float(row.get("regression_rate"), 0.0),
            }
        )

    # Place nodes by kind in concentric rings.
    ring = {"concept": 1.0, "law_hyper": 2.0, "law_file": 2.5, "archive": 3.2}
    for node_id, node in nodes.items():
        x, y = _stable_point(node_id, ring.get(node.get("kind", ""), 2.8))
        node["x"] = round(x, 6)
        node["y"] = round(y, 6)

    summary = {
        "generated_utc": _iso_now(),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "event_count": len(events),
        "nodes": list(nodes.values()),
        "edges": edges,
        "events": events,
    }
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build evolution tree summary and event log.")
    parser.add_argument("--concept-units", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--hyper-law-candidates", default="no_stall/research/hyper_law_candidates.json")
    parser.add_argument("--lifecycle-report", default="no_stall/research/law_lifecycle_report.jsonl")
    parser.add_argument("--retire-report", default="no_stall/research/law_retire_report.jsonl")
    parser.add_argument(
        "--rule-files",
        nargs="+",
        default=[
            "no_stall/ab_test/law_candidate.json",
            "no_stall/ab_test/law_candidate.next.json",
            "no_stall/ab_test/law.json",
        ],
    )
    parser.add_argument("--output-json", default="no_stall/research/evolution_tree_summary.json")
    parser.add_argument("--output-jsonl", default="no_stall/research/evolution_tree.jsonl")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    concept_rows = _read_jsonl(Path(args.concept_units))
    hyper_candidates = _read_json(Path(args.hyper_law_candidates))
    lifecycle_rows = _read_jsonl(Path(args.lifecycle_report))
    retire_rows = _read_jsonl(Path(args.retire_report))
    rule_files = [Path(p) for p in args.rule_files]
    summary = build_tree(concept_rows, hyper_candidates, lifecycle_rows, retire_rows, rule_files)

    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_jsonl = Path(args.output_jsonl)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with out_jsonl.open("a", encoding="utf-8") as f:
        for ev in summary.get("events", []):
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")

    print(f"evolution_summary={out_json}")
    print(f"evolution_events={out_jsonl}")
    print(f"nodes={summary['node_count']} edges={summary['edge_count']} events={summary['event_count']}")


if __name__ == "__main__":
    main()
