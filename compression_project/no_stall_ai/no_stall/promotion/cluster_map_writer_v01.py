"""
cluster_map_writer_v01.py
Phase 5.1 - Cluster Map Writer (pattern_hash -> cluster_id, RECORD-KEEPER only).

The phase7c trust adapter resolves a record's cluster in this order:

    explicit cluster_id -> cluster_map -> record's own cluster_id -> UNKNOWN_CLUSTER

A phase7c ``PatternRecord`` has no cluster_id, so in practice everything hinges
on the cluster_map. This module *produces* that map at the moment a promotion is
decided and writes it to a JSON file; the adapter only reads it.

    Stage 3 decisions (promoted clusters)  ─┐
    Stage 2 network   (cluster -> node_ids) ├─> build_cluster_map ─> cluster map file
    node_id -> pattern_hash list (caller)   ─┘                            │
                                                                          v
                                      Phase7CTrustAdapterV01.from_cluster_map_file

Key = pattern_hash (NOT operation_name): one operation can be realized by
patterns in several clusters, so keying by operation_name misroutes; a
pattern_hash belongs to exactly one pattern.

Guarantees:
    - FROZEN CORE UNTOUCHED: no Stage 1-7 module is edited or runtime-imported.
      Decisions / network are read structurally (object attribute OR dict key).
    - NO GUESSING: a pattern_hash is only mapped when the caller states which
      node it realizes. A hash claimed by two different clusters in the same
      build is a conflict and is left OUT of the map (the adapter then reports
      UNKNOWN_CLUSTER + a warning, which flows into Stage 9 as before).
    - Non-promoted decisions (OBSERVE / REJECT by default) write nothing.
    - Writes are atomic (temp file + replace). Existing entries for other
      hashes are kept; an entry re-promoted into a different cluster is
      reassigned with a warning.

Map file (JSON):
    {
      "schema_version": "cluster_map_v01",
      "updated_at_utc": "...",
      "entries": {
        "<pattern_hash>": {
          "cluster_id": "cluster_00",
          "decision_id": "...",
          "promotion_type": "SOFT",
          "node_id": "Retry_Backoff_Strategy",
          "updated_at_utc": "..."
        }
      }
    }

Run as a script:
    python no_stall/promotion/cluster_map_writer_v01.py \
        --decisions reports/promotion_decision_v01.json \
        --network reports/pattern_network_v01.json \
        --members reports/promotion/pattern_hash_members_v01.json \
        [--out reports/promotion/cluster_map_v01.json]

    --members is a JSON object {node_id: [pattern_hash, ...]}.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

SCHEMA_VERSION = "cluster_map_v01"
DEFAULT_MAP_PATH = Path("reports/promotion/cluster_map_v01.json")
DEFAULT_PROMOTED_TYPES: Tuple[str, ...] = ("HARD", "SOFT")


# ============================================================================
# 1. STRUCTURAL READERS (dict OR object attribute)
# ============================================================================


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ============================================================================
# 2. BUILD
# ============================================================================


@dataclass(frozen=True)
class ClusterMapEntry:
    pattern_hash: str
    cluster_id: str
    decision_id: str
    promotion_type: str
    node_id: str


@dataclass(frozen=True)
class ClusterMapBuildResult:
    entries: Tuple[ClusterMapEntry, ...]
    conflicts: Tuple[str, ...] = field(default_factory=tuple)   # dropped hashes
    warnings: Tuple[str, ...] = field(default_factory=tuple)

    def as_map(self) -> Dict[str, str]:
        return {e.pattern_hash: e.cluster_id for e in self.entries}


def build_cluster_map(
    decisions: Iterable[Any],
    clusters: Iterable[Any],
    pattern_hashes_by_node: Mapping[str, Iterable[str]],
    *,
    promoted_types: Sequence[str] = DEFAULT_PROMOTED_TYPES,
) -> ClusterMapBuildResult:
    """Collect pattern_hash -> cluster_id for every promoted decision.

    ``clusters`` are Stage 2 clusters (``cluster_id`` + ``node_ids``);
    ``pattern_hashes_by_node`` says which phase7c pattern_hashes realize each
    node. Hashes claimed by more than one cluster are dropped as conflicts.
    """
    warnings: List[str] = []
    nodes_by_cluster: Dict[str, List[str]] = {}
    for c in clusters:
        cid = _get(c, "cluster_id", None)
        if cid:
            nodes_by_cluster[cid] = list(_get(c, "node_ids", []) or [])

    promoted = set(promoted_types)
    candidates: Dict[str, List[ClusterMapEntry]] = {}
    for d in decisions:
        ptype = _get(d, "promotion_type", "")
        if ptype not in promoted:
            continue
        cid = _get(d, "cluster_id", "")
        if cid not in nodes_by_cluster:
            warnings.append(f"promoted cluster {cid!r} not found in network; skipped")
            continue
        did = _get(d, "decision_id", "")
        for node_id in nodes_by_cluster[cid]:
            hashes = list(pattern_hashes_by_node.get(node_id, ()) or ())
            if not hashes:
                warnings.append(
                    f"node {node_id!r} in {cid!r} has no pattern_hash; not mapped"
                )
                continue
            for h in hashes:
                if not h:
                    continue
                candidates.setdefault(h, []).append(
                    ClusterMapEntry(h, cid, did, ptype, node_id)
                )

    entries: List[ClusterMapEntry] = []
    conflicts: List[str] = []
    for h in sorted(candidates):
        claims = candidates[h]
        cluster_ids = sorted({e.cluster_id for e in claims})
        if len(cluster_ids) > 1:
            conflicts.append(h)
            warnings.append(
                f"pattern_hash {h!r} claimed by clusters {cluster_ids}; left unmapped"
            )
            continue
        entries.append(claims[0])

    return ClusterMapBuildResult(
        entries=tuple(entries), conflicts=tuple(conflicts), warnings=tuple(warnings)
    )


# ============================================================================
# 3. STORE (JSON file; atomic write, merge with existing entries)
# ============================================================================


class ClusterMapStoreV01:
    def __init__(self, path: str | Path = DEFAULT_MAP_PATH) -> None:
        self.path = Path(path)

    def load_document(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {"schema_version": SCHEMA_VERSION, "entries": {}}
        with self.path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict) or not isinstance(data.get("entries"), dict):
            raise ValueError(f"malformed cluster map file: {self.path}")
        return data

    def load_map(self) -> Dict[str, str]:
        """pattern_hash -> cluster_id, the shape the adapter consumes."""
        entries = self.load_document()["entries"]
        return {
            h: e["cluster_id"]
            for h, e in entries.items()
            if isinstance(e, Mapping) and e.get("cluster_id")
        }

    def write(
        self, result: ClusterMapBuildResult, *, timestamp_utc: Optional[str] = None
    ) -> Tuple[str, ...]:
        """Merge ``result`` into the file. Returns merge warnings (reassignments).

        Conflicting hashes from this build are also removed from the file, so a
        stale mapping cannot keep routing a now-ambiguous pattern.
        """
        ts = timestamp_utc or _now()
        doc = self.load_document()
        entries: Dict[str, Any] = dict(doc["entries"])
        warnings: List[str] = []
        for h in result.conflicts:
            if h in entries:
                warnings.append(f"pattern_hash {h!r} removed from map (conflict)")
                entries.pop(h)
        for e in result.entries:
            prev = entries.get(e.pattern_hash)
            if isinstance(prev, Mapping) and prev.get("cluster_id") not in (
                None, e.cluster_id
            ):
                warnings.append(
                    f"pattern_hash {e.pattern_hash!r} reassigned "
                    f"{prev.get('cluster_id')!r} -> {e.cluster_id!r}"
                )
            entries[e.pattern_hash] = {
                "cluster_id": e.cluster_id,
                "decision_id": e.decision_id,
                "promotion_type": e.promotion_type,
                "node_id": e.node_id,
                "updated_at_utc": ts,
            }
        out = {
            "schema_version": SCHEMA_VERSION,
            "updated_at_utc": ts,
            "entries": dict(sorted(entries.items())),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(out, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
        return tuple(warnings)


def load_cluster_map(path: str | Path = DEFAULT_MAP_PATH) -> Dict[str, str]:
    """Read a cluster map file; a missing file yields an empty map."""
    return ClusterMapStoreV01(path).load_map()


def record_promotions(
    decisions: Iterable[Any],
    clusters: Iterable[Any],
    pattern_hashes_by_node: Mapping[str, Iterable[str]],
    *,
    path: str | Path = DEFAULT_MAP_PATH,
    promoted_types: Sequence[str] = DEFAULT_PROMOTED_TYPES,
    timestamp_utc: Optional[str] = None,
) -> Tuple[ClusterMapBuildResult, Tuple[str, ...]]:
    """Build + write in one call. Returns (build result, all warnings)."""
    result = build_cluster_map(
        decisions, clusters, pattern_hashes_by_node, promoted_types=promoted_types
    )
    merge_warnings = ClusterMapStoreV01(path).write(result, timestamp_utc=timestamp_utc)
    return result, tuple(result.warnings) + merge_warnings


# ============================================================================
# 4. CLI
# ============================================================================


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Write pattern_hash -> cluster_id map")
    p.add_argument("--decisions", required=True, help="Stage 3 report JSON")
    p.add_argument("--network", required=True, help="Stage 2 report JSON")
    p.add_argument("--members", required=True, help="{node_id: [pattern_hash]} JSON")
    p.add_argument("--out", default=str(DEFAULT_MAP_PATH))
    args = p.parse_args(argv)

    with open(args.decisions, encoding="utf-8") as fh:
        decisions = json.load(fh).get("decisions", [])
    with open(args.network, encoding="utf-8") as fh:
        clusters = json.load(fh).get("clusters", [])
    with open(args.members, encoding="utf-8") as fh:
        members = json.load(fh)

    result, warnings = record_promotions(decisions, clusters, members, path=args.out)
    print(json.dumps(
        {
            "out": args.out,
            "mapped": len(result.entries),
            "conflicts": list(result.conflicts),
            "warnings": list(warnings),
        },
        ensure_ascii=False, indent=2,
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
