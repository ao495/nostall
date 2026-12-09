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
    - SNAPSHOT, NOT MERGE: Stage 2 renumbers cluster_ids by size on every
      rebuild, so each write replaces the whole map with the current network's
      promoted clusters and records that network (fingerprint + cluster ->
      node_ids). Entries dropped or reassigned versus the previous file are
      reported as warnings. Writes are atomic (temp file + replace).

Map file (JSON):
    {
      "schema_version": "cluster_map_v01",
      "updated_at_utc": "...",
      "network_fingerprint": "<sha256[:16] of cluster -> node_ids>",
      "network_clusters": {"cluster_00": ["node_a", "node_b"]},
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
        --records pattern_registry.json [--records phase7c_snapshot.json] \
        [--members reports/promotion/pattern_hash_members_v01.json] \
        [--out reports/promotion/cluster_map_v01.json]

    --records: phase7c snapshot / pattern_registry.json; each pattern_hash is
               linked to a theme node automatically (pattern_theme_linker_v01).
    --members: manual {node_id: [pattern_hash, ...]}; wins over automatic links.
    At least one of the two is required.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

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
    network_fingerprint: str = ""
    network_clusters: Mapping[str, Tuple[str, ...]] = field(default_factory=dict)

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
        entries=tuple(entries),
        conflicts=tuple(conflicts),
        warnings=tuple(warnings),
        network_fingerprint=network_fingerprint(nodes_by_cluster),
        network_clusters={
            cid: tuple(sorted(n)) for cid, n in sorted(nodes_by_cluster.items())
        },
    )


def network_fingerprint(nodes_by_cluster: Mapping[str, Iterable[str]]) -> str:
    """Stable short hash of the cluster -> node_ids layout the map was built on.

    cluster_ids are positional (renumbered by size on every Stage 2 rebuild), so
    the map is only meaningful together with the network that produced it.
    """
    canon = json.dumps(
        {cid: sorted(nodes) for cid, nodes in sorted(nodes_by_cluster.items())},
        sort_keys=True, ensure_ascii=False,
    )
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]


# ============================================================================
# 3. STORE (JSON file; atomic snapshot write)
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
        """Replace the file with ``result`` (a snapshot of the current network).

        cluster_ids are renumbered on every network rebuild, so entries from an
        earlier build are NOT carried over: a hash not promoted in this build
        drops out (the adapter then reports UNKNOWN_CLUSTER + a warning).
        Returns warnings describing what changed versus the previous file.
        """
        ts = timestamp_utc or _now()
        try:
            prev_doc = self.load_document()
        except (ValueError, json.JSONDecodeError):
            prev_doc = {"entries": {}}
        prev_entries = prev_doc.get("entries", {})
        warnings: List[str] = []
        prev_fp = prev_doc.get("network_fingerprint")
        if prev_fp and prev_fp != result.network_fingerprint:
            warnings.append(
                f"network changed ({prev_fp} -> {result.network_fingerprint}); "
                "map rebuilt from the current network only"
            )
        new_map = result.as_map()
        for h, e in sorted(prev_entries.items()):
            old_cid = e.get("cluster_id") if isinstance(e, Mapping) else None
            if h not in new_map:
                warnings.append(f"pattern_hash {h!r} dropped (was {old_cid!r})")
            elif old_cid != new_map[h]:
                warnings.append(
                    f"pattern_hash {h!r} reassigned {old_cid!r} -> {new_map[h]!r}"
                )

        out = {
            "schema_version": SCHEMA_VERSION,
            "updated_at_utc": ts,
            "network_fingerprint": result.network_fingerprint,
            "network_clusters": {
                cid: list(nodes) for cid, nodes in result.network_clusters.items()
            },
            "entries": {
                e.pattern_hash: {
                    "cluster_id": e.cluster_id,
                    "decision_id": e.decision_id,
                    "promotion_type": e.promotion_type,
                    "node_id": e.node_id,
                    "updated_at_utc": ts,
                }
                for e in sorted(result.entries, key=lambda x: x.pattern_hash)
            },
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
    p.add_argument(
        "--records", action="append", default=[],
        help="phase7c snapshot / pattern_registry.json (auto theme link; repeatable)",
    )
    p.add_argument("--members", help="manual {node_id: [pattern_hash]} JSON (wins)")
    p.add_argument("--out", default=str(DEFAULT_MAP_PATH))
    args = p.parse_args(argv)
    if not args.records and not args.members:
        p.error("give --records and/or --members")

    with open(args.decisions, encoding="utf-8") as fh:
        decisions = json.load(fh).get("decisions", [])
    with open(args.network, encoding="utf-8") as fh:
        network = json.load(fh)
    clusters = network.get("clusters", [])
    manual: Dict[str, List[str]] = {}
    if args.members:
        with open(args.members, encoding="utf-8") as fh:
            manual = json.load(fh)

    link_summary: Dict[str, Any] = {}
    link_warnings: Tuple[str, ...] = ()
    if args.records:
        from no_stall.promotion.pattern_theme_linker_v01 import (
            link_patterns_to_themes,
            load_records,
        )

        records: List[Dict[str, Any]] = []
        for path in args.records:
            records.extend(load_records(path))
        node_ids = [n for c in clusters for n in (c.get("node_ids") or [])]
        link = link_patterns_to_themes(records, node_ids=node_ids, overrides=manual)
        members: Mapping[str, Iterable[str]] = link.as_members()
        link_warnings = link.warnings
        link_summary = {
            "records": len(records),
            "auto_linked": len(link.auto_linked),
            "manual_linked": len(link.manual_linked),
            "ambiguous": len(link.ambiguous),
            "unmatched": len(link.unmatched),
        }
    else:
        members = manual

    result, warnings = record_promotions(decisions, clusters, members, path=args.out)
    print(json.dumps(
        {
            "out": args.out,
            "link": link_summary,
            "mapped": len(result.entries),
            "conflicts": list(result.conflicts),
            "warnings": list(link_warnings) + list(warnings),
        },
        ensure_ascii=False, indent=2,
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
