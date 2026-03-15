from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
    except Exception:
        return []
    return rows


def _iso_to_dt(value: Any) -> datetime:
    text = str(value or "").strip()
    if not text:
        return datetime.fromtimestamp(0, tz=timezone.utc)
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except Exception:
        return datetime.fromtimestamp(0, tz=timezone.utc)


def _event_ts(event: Dict[str, Any]) -> datetime:
    return _iso_to_dt(event.get("timestamp"))


def _task_parent_id(task_event: Dict[str, Any]) -> str:
    raw_parent = task_event.get("parent_task_id", "")
    parent = str(raw_parent).strip()
    if raw_parent is not None and parent and parent.lower() not in {"none", "null"}:
        return parent
    derived = str(task_event.get("derived_from", "")).strip()
    return derived if derived.startswith("task_") else ""


def _restore_chain(task_id: str, task_events: Dict[str, Dict[str, Any]], parent_map: Dict[str, str]) -> List[str]:
    chain: List[str] = []
    seen = set()
    current = str(task_id).strip()
    while current and current not in seen:
        seen.add(current)
        chain.append(current)
        current = parent_map.get(current, "")
    chain.reverse()
    return chain


def _chain_score(total_improvement: float, final_confidence: float, chain_length: int) -> float:
    return (total_improvement * 0.6) + (final_confidence * 0.3) + (min(chain_length, 5) * 0.1)


def build_top_research_chains_v01(
    *,
    map_jsonl: Path,
    out_json: Path,
    out_md: Path,
    top_n: int = 10,
) -> Dict[str, Any]:
    events = _read_jsonl(map_jsonl)
    task_events: Dict[str, Dict[str, Any]] = {}
    parent_map: Dict[str, str] = {}
    law_events: List[Dict[str, Any]] = []
    unlinked_law_samples: List[Dict[str, str]] = []

    for row in events:
        node_type = str(row.get("node_type", row.get("type", ""))).strip().lower()
        if node_type == "task_created":
            task_id = str(row.get("task_id", "")).strip()
            if not task_id:
                continue
            old = task_events.get(task_id)
            if old is None or _event_ts(row) >= _event_ts(old):
                task_events[task_id] = row
                parent_map[task_id] = _task_parent_id(row)
        elif node_type == "law_candidate":
            law_events.append(row)

    chain_rows: List[Dict[str, Any]] = []
    for law in law_events:
        leaf = str(law.get("derived_from", "")).strip()
        if not leaf.startswith("task_"):
            leaf = str(law.get("task_id", "")).strip()
        if not leaf:
            if len(unlinked_law_samples) < 5:
                unlinked_law_samples.append(
                    {"law_id": str(law.get("law_id", "")), "reason": "no_task_link"}
                )
            continue
        chain_task_ids = _restore_chain(leaf, task_events, parent_map)
        if not chain_task_ids:
            if len(unlinked_law_samples) < 5:
                unlinked_law_samples.append(
                    {"law_id": str(law.get("law_id", "")), "reason": "chain_empty"}
                )
            continue
        chain_tasks = [task_events[t] for t in chain_task_ids if t in task_events]
        kinds = [str(t.get("kind", "")) for t in chain_tasks if str(t.get("kind", "")).strip()]
        phases = [str(t.get("research_phase", "")) for t in chain_tasks if str(t.get("research_phase", "")).strip()]
        total_improvement = _safe_float(law.get("improvement", 0.0), 0.0)
        final_confidence = _safe_float(law.get("confidence", 0.0), 0.0)
        latest_dt = _event_ts(law)
        score = _chain_score(total_improvement, final_confidence, len(chain_task_ids))
        chain_rows.append(
            {
                "root_task_id": chain_task_ids[0] if chain_task_ids else leaf,
                "leaf_task_id": leaf,
                "chain_task_ids": chain_task_ids,
                "chain_length": len(chain_task_ids),
                "task_kinds": kinds,
                "research_phases": phases,
                "law_id": str(law.get("law_id", "")),
                "metric": str(law.get("metric", "score")),
                "total_metric_improvement": round(total_improvement, 6),
                "final_confidence": round(final_confidence, 6),
                "latest_timestamp": latest_dt.isoformat(),
                "chain_score": round(score, 6),
            }
        )

    chain_rows.sort(
        key=lambda x: (
            _safe_float(x.get("chain_score", 0.0), 0.0),
            _safe_float(x.get("total_metric_improvement", 0.0), 0.0),
            _safe_float(x.get("final_confidence", 0.0), 0.0),
        ),
        reverse=True,
    )
    top_rows = chain_rows[: max(1, int(top_n))]

    payload = {
        "version": "top_research_chains_v01",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_map_jsonl": str(map_jsonl),
        "event_count": len(events),
        "task_event_count": len(task_events),
        "law_event_count": len(law_events),
        "linked_law_event_count": len(chain_rows),
        "unlinked_law_samples": unlinked_law_samples,
        "chain_count": len(chain_rows),
        "top_n": int(top_n),
        "chains": top_rows,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Top Research Chains v01",
        "",
        f"- chain_count: {payload['chain_count']}",
        f"- top_n: {payload['top_n']}",
        "",
    ]
    for i, row in enumerate(top_rows, start=1):
        task_chain = " -> ".join(row.get("chain_task_ids", []))
        if row.get("law_id"):
            task_chain = f"{task_chain} -> {row.get('law_id')}"
        lines.extend(
            [
                f"## {i})",
                "",
                task_chain if task_chain else str(row.get("leaf_task_id", "")),
                f"- length: {row.get('chain_length', 0)}",
                f"- kinds: {' -> '.join(row.get('task_kinds', []))}",
                f"- phases: {' -> '.join(row.get('research_phases', []))}",
                f"- metric gain: +{row.get('total_metric_improvement', 0.0)}",
                f"- confidence: {row.get('final_confidence', 0.0)}",
                f"- chain_score: {row.get('chain_score', 0.0)}",
                f"- latest: {row.get('latest_timestamp', '')}",
                "",
            ]
        )
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return payload


def main() -> None:
    p = argparse.ArgumentParser(description="Build top research chains from research_map.jsonl.")
    p.add_argument("--map-jsonl", default="no_stall/research/queue/research_map.jsonl")
    p.add_argument("--out-json", default="no_stall/research/top_research_chains_v01.json")
    p.add_argument("--out-md", default="no_stall/research/top_research_chains_v01.md")
    p.add_argument("--top-n", type=int, default=10)
    args = p.parse_args()

    payload = build_top_research_chains_v01(
        map_jsonl=Path(args.map_jsonl),
        out_json=Path(args.out_json),
        out_md=Path(args.out_md),
        top_n=max(1, int(args.top_n)),
    )
    print(f"top_research_chains_json={args.out_json}")
    print(f"top_research_chains_count={payload.get('chain_count', 0)}")


if __name__ == "__main__":
    main()
