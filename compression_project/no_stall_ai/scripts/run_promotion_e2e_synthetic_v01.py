"""
run_promotion_e2e_synthetic_v01.py
End-to-end smoke of the Knowledge Promotion Layer on SYNTHETIC data:

    experience_db -> Stage 1 -> Stage 2 -> Stage 3 (decisions)
    phase7c snapshot -> theme link -> cluster map file -> phase7c adapter
    per observation run, per promoted cluster:
        soft-gate audit -> Stage 7 collect -> Stage 8 overlay + Stage 5 evaluate
        -> Stage 9 append -> Stage 6 lifecycle -> Stage 10 decay cap

WIRING ONLY. No frozen stage (1-7) is edited; this script just calls them in the
documented order. Two small glue rules live here, stated explicitly:

  * cluster-level trust: a promoted cluster usually has several patterns, but
    Stage 8 takes one signal set + one decay_factor. The glue takes the UNION
    of degradation signals and the MINIMUM decay_factor of the cluster's
    patterns (conservative: one degrading pattern degrades the cluster).
  * unresolved patterns: records the adapter resolves to UNKNOWN_CLUSTER belong
    to no cluster, so their warnings are attached to every Stage 9 event of
    that run, prefixed with the pattern_hash, so nothing is silently dropped.

Data: data/synthetic/promotion_e2e_v01/ (see
scripts/generate_promotion_e2e_synthetic_v01.py). Outputs go to --out-dir:
cluster_map_v01.json, lifecycle_history_v01.jsonl, e2e_report_v01.json.

Run (from compression_project/no_stall_ai):
    python scripts/run_promotion_e2e_synthetic_v01.py \
        [--data-dir data/synthetic/promotion_e2e_v01] \
        [--out-dir reports/promotion/e2e_synthetic_v01]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from no_stall.promotion.cluster_map_writer_v01 import record_promotions
from no_stall.promotion.evidence_convergence_v01 import detect_convergence, load_evidence
from no_stall.promotion.outcome_collector_v01 import OutcomeCollectorV01
from no_stall.promotion.pattern_network_v01 import PatternNetworkBuilder
from no_stall.promotion.pattern_theme_linker_v01 import (
    link_patterns_to_themes,
    load_records,
)
from no_stall.promotion.phase7c_trust_adapter_v01 import (
    DEGRADATION_ATTRS,
    UNKNOWN_CLUSTER,
    DegradationSignalsLike,
    Phase7CTrustAdapterResult,
    Phase7CTrustAdapterV01,
)
from no_stall.promotion.promotion_decision_v01 import PromotionDecisionEngine
from no_stall.promotion.promotion_loop_runner_v01 import PromotionLoopRunnerV01
from no_stall.promotion.stage10_decay_cap_overlay_v01 import DecayCapOverlayV01
from no_stall.promotion.stage78_composable_runner_v01 import Stage78ComposableRunnerV01
from no_stall.promotion.stage9_lifecycle_persistence_v01 import (
    LifecyclePersistenceStoreV01,
    build_event,
)

DEFAULT_DATA_DIR = Path("data/synthetic/promotion_e2e_v01")
DEFAULT_OUT_DIR = Path("reports/promotion/e2e_synthetic_v01")
PROMOTED_TYPES = ("HARD", "SOFT")


def _load_jsonl(path: Path) -> List[Dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def aggregate_cluster_trust(
    adapted: Sequence[Phase7CTrustAdapterResult],
) -> tuple[DegradationSignalsLike, float | None]:
    """Union of signals, minimum decay_factor (see module docstring)."""
    flags = {
        a: any(getattr(r.trust_signals, a) for r in adapted) for a in DEGRADATION_ATTRS
    }
    decays = [r.decay_factor for r in adapted if r.decay_factor is not None]
    return DegradationSignalsLike(**flags), (min(decays) if decays else None)


def run_pipeline(data_dir: Path = DEFAULT_DATA_DIR, out_dir: Path = DEFAULT_OUT_DIR) -> Dict:
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    map_path = out_dir / "cluster_map_v01.json"
    history_path = out_dir / "lifecycle_history_v01.jsonl"
    if history_path.exists():
        history_path.unlink()  # each smoke run starts a fresh history

    # ---- Stage 1-3 -------------------------------------------------------
    convergence = detect_convergence(load_evidence(data_dir / "experience_db.jsonl"))
    network = PatternNetworkBuilder().build(convergence)
    decisions = PromotionDecisionEngine().evaluate(network)

    # ---- theme link + cluster map (at promotion time) --------------------
    run_files = sorted(data_dir.glob("phase7c_run_*.json"))
    all_records: List[Dict[str, Any]] = []
    for f in run_files:
        all_records.extend(load_records(f))
    node_ids = [n for c in network.clusters for n in c.node_ids]
    link = link_patterns_to_themes(all_records, node_ids=node_ids)
    map_result, map_warnings = record_promotions(
        decisions, network.clusters, link.as_members(), path=map_path
    )
    adapter = Phase7CTrustAdapterV01.from_cluster_map_file(map_path)

    # ---- observation runs ----------------------------------------------
    collector = OutcomeCollectorV01()
    stage78 = Stage78ComposableRunnerV01(collector=collector)
    store = LifecyclePersistenceStoreV01(history_path)
    stage6 = PromotionLoopRunnerV01()
    stage10 = DecayCapOverlayV01()
    promoted = [d for d in decisions if d.promotion_type in PROMOTED_TYPES]

    runs: List[Dict[str, Any]] = []
    for idx, f in enumerate(run_files, start=1):
        records = load_records(f)
        adapted = adapter.adapt_many(records)
        by_cluster: Dict[str, List[Phase7CTrustAdapterResult]] = {}
        hashes_by_cluster: Dict[str, List[str]] = {}
        unresolved: List[str] = []
        for rec, res in zip(records, adapted):
            by_cluster.setdefault(res.cluster_id, []).append(res)
            hashes_by_cluster.setdefault(res.cluster_id, []).append(rec["pattern_hash"])
            if res.cluster_id == UNKNOWN_CLUSTER:
                unresolved.extend(f"{rec['pattern_hash']}: {w}" for w in res.warnings)

        audit_rows = _load_jsonl(data_dir / f"soft_gate_audit_run_{idx:02d}.jsonl")
        clusters_out: List[Dict[str, Any]] = []
        for d in promoted:
            members = by_cluster.get(d.cluster_id, [])
            signals, decay = aggregate_cluster_trust(members)
            outcomes = collector.collect_from_soft_gate_audit(
                audit_rows, decision_id=d.decision_id, cluster_id=d.cluster_id
            )
            r78 = stage78.run(d, outcomes, signals, decay_factor=decay)
            store.append(build_event(
                r78, run_id=f"syn_run_{idx:02d}", source=f.name,
                source_commit="synthetic", warnings=unresolved,
            ))
            lifecycle = stage6.run(d, r78.evaluation)
            capped = stage10.apply_from_store(lifecycle, store)
            clusters_out.append({
                "cluster_id": d.cluster_id,
                "patterns": sorted(hashes_by_cluster.get(d.cluster_id, [])),
                "decay_factor": decay,
                "injected_signals": list(r78.injected_tokens),
                "outcomes": len(outcomes),
                "stability_status": r78.evaluation.stability_status,
                "governance_unlocked": r78.governance_unlocked,
                "stage6_lifecycle": lifecycle.lifecycle_status,
                "stage10_effective": capped.effective_lifecycle_status,
                "stage10_cap_applied": capped.cap_applied,
                "stage10_cap_reason": capped.cap_reason,
            })
        runs.append({
            "run": f.name,
            "unknown_patterns": sorted(
                rec["pattern_hash"] for rec, res in zip(records, adapted)
                if res.cluster_id == UNKNOWN_CLUSTER
            ),
            "clusters": clusters_out,
        })

    report = {
        "schema_version": "promotion_e2e_synthetic_v01",
        "synthetic": True,
        "decisions": [
            {"decision_id": d.decision_id, "cluster_id": d.cluster_id,
             "promotion_type": d.promotion_type, "final_score": d.final_score}
            for d in decisions
        ],
        "network_clusters": {c.cluster_id: list(c.node_ids) for c in network.clusters},
        "theme_link": {
            "auto_linked": dict(link.auto_linked),
            "ambiguous": {h: list(t) for h, t in link.ambiguous.items()},
            "unmatched": list(link.unmatched),
        },
        "cluster_map": map_result.as_map(),
        "cluster_map_warnings": list(map_warnings),
        "runs": runs,
        "stage9_events": len(store.load_all()),
        "stage9_warnings_last_event": list(store.load_all()[-1].warnings)
        if promoted else [],
    }
    with (out_dir / "e2e_report_v01.json").open("w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return report


def main() -> int:
    p = argparse.ArgumentParser(description="Promotion layer E2E on synthetic data")
    p.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    p.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    args = p.parse_args()
    report = run_pipeline(Path(args.data_dir), Path(args.out_dir))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
