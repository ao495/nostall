"""Parallel merge of insight seeds into concepts (compatible output)."""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

try:
    from no_stall.research.merge_seed_to_concepts import (
        _append_unique_units,
        _cluster_key,
        _read_jsonl,
        _to_concept_unit,
        merge_to_concepts,
    )
except ModuleNotFoundError:
    from merge_seed_to_concepts import (  # type: ignore
        _append_unique_units,
        _cluster_key,
        _read_jsonl,
        _to_concept_unit,
        merge_to_concepts,
    )


def _local_bucketize(seeds: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    bucket: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for seed in seeds:
        bucket[_cluster_key(seed)].append(seed)
    return dict(bucket)


def _split_batches(rows: List[Dict[str, Any]], batch_size: int) -> List[List[Dict[str, Any]]]:
    if batch_size <= 0:
        batch_size = 200
    return [rows[i : i + batch_size] for i in range(0, len(rows), batch_size)]


def _merge_partial_buckets(partials: List[Dict[str, List[Dict[str, Any]]]]) -> Dict[str, List[Dict[str, Any]]]:
    merged: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for p in partials:
        for k, v in p.items():
            merged[k].extend(v)
    return merged


def _concepts_from_buckets(merged: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    concepts: List[Dict[str, Any]] = []
    # keep deterministic order
    for key in sorted(merged.keys()):
        group = merged[key]
        if not group:
            continue
        # reuse serial merge logic per cluster for strict compatibility
        concepts.extend(merge_to_concepts(group))
    return concepts


def _density_map(concepts: List[Dict[str, Any]]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for c in concepts:
        cid = str(c.get("id", ""))
        density = float(c.get("density", 0.0))
        out[cid] = density
    return out


def run_parallel(
    seed_jsonl: Path,
    out_concepts_jsonl: Path,
    concept_units_jsonl: Path,
    out_summary_json: Path,
    *,
    batch_size: int,
    max_workers: int,
    benchmark_serial: bool,
) -> Dict[str, Any]:
    started = time.perf_counter()
    seeds = _read_jsonl(seed_jsonl)

    mode = "parallel"
    fallback_reason = ""

    if not seeds:
        concepts: List[Dict[str, Any]] = []
        concept_units: List[Dict[str, Any]] = []
        appended = 0
        skipped = 0
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        summary = {
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "mode": mode,
            "seed_count": 0,
            "concept_count": 0,
            "concept_unit_count": 0,
            "concept_units_appended": appended,
            "concept_units_skipped_existing": skipped,
            "out_concepts_jsonl": str(out_concepts_jsonl),
            "concept_units_jsonl": str(concept_units_jsonl),
            "elapsed_ms": elapsed_ms,
            "fallback_reason": fallback_reason,
        }
        out_concepts_jsonl.parent.mkdir(parents=True, exist_ok=True)
        out_concepts_jsonl.write_text("", encoding="utf-8")
        out_summary_json.parent.mkdir(parents=True, exist_ok=True)
        out_summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return summary

    batches = _split_batches(seeds, batch_size)
    partials: List[Dict[str, List[Dict[str, Any]]]] = []

    try:
        with ProcessPoolExecutor(max_workers=max(1, max_workers)) as ex:
            futures = [ex.submit(_local_bucketize, b) for b in batches]
            for fut in as_completed(futures):
                partials.append(fut.result())
        merged = _merge_partial_buckets(partials)
        concepts = _concepts_from_buckets(merged)
    except Exception as e:
        mode = "serial_fallback"
        fallback_reason = str(e)
        concepts = merge_to_concepts(seeds)

    concept_units = [_to_concept_unit(c) for c in concepts]

    out_concepts_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with out_concepts_jsonl.open("w", encoding="utf-8") as f:
        for c in concepts:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    appended, skipped = _append_unique_units(concept_units_jsonl, concept_units)

    benchmark: Dict[str, Any] = {}
    if benchmark_serial:
        serial_start = time.perf_counter()
        serial_concepts = merge_to_concepts(seeds)
        serial_ms = int((time.perf_counter() - serial_start) * 1000)
        p_map = _density_map(concepts)
        s_map = _density_map(serial_concepts)
        diff_keys = set(p_map.keys()) ^ set(s_map.keys())
        density_diff = sum(abs(p_map.get(k, 0.0) - s_map.get(k, 0.0)) for k in (set(p_map.keys()) & set(s_map.keys())))
        benchmark = {
            "serial_elapsed_ms": serial_ms,
            "parallel_concept_count": len(concepts),
            "serial_concept_count": len(serial_concepts),
            "concept_key_diff_count": len(diff_keys),
            "density_diff_sum": round(density_diff, 6),
        }

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "seed_count": len(seeds),
        "concept_count": len(concepts),
        "concept_unit_count": len(concept_units),
        "concept_units_appended": appended,
        "concept_units_skipped_existing": skipped,
        "out_concepts_jsonl": str(out_concepts_jsonl),
        "concept_units_jsonl": str(concept_units_jsonl),
        "elapsed_ms": elapsed_ms,
        "batch_size": batch_size,
        "max_workers": max_workers,
        "fallback_reason": fallback_reason,
        "benchmark": benchmark,
    }
    out_summary_json.parent.mkdir(parents=True, exist_ok=True)
    out_summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Parallel merge insight seeds into concepts.")
    parser.add_argument("--seed-jsonl", default="no_stall/research/seed_candidates.jsonl")
    parser.add_argument("--out-concepts-jsonl", default="no_stall/research/insight_concepts.jsonl")
    parser.add_argument("--concept-units-jsonl", default="no_stall/research/concept_units.jsonl")
    parser.add_argument("--out-summary-json", default="no_stall/research/insight_concepts_summary.json")
    parser.add_argument("--batch-size", type=int, default=200)
    parser.add_argument("--max-workers", type=int, default=4)
    parser.add_argument("--benchmark-serial", action="store_true")
    args = parser.parse_args()

    summary = run_parallel(
        seed_jsonl=Path(args.seed_jsonl),
        out_concepts_jsonl=Path(args.out_concepts_jsonl),
        concept_units_jsonl=Path(args.concept_units_jsonl),
        out_summary_json=Path(args.out_summary_json),
        batch_size=args.batch_size,
        max_workers=args.max_workers,
        benchmark_serial=args.benchmark_serial,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
