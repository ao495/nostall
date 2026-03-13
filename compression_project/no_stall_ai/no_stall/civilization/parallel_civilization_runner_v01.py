from __future__ import annotations

import argparse
import json
import random
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from ..branch.branch_cli_v01 import BranchStoreV01
from .civilization_mutator_v01 import build_genome_v01, generate_next_generation_v01
from .continuous_scheduler_v01 import run_continuous_scheduler_v01
from ..law.law_engine_v01 import (
    apply_law_bias_v01,
    build_law_evolution_v01,
    build_policy_hints_v01,
    load_law_candidates_v01,
    write_policy_hints_v01,
)
from ..research.build_law_influence_dashboard_v01 import build_law_influence_dashboard_v01
from ..research.build_law_family_leaderboard_v01 import build_law_family_leaderboard_v01
from ..research.build_law_family_environment_heatmap_v01 import build_law_family_environment_heatmap_v01
from ..research.build_mini_candidates_from_law_v01 import build_mini_candidates_from_law_v01
from ..research.sandbox_breaker.evaluator_bridge_v01 import build_population_evaluator_v01


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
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


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(row, ensure_ascii=False) + "\n")
    except PermissionError:
        fb = Path("no_stall/research/exp/parallel_civilization_jsonl_fallback.jsonl")
        fb.parent.mkdir(parents=True, exist_ok=True)
        with fb.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(row, ensure_ascii=False) + "\n")


def _write_json(path: str | Path, payload: Dict[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except PermissionError:
        fb = Path("no_stall/research/exp/parallel_civilization_json_fallback.json")
        fb.parent.mkdir(parents=True, exist_ok=True)
        fb.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _build_law_index_from_run_dir(run_dir: str | Path) -> Dict[str, float]:
    p = Path(run_dir) / "law_candidates_from_hypothesis_v01.json"
    payload = _read_json(p)
    laws = payload.get("law_candidates", [])
    if not isinstance(laws, list):
        laws = []
    out: Dict[str, float] = {}
    for row in laws:
        if not isinstance(row, dict):
            continue
        law_id = str(row.get("id", "")).strip()
        if not law_id:
            continue
        out[law_id] = _safe_float(row.get("confidence", 0.0), 0.0)
    return out


def _build_law_cross_civ_eval_v01(
    *,
    rows: List[Dict[str, Any]],
    winner_civilization_id: str,
    law_mutations_json: str,
    output_json: str,
    min_confidence: float = 0.60,
) -> Dict[str, Any]:
    mutations_payload = _read_json(Path(law_mutations_json))
    law_mutations = mutations_payload.get("law_mutations", [])
    if not isinstance(law_mutations, list):
        law_mutations = []

    civ_indexes: Dict[str, Dict[str, float]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        civ_id = str(row.get("civilization_id", "")).strip()
        if not civ_id:
            continue
        civ_indexes[civ_id] = _build_law_index_from_run_dir(row.get("run_dir", ""))

    other_civs = [cid for cid in civ_indexes.keys() if cid != str(winner_civilization_id)]
    eval_rows: List[Dict[str, Any]] = []
    for mut in law_mutations:
        if not isinstance(mut, dict):
            continue
        law_id = str(mut.get("id", "")).strip()
        parent_law_id = str(mut.get("law_parent_id", mut.get("parent_law_id", ""))).strip()
        if not law_id or not parent_law_id:
            continue
        hit = 0
        conf_sum = 0.0
        for cid in other_civs:
            conf = _safe_float(civ_indexes.get(cid, {}).get(parent_law_id, 0.0), 0.0)
            if conf >= float(min_confidence):
                hit += 1
            conf_sum += conf
        total = len(other_civs)
        hit_rate = (hit / total) if total > 0 else 0.0
        mean_conf = (conf_sum / total) if total > 0 else 0.0
        generalization_score = hit_rate * mean_conf
        eval_rows.append(
            {
                "law_id": law_id,
                "parent_law_id": parent_law_id,
                "law_family_id": str(mut.get("law_family_id", "")).strip(),
                "target_civilization_count": total,
                "hit_count": hit,
                "hit_rate": round(hit_rate, 6),
                "mean_confidence": round(mean_conf, 6),
                "generalization_score": round(generalization_score, 6),
            }
        )
    eval_rows.sort(key=lambda x: _safe_float(x.get("generalization_score", 0.0), 0.0), reverse=True)
    payload = {
        "version": "v0.1",
        "winner_civilization_id": str(winner_civilization_id),
        "cross_civ_eval": eval_rows,
        "kpi": {
            "count": len(eval_rows),
            "avg_generalization_score": (
                sum(_safe_float(r.get("generalization_score", 0.0), 0.0) for r in eval_rows) / len(eval_rows)
                if eval_rows
                else 0.0
            ),
        },
    }
    _write_json(output_json, payload)
    return payload


def _build_dashboard_payload(summary: Dict[str, Any]) -> Dict[str, Any]:
    civilizations = summary.get("civilizations", [])
    if not isinstance(civilizations, list):
        civilizations = []

    ranked = sorted(
        [r for r in civilizations if isinstance(r, dict)],
        key=lambda r: _safe_float(r.get("avg_winner_score", 0.0), 0.0),
        reverse=True,
    )
    return {
        "version": "v0.1",
        "generated_utc": _now_iso(),
        "run_id": summary.get("run_id"),
        "civilization_count": len(ranked),
        "kpi": summary.get("kpi", {}),
        "civilizations": ranked,
    }


def _compute_selection_scores(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not rows:
        return rows
    max_law = max((_safe_int(r.get("law_candidate_count", 0), 0) for r in rows), default=1)
    max_tput = max((_safe_float(r.get("avg_experiments_per_min", 0.0), 0.0) for r in rows), default=1.0)
    max_breach = max((_safe_int(r.get("budget_breach_count", 0), 0) for r in rows), default=1)
    max_law = max(1, max_law)
    max_tput = max(1e-9, max_tput)
    max_breach = max(1, max_breach)

    scored: List[Dict[str, Any]] = []
    for row in rows:
        avg_winner_score = _safe_float(row.get("avg_winner_score", 0.0), 0.0)
        validated_rate = _safe_float(row.get("validated_rate", 0.0), 0.0)
        law_norm = _safe_int(row.get("law_candidate_count", 0), 0) / max_law
        tput_norm = _safe_float(row.get("avg_experiments_per_min", 0.0), 0.0) / max_tput
        breach_norm = _safe_int(row.get("budget_breach_count", 0), 0) / max_breach
        w = {"score": 0.50, "validated": 0.25, "law": 0.15, "tput": 0.10, "breach": 0.10}
        score_contrib = w["score"] * avg_winner_score
        validated_contrib = w["validated"] * validated_rate
        law_contrib = w["law"] * law_norm
        tput_contrib = w["tput"] * tput_norm
        breach_contrib = -w["breach"] * breach_norm
        selection_score = score_contrib + validated_contrib + law_contrib + tput_contrib + breach_contrib
        row_copy = dict(row)
        row_copy["selection_score"] = round(selection_score, 6)
        row_copy["selection_score_total"] = round(selection_score, 6)
        row_copy["selection_score_score_contrib"] = round(score_contrib, 6)
        row_copy["selection_score_validated_contrib"] = round(validated_contrib, 6)
        row_copy["selection_score_law_contrib"] = round(law_contrib, 6)
        row_copy["selection_score_tput_contrib"] = round(tput_contrib, 6)
        row_copy["selection_score_breach_contrib"] = round(breach_contrib, 6)
        row_copy["selection_score_components"] = {
            "raw": {
                "score": round(avg_winner_score, 6),
                "validated": round(validated_rate, 6),
                "law": int(_safe_int(row.get("law_candidate_count", 0), 0)),
                "tput": round(_safe_float(row.get("avg_experiments_per_min", 0.0), 0.0), 6),
                "breach": int(_safe_int(row.get("budget_breach_count", 0), 0)),
            },
            "norm": {
                "score": round(avg_winner_score, 6),
                "validated": round(validated_rate, 6),
                "law": round(law_norm, 6),
                "tput": round(tput_norm, 6),
                "breach": round(breach_norm, 6),
            },
            "weights": w,
            "contrib": {
                "score_contrib": round(score_contrib, 6),
                "validated_contrib": round(validated_contrib, 6),
                "law_contrib": round(law_contrib, 6),
                "tput_contrib": round(tput_contrib, 6),
                "breach_contrib": round(breach_contrib, 6),
            },
            "total": round(selection_score, 6),
        }
        scored.append(row_copy)
    return scored


def _environment_weights(profile: str) -> Dict[str, float]:
    # weights for: avg_winner_score, validated_rate, law_norm, tput_norm, breach_norm(penalty)
    profile = str(profile or "default")
    if profile == "reasoning_heavy":
        return {"score": 0.60, "validated": 0.20, "law": 0.12, "tput": 0.08, "breach": 0.10}
    if profile == "exploration_heavy":
        return {"score": 0.35, "validated": 0.20, "law": 0.15, "tput": 0.30, "breach": 0.10}
    if profile == "generalization_heavy":
        return {"score": 0.40, "validated": 0.35, "law": 0.15, "tput": 0.10, "breach": 0.10}
    return {"score": 0.50, "validated": 0.25, "law": 0.15, "tput": 0.10, "breach": 0.10}


def _compute_selection_scores_v02(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not rows:
        return rows
    max_law = max((_safe_int(r.get("law_candidate_count", 0), 0) for r in rows), default=1)
    max_tput = max((_safe_float(r.get("avg_experiments_per_min", 0.0), 0.0) for r in rows), default=1.0)
    max_breach = max((_safe_int(r.get("budget_breach_count", 0), 0) for r in rows), default=1)
    max_law = max(1, max_law)
    max_tput = max(1e-9, max_tput)
    max_breach = max(1, max_breach)

    scored: List[Dict[str, Any]] = []
    for row in rows:
        avg_winner_score = _safe_float(row.get("avg_winner_score", 0.0), 0.0)
        validated_rate = _safe_float(row.get("validated_rate", 0.0), 0.0)
        law_norm = _safe_int(row.get("law_candidate_count", 0), 0) / max_law
        tput_norm = _safe_float(row.get("avg_experiments_per_min", 0.0), 0.0) / max_tput
        breach_norm = _safe_int(row.get("budget_breach_count", 0), 0) / max_breach
        profile = str(row.get("environment_profile", "default"))
        w = _environment_weights(profile)
        score_contrib = w["score"] * avg_winner_score
        validated_contrib = w["validated"] * validated_rate
        law_contrib = w["law"] * law_norm
        tput_contrib = w["tput"] * tput_norm
        breach_contrib = -w["breach"] * breach_norm
        selection_score = score_contrib + validated_contrib + law_contrib + tput_contrib + breach_contrib
        row_copy = dict(row)
        row_copy["selection_score"] = round(selection_score, 6)
        row_copy["selection_score_total"] = round(selection_score, 6)
        row_copy["selection_score_score_contrib"] = round(score_contrib, 6)
        row_copy["selection_score_validated_contrib"] = round(validated_contrib, 6)
        row_copy["selection_score_law_contrib"] = round(law_contrib, 6)
        row_copy["selection_score_tput_contrib"] = round(tput_contrib, 6)
        row_copy["selection_score_breach_contrib"] = round(breach_contrib, 6)
        row_copy["selection_score_components"] = {
            "raw": {
                "score": round(avg_winner_score, 6),
                "validated": round(validated_rate, 6),
                "law": int(_safe_int(row.get("law_candidate_count", 0), 0)),
                "tput": round(_safe_float(row.get("avg_experiments_per_min", 0.0), 0.0), 6),
                "breach": int(_safe_int(row.get("budget_breach_count", 0), 0)),
            },
            "norm": {
                "score": round(avg_winner_score, 6),
                "validated": round(validated_rate, 6),
                "law": round(law_norm, 6),
                "tput": round(tput_norm, 6),
                "breach": round(breach_norm, 6),
            },
            "weights": {
                "score": round(_safe_float(w.get("score", 0.0), 0.0), 6),
                "validated": round(_safe_float(w.get("validated", 0.0), 0.0), 6),
                "law": round(_safe_float(w.get("law", 0.0), 0.0), 6),
                "tput": round(_safe_float(w.get("tput", 0.0), 0.0), 6),
                "breach": round(_safe_float(w.get("breach", 0.0), 0.0), 6),
            },
            "contrib": {
                "score_contrib": round(score_contrib, 6),
                "validated_contrib": round(validated_contrib, 6),
                "law_contrib": round(law_contrib, 6),
                "tput_contrib": round(tput_contrib, 6),
                "breach_contrib": round(breach_contrib, 6),
            },
            "total": round(selection_score, 6),
        }
        scored.append(row_copy)
    return scored


def _build_environment_kpi_v01(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    envs: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        profile = str(row.get("environment_profile", "")).strip()
        if not profile:
            continue
        node = envs.setdefault(
            profile,
            {
                "environment_profile": profile,
                "count": 0,
                "selection_sum": 0.0,
                "winner_score": -1.0,
                "winner_civilization_id": "",
                "merge_count": 0,
                "merge_success": 0,
            },
        )
        score = _safe_float(row.get("selection_score", 0.0), 0.0)
        node["count"] += 1
        node["selection_sum"] += score
        if score > _safe_float(node.get("winner_score", -1.0), -1.0):
            node["winner_score"] = score
            node["winner_civilization_id"] = str(row.get("civilization_id", ""))
        if str(row.get("mutation_tag", "")) == "merge":
            node["merge_count"] += 1
            if score > _safe_float(row.get("parent_avg_score", 0.0), 0.0):
                node["merge_success"] += 1

    out: List[Dict[str, Any]] = []
    for _, node in envs.items():
        c = max(1, int(node.get("count", 0)))
        mc = int(node.get("merge_count", 0))
        ms = int(node.get("merge_success", 0))
        out.append(
            {
                "environment_profile": str(node.get("environment_profile", "")),
                "count": int(node.get("count", 0)),
                "avg_selection_score": round(_safe_float(node.get("selection_sum", 0.0), 0.0) / c, 6),
                "winner_civilization_id": str(node.get("winner_civilization_id", "")),
                "winner_score": round(_safe_float(node.get("winner_score", 0.0), 0.0), 6),
                "merge_count": mc,
                "merge_success_rate": round((ms / mc) if mc > 0 else 0.0, 6),
            }
        )
    out.sort(key=lambda x: x.get("environment_profile", ""))
    return {
        "environment_count": len(out),
        "environments": out,
    }


def _assign_species_v01(
    rows: List[Dict[str, Any]],
    *,
    species_count: int = 2,
) -> List[Dict[str, Any]]:
    if not rows:
        return rows
    n_species = max(1, int(species_count))
    ranked = sorted(rows, key=lambda r: _safe_float(r.get("selection_score", 0.0), 0.0), reverse=True)
    total = len(ranked)
    bucket = max(1, total // n_species)
    out: List[Dict[str, Any]] = []
    for i, row in enumerate(ranked):
        species_idx = min(n_species - 1, i // bucket)
        row_copy = dict(row)
        row_copy["species_id"] = f"species_{species_idx + 1:02d}"
        row_copy["species_rank"] = i + 1
        out.append(row_copy)
    return out


def _build_species_kpi_v01(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    species: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        sid = str(row.get("species_id", "")).strip()
        if not sid:
            continue
        node = species.setdefault(
            sid,
            {
                "species_id": sid,
                "count": 0,
                "score_sum": 0.0,
                "winner_score": -1.0,
                "winner_civilization_id": "",
            },
        )
        score = _safe_float(row.get("selection_score", 0.0), 0.0)
        node["count"] += 1
        node["score_sum"] += score
        if score > _safe_float(node.get("winner_score", -1.0), -1.0):
            node["winner_score"] = score
            node["winner_civilization_id"] = str(row.get("civilization_id", ""))
    rows_out: List[Dict[str, Any]] = []
    for sid, node in species.items():
        c = max(1, int(node.get("count", 0)))
        rows_out.append(
            {
                "species_id": sid,
                "count": int(node.get("count", 0)),
                "avg_selection_score": round(_safe_float(node.get("score_sum", 0.0), 0.0) / c, 6),
                "winner_civilization_id": str(node.get("winner_civilization_id", "")),
                "winner_score": round(_safe_float(node.get("winner_score", 0.0), 0.0), 6),
            }
        )
    rows_out.sort(key=lambda x: x.get("species_id", ""))
    return {
        "species_count": len(rows_out),
        "species": rows_out,
    }


def _blend_genome_v01(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, float]:
    return build_genome_v01(
        shadow_sampling_rate=(_safe_float(a.get("shadow_sampling_rate", 0.1), 0.1) + _safe_float(b.get("shadow_sampling_rate", 0.1), 0.1)) / 2.0,
        strategy_weight=(_safe_float(a.get("strategy_weight", 0.5), 0.5) + _safe_float(b.get("strategy_weight", 0.5), 0.5)) / 2.0,
        role_weight=(_safe_float(a.get("role_weight", 0.5), 0.5) + _safe_float(b.get("role_weight", 0.5), 0.5)) / 2.0,
    )


def _build_merge_offspring_v01(
    *,
    gen_rows: List[Dict[str, Any]],
    merge_count: int,
    rng_seed: int,
) -> List[Dict[str, Any]]:
    if merge_count <= 0:
        return []

    champions: Dict[str, Dict[str, Any]] = {}
    for row in sorted(gen_rows, key=lambda r: _safe_float(r.get("selection_score", 0.0), 0.0), reverse=True):
        sid = str(row.get("species_id", "")).strip()
        if not sid:
            continue
        if sid not in champions:
            champions[sid] = row
    cvals = list(champions.values())
    if len(cvals) < 2:
        return []

    r = random.Random(rng_seed)
    offspring: List[Dict[str, Any]] = []
    pairs = []
    for i in range(len(cvals)):
        for j in range(i + 1, len(cvals)):
            pairs.append((cvals[i], cvals[j]))
    r.shuffle(pairs)

    for idx, (pa, pb) in enumerate(pairs, start=1):
        if len(offspring) >= merge_count:
            break
        ga = pa.get("genome", {}) if isinstance(pa.get("genome", {}), dict) else {}
        gb = pb.get("genome", {}) if isinstance(pb.get("genome", {}), dict) else {}
        child = {
            "genome_id": f"merge_g{rng_seed:02d}_{idx:02d}",
            "parent_id": f"{pa.get('genome_id', '')}+{pb.get('genome_id', '')}",
            "genome": _blend_genome_v01(ga, gb),
            "mutation_tag": "merge",
            "merge_meta": {
                "parent_species_ids": [str(pa.get("species_id", "")), str(pb.get("species_id", ""))],
                "parent_avg_score": (
                    _safe_float(pa.get("selection_score", 0.0), 0.0)
                    + _safe_float(pb.get("selection_score", 0.0), 0.0)
                )
                / 2.0,
            },
        }
        offspring.append(child)
    return offspring


def _apply_migration_v01(
    *,
    current_population: List[Dict[str, Any]],
    gen_rows: List[Dict[str, Any]],
    migration_rate: float,
    max_migration_offspring: int,
    rng_seed: int,
) -> Dict[str, Any]:
    if not current_population or not gen_rows:
        return {"migrated_count": 0, "planned_count": 0}

    by_env: Dict[str, List[Dict[str, Any]]] = {}
    for row in sorted(gen_rows, key=lambda r: _safe_float(r.get("selection_score", 0.0), 0.0), reverse=True):
        env = str(row.get("environment_profile", "")).strip()
        if not env:
            continue
        by_env.setdefault(env, []).append(row)
    envs = [e for e in by_env.keys() if by_env.get(e)]
    if len(envs) < 2:
        return {"migrated_count": 0, "planned_count": 0}

    planned = min(
        max(0, int(max_migration_offspring)),
        max(0, int(round(max(1, len(current_population)) * max(0.0, float(migration_rate))))),
    )
    if planned <= 0:
        return {"migrated_count": 0, "planned_count": 0}

    r = random.Random(rng_seed)
    migrated = 0
    flow_counter: Dict[str, Dict[str, Any]] = {}
    for i in range(planned):
        src_env = envs[i % len(envs)]
        src = by_env[src_env][0]
        other_envs = [e for e in envs if e != src_env]
        if not other_envs:
            continue
        tgt_env = r.choice(other_envs)
        candidates = [c for c in current_population if str(c.get("environment_profile", "")) == tgt_env]
        if not candidates:
            continue
        target = candidates[-1]
        source_genome = src.get("genome", {}) if isinstance(src.get("genome", {}), dict) else {}
        target["genome"] = build_genome_v01(
            shadow_sampling_rate=_safe_float(source_genome.get("shadow_sampling_rate", 0.1), 0.1),
            strategy_weight=_safe_float(source_genome.get("strategy_weight", 0.5), 0.5),
            role_weight=_safe_float(source_genome.get("role_weight", 0.5), 0.5),
        )
        target["mutation_tag"] = "migration"
        target["genome_id"] = f"mig_g{rng_seed:02d}_{migrated + 1:02d}"
        target["parent_genome_id"] = str(src.get("genome_id", ""))
        target["migration_meta"] = {
            "source_civilization_id": str(src.get("civilization_id", "")),
            "source_environment_profile": src_env,
            "target_environment_profile": tgt_env,
            "source_selection_score": _safe_float(src.get("selection_score", 0.0), 0.0),
        }
        target["parent_avg_score"] = _safe_float(src.get("selection_score", 0.0), 0.0)
        key = f"{src_env}->{tgt_env}"
        node = flow_counter.setdefault(
            key,
            {"source_env": src_env, "target_env": tgt_env, "count": 0},
        )
        node["count"] = int(node.get("count", 0)) + 1
        migrated += 1
    return {
        "migrated_count": int(migrated),
        "planned_count": int(planned),
        "flows": list(flow_counter.values()),
    }


def _render_dashboard_html(payload: Dict[str, Any]) -> str:
    data_json = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Parallel Civilizations Dashboard v0.1</title>
  <style>
    body {{ font-family: "Segoe UI","Yu Gothic UI",sans-serif; background:#f7f8fb; margin:0; padding:16px; }}
    .card {{ background:#fff; border:1px solid #d9dce5; border-radius:10px; padding:12px; margin-bottom:12px; }}
    .kpi {{ display:grid; grid-template-columns: repeat(7, minmax(120px, 1fr)); gap:10px; }}
    .item {{ background:#f3f6fc; border:1px solid #d6deef; border-radius:8px; padding:10px; }}
    canvas {{ width:100%; max-width:1100px; height:240px; border:1px solid #e5e7eb; border-radius:8px; background:#fff; }}
    table {{ width:100%; border-collapse: collapse; font-size:12px; }}
    th, td {{ border-bottom:1px solid #e5e7eb; text-align:left; padding:6px; }}
    th {{ background:#eef2ff; }}
  </style>
</head>
<body>
  <div class="card">
    <h3>Parallel Civilizations Dashboard v0.1</h3>
    <div id="meta"></div>
  </div>
  <div class="card kpi">
    <div class="item"><b>civilizations</b><div id="kpi-count"></div></div>
    <div class="item"><b>best_civilization</b><div id="kpi-best"></div></div>
    <div class="item"><b>best_avg_score</b><div id="kpi-best-score"></div></div>
    <div class="item"><b>best_selection_score</b><div id="kpi-best-selection"></div></div>
    <div class="item"><b>avg_validated_rate</b><div id="kpi-vrate"></div></div>
    <div class="item"><b>total_law_candidates</b><div id="kpi-laws"></div></div>
    <div class="item"><b>avg_exp_per_min</b><div id="kpi-tput"></div></div>
  </div>
  <div class="card">
    <h4>Civilization Avg Winner Score</h4>
    <canvas id="chart-score" width="1100" height="240"></canvas>
  </div>
  <div class="card">
    <h4>Civilization Table</h4>
    <table>
      <tr><th>civilization</th><th>selection_score</th><th>cycles</th><th>avg_winner_score</th><th>validated_rate</th><th>law_candidates</th><th>exp_per_min</th><th>budget_breaches</th></tr>
      <tbody id="table-body"></tbody>
    </table>
  </div>
  <script>
    const DATA = {data_json};
    document.getElementById("meta").textContent = "run_id: " + (DATA.run_id || "") + " / generated_utc: " + (DATA.generated_utc || "");
    const KPI = DATA.kpi || {{}};
    document.getElementById("kpi-count").textContent = String(DATA.civilization_count || 0);
    document.getElementById("kpi-best").textContent = String(KPI.best_civilization || "");
    document.getElementById("kpi-best-score").textContent = Number(KPI.best_avg_winner_score || 0).toFixed(3);
    document.getElementById("kpi-best-selection").textContent = Number(KPI.best_selection_score || 0).toFixed(3);
    document.getElementById("kpi-vrate").textContent = Number(KPI.avg_validated_rate || 0).toFixed(3);
    document.getElementById("kpi-laws").textContent = String(KPI.total_law_candidates || 0);
    document.getElementById("kpi-tput").textContent = Number(KPI.avg_experiments_per_min || 0).toFixed(2);

    const rows = Array.isArray(DATA.civilizations) ? DATA.civilizations : [];
    const labels = rows.map(r => String(r.civilization_id || ""));
    const values = rows.map(r => Number(r.avg_winner_score || 0));
    const canvas = document.getElementById("chart-score");
    const ctx = canvas.getContext("2d");
    const pad = 26;
    const w = canvas.width - pad * 2;
    const h = canvas.height - pad * 2;
    const vmax = Math.max(1, ...values);
    const barW = Math.max(16, (w / Math.max(1, values.length)) * 0.55);
    const gap = (w - barW * values.length) / Math.max(1, values.length);
    ctx.strokeStyle = "#d1d5db";
    ctx.strokeRect(pad, pad, w, h);
    ctx.font = "11px sans-serif";
    for (let i = 0; i < values.length; i++) {{
      const x = pad + i * (barW + gap) + gap * 0.5;
      const v = values[i];
      const bh = (v / vmax) * h;
      const y = pad + h - bh;
      ctx.fillStyle = "#2563eb";
      ctx.fillRect(x, y, barW, bh);
      ctx.fillStyle = "#111827";
      ctx.fillText(v.toFixed(3), x, y - 4);
      ctx.fillStyle = "#374151";
      ctx.fillText(labels[i], x, pad + h + 14);
    }}

    const tbody = document.getElementById("table-body");
    for (const r of rows) {{
      const tr = document.createElement("tr");
      tr.innerHTML = `<td>${{r.civilization_id || ""}}</td><td>${{Number(r.selection_score || 0).toFixed(3)}}</td><td>${{r.cycles_ran || 0}}</td><td>${{Number(r.avg_winner_score || 0).toFixed(3)}}</td><td>${{Number(r.validated_rate || 0).toFixed(3)}}</td><td>${{r.law_candidate_count || 0}}</td><td>${{Number(r.avg_experiments_per_min || 0).toFixed(2)}}</td><td>${{r.budget_breach_count || 0}}</td>`;
      tbody.appendChild(tr);
    }}
  </script>
</body>
</html>
"""


def _run_one_civilization(
    *,
    civilization_id: str,
    generation: int,
    genome: Dict[str, Any],
    parent_genome_id: str | None,
    genome_id: str,
    mutation_tag: str,
    run_dir: Path,
    workers: int,
    top_k: int,
    merge_strategy: str,
    interval_sec: float,
    max_cycles: int,
    execution_mode: str,
    branch_run_limit: int,
    branch_time_limit_sec: float,
    budget_breach_limit: int,
    llm_backend: str,
    llm_mode: str,
    llm_shadow_sampling_rate: float,
    hypothesis_enabled: bool,
    hypothesis_window_size: int,
    merge_meta: Dict[str, Any] | None = None,
    parent_avg_score: float = 0.0,
    environment_profile: str = "default",
    migration_meta: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    store = BranchStoreV01(
        manifest_path=str(run_dir / "branch" / "branches_v01.json"),
        branch_root=str(run_dir / "branches"),
        snapshot_store_dir=str(run_dir / "snapshots"),
    )
    summary = run_continuous_scheduler_v01(
        store=store,
        workers=workers,
        top_k=top_k,
        merge_strategy=merge_strategy,
        history_jsonl=str(run_dir / "civilization_continuous_history_v01.jsonl"),
        promotion_history_jsonl=str(run_dir / "llm_promotion_history_v01.jsonl"),
        output_json=str(run_dir / "civilization_continuous_summary_v01.json"),
        loop_state_json=str(run_dir / "civilization_loop_state_v01.json"),
        suggest_prefix=f"{civilization_id}_auto_branch",
        interval_sec=interval_sec,
        max_cycles=max_cycles,
        execution_mode=execution_mode,
        branch_run_limit=branch_run_limit,
        branch_time_limit_sec=branch_time_limit_sec,
        budget_breach_limit=budget_breach_limit,
        llm_backend=llm_backend,
        llm_mode=llm_mode,
        llm_shadow_sampling_rate=_safe_float(genome.get("shadow_sampling_rate"), llm_shadow_sampling_rate),
        hypothesis_enabled=hypothesis_enabled,
        hypothesis_window_size=hypothesis_window_size,
        hypotheses_jsonl=str(run_dir / "hypotheses_v01.jsonl"),
        hypothesis_validations_jsonl=str(run_dir / "hypothesis_validations_v01.jsonl"),
        law_candidates_json=str(run_dir / "law_candidates_from_hypothesis_v01.json"),
    )

    cycles = summary.get("cycles", []) if isinstance(summary.get("cycles"), list) else []
    winner_scores = [_safe_float(c.get("winner_score", 0.0), 0.0) for c in cycles if isinstance(c, dict)]
    avg_winner_score = (sum(winner_scores) / len(winner_scores)) if winner_scores else 0.0
    budget_breach_count = sum(1 for c in cycles if isinstance(c, dict) and bool(c.get("budget_exceeded", False)))
    experiments_per_min = []
    for c in cycles:
        if not isinstance(c, dict):
            continue
        elapsed = _safe_float(c.get("cycle_elapsed_sec", 0.0), 0.0)
        runs = len(c.get("run_branches", [])) if isinstance(c.get("run_branches"), list) else 0
        experiments_per_min.append((float(runs) / elapsed) * 60.0 if elapsed > 0 else 0.0)
    avg_experiments_per_min = sum(experiments_per_min) / len(experiments_per_min) if experiments_per_min else 0.0

    validations = _read_jsonl(run_dir / "hypothesis_validations_v01.jsonl")
    validation_count = len(validations)
    validated_count = sum(1 for r in validations if str(r.get("status", "")) == "validated")
    validated_rate = (validated_count / validation_count) if validation_count > 0 else 0.0

    law_payload = _read_json(run_dir / "law_candidates_from_hypothesis_v01.json")
    law_candidates = law_payload.get("law_candidates", [])
    law_candidate_count = len(law_candidates) if isinstance(law_candidates, list) else 0
    raw_dead_reason = "none"
    if len(cycles) <= 0:
        raw_dead_reason = "no_cycles"
    elif validation_count <= 0:
        raw_dead_reason = "no_validations"
    elif validated_count <= 0:
        raw_dead_reason = "validated_zero"
    elif law_candidate_count <= 0:
        raw_dead_reason = "no_law_candidates"
    elif avg_winner_score <= 0.0:
        raw_dead_reason = "winner_score_zero"

    return {
        "civilization_id": civilization_id,
        "generation": int(generation),
        "run_dir": str(run_dir),
        "genome_id": str(genome_id),
        "parent_genome_id": str(parent_genome_id) if parent_genome_id else "",
        "mutation_tag": str(mutation_tag),
        "environment_profile": str(environment_profile),
        "genome": genome,
        "merge_meta": merge_meta if isinstance(merge_meta, dict) else {},
        "migration_meta": migration_meta if isinstance(migration_meta, dict) else {},
        "parent_avg_score": round(_safe_float(parent_avg_score, 0.0), 6),
        "summary_json": str(run_dir / "civilization_continuous_summary_v01.json"),
        "history_jsonl": str(run_dir / "civilization_continuous_history_v01.jsonl"),
        "cycles_ran": _safe_int(summary.get("cycles_ran", 0), 0),
        "stop_reason": str(summary.get("stop_reason", "")),
        "last_winner": str(summary.get("last_winner", "")),
        "avg_winner_score": round(avg_winner_score, 6),
        "avg_experiments_per_min": round(avg_experiments_per_min, 6),
        "budget_breach_count": int(budget_breach_count),
        "validation_count": int(validation_count),
        "validated_count": int(validated_count),
        "validated_rate": round(validated_rate, 6),
        "law_candidate_count": int(law_candidate_count),
        "raw_dead_reason": str(raw_dead_reason),
    }


def run_parallel_civilizations_v01(
    *,
    civilization_count: int = 3,
    max_parallel: int = 3,
    generations: int = 1,
    mutation_enabled: bool = False,
    mutation_rate: float = 0.10,
    lineage_jsonl: str = "no_stall/civilization/multi_civ_lineage_v01.jsonl",
    base_output_dir: str = "no_stall/civilization/parallel_runs_v01",
    multi_civ_summary_json: str = "no_stall/civilization/multi_civ_summary_v01.json",
    multi_civ_history_jsonl: str = "no_stall/civilization/multi_civ_history_v01.jsonl",
    dashboard_html: str = "no_stall/dashboard/parallel_civilizations_dashboard_v01.html",
    dashboard_json: str = "no_stall/dashboard/parallel_civilizations_dashboard_v01.json",
    workers: int = 5,
    top_k: int = 5,
    merge_strategy: str = "hybrid",
    interval_sec: float = 0.0,
    max_cycles: int = 3,
    execution_mode: str = "queue",
    branch_run_limit: int = 0,
    branch_time_limit_sec: float = 0.0,
    budget_breach_limit: int = 1,
    llm_backend: str = "none",
    llm_mode: str = "single",
    llm_shadow_sampling_rate: float = 0.1,
    hypothesis_enabled: bool = True,
    hypothesis_window_size: int = 10,
    law_enabled: bool = False,
    law_min_confidence: float = 0.60,
    law_top_k: int = 5,
    law_bias_strength: float = 0.50,
    mini_candidate_enabled: bool = False,
    mini_candidate_top_k: int = 5,
    mini_candidate_min_effect_size: float = 0.80,
    mini_candidate_min_support: int = 5,
    mini_candidates_json: str = "no_stall/research/mini_candidates_v01.json",
    mini_generated_dir: str = "no_stall/minis/generated",
    mini_shadow_queue_jsonl: str = "no_stall/experiment/mini_shadow_queue_v01.jsonl",
    law_influence_html: str = "no_stall/research/law_influence_dashboard_v01.html",
    law_influence_json: str = "no_stall/research/law_influence_dashboard_v01.json",
    law_influence_pre_window_size: int = 3,
    law_influence_post_window_size: int = 3,
    law_evolution_enabled: bool = False,
    law_evolution_top_k: int = 5,
    law_evolution_min_support: int = 3,
    law_evolution_retire_effect_size: float = -0.2,
    law_evolution_mutation_strength: float = 0.05,
    law_ranking_json: str = "no_stall/research/law_ranking_v01.json",
    law_mutations_json: str = "no_stall/research/law_mutations_v01.json",
    law_retired_json: str = "no_stall/research/law_retired_v01.json",
    law_cross_civ_eval_json: str = "no_stall/research/law_cross_civ_eval_v01.json",
    law_family_leaderboard_html: str = "no_stall/research/law_family_leaderboard_v01.html",
    law_family_leaderboard_json: str = "no_stall/research/law_family_leaderboard_v01.json",
    law_family_environment_heatmap_html: str = "no_stall/research/law_family_environment_heatmap_v01.html",
    law_family_environment_heatmap_json: str = "no_stall/research/law_family_environment_heatmap_v01.json",
    speciation_enabled: bool = False,
    species_count: int = 2,
    merge_enabled: bool = False,
    merge_rate: float = 0.10,
    max_merge_offspring: int = 2,
    environment_variation_enabled: bool = False,
    environment_profiles: str = "reasoning_heavy,exploration_heavy,generalization_heavy",
    migration_enabled: bool = False,
    migration_rate: float = 0.05,
    max_migration_offspring: int = 2,
    lineage_event_log_jsonl: str = "no_stall/research/lineage_event_log_v01.jsonl",
    fitness_window_log_jsonl: str = "no_stall/research/fitness_window_log_v01.jsonl",
    ecosystem_flow_log_jsonl: str = "no_stall/research/ecosystem_flow_log_v01.jsonl",
    innovation_event_log_jsonl: str = "no_stall/research/innovation_event_log_v01.jsonl",
    innovation_fitness_jump_threshold: float = 0.10,
    sandbox_breaker_enabled: bool = False,
    sandbox_breaker_config_path: str = "no_stall/research/sandbox_breaker/sandbox_config_v01.json",
    sandbox_breaker_seed: int = 7,
    sandbox_breaker_score_blend_alpha: float = 0.25,
    sandbox_breaker_migration_rate: float = 0.20,
    sandbox_breaker_max_destructions_per_cycle: int = 2,
    sandbox_breaker_post_switch_settling_cycles: int = 0,
    sandbox_breaker_post_switch_destruction_scale: float = 0.30,
    sandbox_breaker_post_switch_migration_scale: float = 0.50,
    sandbox_breaker_post_switch_refinement_cycles: int = 0,
    sandbox_breaker_post_switch_refinement_mutation_scale: float = 0.50,
    sandbox_breaker_post_switch_refinement_branch_bonus: int = 1,
    sandbox_breaker_post_switch_threshold_break_bias_cycles: int = 0,
    sandbox_breaker_post_switch_threshold_break_score_bonus: float = 0.0,
    sandbox_breaker_event_log_jsonl: str = "no_stall/research/sandbox_breaker_event_log_v01.jsonl",
) -> Dict[str, Any]:
    run_id = f"multi_civ_{uuid.uuid4().hex[:10]}"
    started_at = _now_iso()

    out_root = Path(base_output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    rows: List[Dict[str, Any]] = []
    lineage_path = Path(lineage_jsonl)
    lineage_path.parent.mkdir(parents=True, exist_ok=True)
    lineage_event_path = Path(lineage_event_log_jsonl)
    fitness_window_path = Path(fitness_window_log_jsonl)
    ecosystem_flow_path = Path(ecosystem_flow_log_jsonl)
    innovation_event_path = Path(innovation_event_log_jsonl)
    sandbox_breaker_event_path = Path(sandbox_breaker_event_log_jsonl)
    lineage_event_path.parent.mkdir(parents=True, exist_ok=True)
    fitness_window_path.parent.mkdir(parents=True, exist_ok=True)
    ecosystem_flow_path.parent.mkdir(parents=True, exist_ok=True)
    innovation_event_path.parent.mkdir(parents=True, exist_ok=True)
    sandbox_breaker_event_path.parent.mkdir(parents=True, exist_ok=True)
    generation_competition: List[Dict[str, Any]] = []
    merge_generation_kpi: List[Dict[str, Any]] = []
    migration_generation_kpi: List[Dict[str, Any]] = []
    lineage_event_count = 0
    fitness_window_count = 0
    ecosystem_flow_count = 0
    innovation_event_count = 0
    sandbox_breaker_generation_kpi: List[Dict[str, Any]] = []
    prev_generation_avg_selection = 0.0
    prev_generation_best_selection = 0.0
    sandbox_evaluator = (
        build_population_evaluator_v01(
            config_path=str(sandbox_breaker_config_path),
            seed=int(sandbox_breaker_seed),
            score_blend_alpha=float(sandbox_breaker_score_blend_alpha),
            migration_rate=float(sandbox_breaker_migration_rate),
            max_destructions_per_cycle=int(sandbox_breaker_max_destructions_per_cycle),
            post_switch_settling_cycles=int(sandbox_breaker_post_switch_settling_cycles),
            post_switch_destruction_scale=float(sandbox_breaker_post_switch_destruction_scale),
            post_switch_migration_scale=float(sandbox_breaker_post_switch_migration_scale),
            post_switch_refinement_cycles=int(sandbox_breaker_post_switch_refinement_cycles),
            post_switch_refinement_mutation_scale=float(sandbox_breaker_post_switch_refinement_mutation_scale),
            post_switch_refinement_branch_bonus=int(sandbox_breaker_post_switch_refinement_branch_bonus),
            post_switch_threshold_break_bias_cycles=int(sandbox_breaker_post_switch_threshold_break_bias_cycles),
            post_switch_threshold_break_score_bonus=float(sandbox_breaker_post_switch_threshold_break_score_bonus),
        )
        if bool(sandbox_breaker_enabled)
        else None
    )

    profiles = [x.strip() for x in str(environment_profiles).split(",") if x.strip()]
    if not profiles:
        profiles = ["default"]
    current_population: List[Dict[str, Any]] = []
    for i in range(1, max(1, int(civilization_count)) + 1):
        env_profile = profiles[(i - 1) % len(profiles)] if bool(environment_variation_enabled) else "default"
        current_population.append(
            {
                "civilization_id": f"civ_{i:02d}",
                "genome_id": f"g00_{i:02d}",
                "parent_genome_id": None,
                "mutation_tag": "seed",
                "environment_profile": env_profile,
                "genome": build_genome_v01(
                    shadow_sampling_rate=float(llm_shadow_sampling_rate),
                    strategy_weight=0.50,
                    role_weight=0.50,
                ),
            }
        )

    for gen in range(1, max(1, int(generations)) + 1):
        gen_rows: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=max(1, min(int(max_parallel), len(current_population)))) as ex:
            futures = []
            for civ in current_population:
                cid = str(civ.get("civilization_id", ""))
                run_dir = out_root / f"gen_{gen:03d}" / cid
                futures.append(
                    ex.submit(
                        _run_one_civilization,
                        civilization_id=cid,
                        generation=gen,
                        genome=civ.get("genome", {}),
                        parent_genome_id=civ.get("parent_genome_id"),
                        genome_id=str(civ.get("genome_id", "")),
                        mutation_tag=str(civ.get("mutation_tag", "seed")),
                        run_dir=run_dir,
                        workers=max(1, int(workers)),
                        top_k=max(1, int(top_k)),
                        merge_strategy=str(merge_strategy),
                        interval_sec=float(interval_sec),
                        max_cycles=max(1, int(max_cycles)),
                        execution_mode=str(execution_mode),
                        branch_run_limit=int(branch_run_limit),
                        branch_time_limit_sec=float(branch_time_limit_sec),
                        budget_breach_limit=max(1, int(budget_breach_limit)),
                        llm_backend=str(llm_backend),
                        llm_mode=str(llm_mode),
                        llm_shadow_sampling_rate=float(llm_shadow_sampling_rate),
                        hypothesis_enabled=bool(hypothesis_enabled),
                        hypothesis_window_size=max(1, int(hypothesis_window_size)),
                        merge_meta=civ.get("merge_meta", {}),
                        parent_avg_score=_safe_float(civ.get("parent_avg_score", 0.0), 0.0),
                        environment_profile=str(civ.get("environment_profile", "default")),
                        migration_meta=civ.get("migration_meta", {}),
                    )
                )
            for fut in as_completed(futures):
                gen_rows.append(fut.result())

        gen_rows.sort(key=lambda r: str(r.get("civilization_id", "")))
        gen_rows = _compute_selection_scores_v02(gen_rows)
        if sandbox_evaluator is not None:
            gen_rows, sandbox_metrics = sandbox_evaluator.evaluate_population(
                gen_rows,
                context={"generation": int(gen), "run_id": run_id},
            )
            sandbox_breaker_generation_kpi.append(sandbox_metrics)
            _append_jsonl(
                sandbox_breaker_event_path,
                {
                    "version": "v0.1",
                    "timestamp": _now_iso(),
                    "run_id": run_id,
                    **sandbox_metrics,
                },
            )
        if bool(speciation_enabled):
            gen_rows = _assign_species_v01(gen_rows, species_count=max(1, int(species_count)))
        rows.extend(gen_rows)
        best_gen = max(gen_rows, key=lambda r: _safe_float(r.get("selection_score", 0.0), 0.0)) if gen_rows else {}
        worst_gen = min(gen_rows, key=lambda r: _safe_float(r.get("selection_score", 0.0), 0.0)) if gen_rows else {}
        best_gen_genome = (
            best_gen.get("genome", {}) if isinstance(best_gen.get("genome", {}), dict) else {}
        )
        if best_gen and worst_gen:
            generation_competition.append(
                {
                    "generation": int(gen),
                    "winner_civilization_id": str(best_gen.get("civilization_id", "")),
                    "winner_selection_score": _safe_float(best_gen.get("selection_score", 0.0), 0.0),
                    "loser_civilization_id": str(worst_gen.get("civilization_id", "")),
                    "loser_selection_score": _safe_float(worst_gen.get("selection_score", 0.0), 0.0),
                    "winner_gap": round(
                        _safe_float(best_gen.get("selection_score", 0.0), 0.0)
                        - _safe_float(worst_gen.get("selection_score", 0.0), 0.0),
                        6,
                    ),
                }
            )
        merge_rows = [r for r in gen_rows if str(r.get("mutation_tag", "")) == "merge"]
        if merge_rows:
            success_count = sum(
                1
                for r in merge_rows
                if _safe_float(r.get("selection_score", 0.0), 0.0) > _safe_float(r.get("parent_avg_score", 0.0), 0.0)
            )
            merge_generation_kpi.append(
                {
                    "generation": int(gen),
                    "merge_count": len(merge_rows),
                    "merge_success_count": int(success_count),
                    "merge_success_rate": round(success_count / max(1, len(merge_rows)), 6),
                }
            )
        migration_rows = [r for r in gen_rows if str(r.get("mutation_tag", "")) == "migration"]
        if migration_rows:
            success_count = sum(
                1
                for r in migration_rows
                if _safe_float(r.get("selection_score", 0.0), 0.0) > _safe_float(r.get("parent_avg_score", 0.0), 0.0)
            )
            migration_generation_kpi.append(
                {
                    "generation": int(gen),
                    "migration_count": len(migration_rows),
                    "migration_success_count": int(success_count),
                    "migration_success_rate": round(success_count / max(1, len(migration_rows)), 6),
                }
            )
        merge_pair_counter: Dict[str, Dict[str, Any]] = {}
        for row in merge_rows:
            merge_meta = row.get("merge_meta", {}) if isinstance(row.get("merge_meta", {}), dict) else {}
            parent_species_ids = merge_meta.get("parent_species_ids", [])
            if not isinstance(parent_species_ids, list) or len(parent_species_ids) < 2:
                continue
            source_species = str(parent_species_ids[0]).strip()
            target_species = str(parent_species_ids[1]).strip()
            if not source_species or not target_species:
                continue
            key = f"{source_species}->{target_species}"
            node = merge_pair_counter.setdefault(
                key,
                {"source_species": source_species, "target_species": target_species, "count": 0},
            )
            node["count"] = int(node.get("count", 0)) + 1

        if best_gen and bool(law_enabled):
            best_run_dir = Path(str(best_gen.get("run_dir", "")))
            law_candidates_path = best_run_dir / "law_candidates_from_hypothesis_v01.json"
            policy_hints_path = best_run_dir / "policy_hints_v01.json"
            laws = load_law_candidates_v01(
                law_candidates_path,
                min_confidence=float(law_min_confidence),
                top_k=max(0, int(law_top_k)),
            )
            hints = build_policy_hints_v01(laws)
            write_policy_hints_v01(policy_hints_path, hints)
            biased_genome, applied = apply_law_bias_v01(
                best_gen_genome,
                hints,
                bias_strength=float(law_bias_strength),
            )
            best_gen_genome = biased_genome
            best_gen["law_policy_hints_json"] = str(policy_hints_path)
            best_gen["law_policy_hints_count"] = len(hints)
            best_gen["law_bias_applied_count"] = len(applied)

        for row in gen_rows:
            _append_jsonl(
                lineage_path,
                {
                    "version": "v0.1",
                    "timestamp": _now_iso(),
                    "run_id": run_id,
                    "generation": gen,
                    "civilization_id": row.get("civilization_id"),
                    "genome_id": row.get("genome_id"),
                    "parent_genome_id": row.get("parent_genome_id"),
                    "mutation_tag": row.get("mutation_tag"),
                    "selection_score": row.get("selection_score"),
                    "avg_winner_score": row.get("avg_winner_score"),
                    "law_policy_hints_count": row.get("law_policy_hints_count", 0),
                    "law_bias_applied_count": row.get("law_bias_applied_count", 0),
                },
            )
            mutation_tag = str(row.get("mutation_tag", "")).strip()
            if mutation_tag == "seed":
                event_type = "birth_seed"
            elif mutation_tag == "merge":
                event_type = "merge_birth"
            elif mutation_tag == "migration":
                event_type = "migration_arrival"
            elif mutation_tag:
                event_type = "mutation"
            else:
                event_type = "evolution_step"
            _append_jsonl(
                lineage_event_path,
                {
                    "version": "v0.1",
                    "timestamp": _now_iso(),
                    "run_id": run_id,
                    "generation": int(gen),
                    "event_type": event_type,
                    "civilization_id": str(row.get("civilization_id", "")),
                    "genome_id": str(row.get("genome_id", "")),
                    "parent_genome_id": row.get("parent_genome_id"),
                    "mutation_tag": mutation_tag,
                    "species_id": str(row.get("species_id", "")),
                    "environment_profile": str(row.get("environment_profile", "default")),
                    "selection_score": _safe_float(row.get("selection_score", 0.0), 0.0),
                },
            )
            lineage_event_count += 1

        gen_count = max(1, len(gen_rows))
        gen_avg_selection = (
            sum(_safe_float(r.get("selection_score", 0.0), 0.0) for r in gen_rows) / gen_count if gen_rows else 0.0
        )
        gen_best_selection = (
            max((_safe_float(r.get("selection_score", 0.0), 0.0) for r in gen_rows), default=0.0) if gen_rows else 0.0
        )
        pre_mean = prev_generation_avg_selection if gen > 1 else gen_avg_selection
        pre_best = prev_generation_best_selection if gen > 1 else gen_best_selection
        _append_jsonl(
            fitness_window_path,
            {
                "version": "v0.1",
                "timestamp": _now_iso(),
                "run_id": run_id,
                "generation": int(gen),
                "window_type": "generation",
                "pre_mean_selection_score": round(pre_mean, 6),
                "post_mean_selection_score": round(gen_avg_selection, 6),
                "delta_mean_selection_score": round(gen_avg_selection - pre_mean, 6),
                "pre_best_selection_score": round(pre_best, 6),
                "post_best_selection_score": round(gen_best_selection, 6),
                "delta_best_selection_score": round(gen_best_selection - pre_best, 6),
                "sample_count": int(len(gen_rows)),
            },
        )
        fitness_window_count += 1
        if (gen_avg_selection - pre_mean) >= float(innovation_fitness_jump_threshold):
            innovation_source = "generation_shift"
            if merge_rows:
                innovation_source = "merge"
            elif migration_rows:
                innovation_source = "migration"
            elif bool(best_gen) and bool(str(best_gen.get("mutation_tag", "")).strip()):
                innovation_source = str(best_gen.get("mutation_tag", "")).strip()
            _append_jsonl(
                innovation_event_path,
                {
                    "version": "v0.1",
                    "timestamp": _now_iso(),
                    "run_id": run_id,
                    "generation": int(gen),
                    "event_type": "fitness_jump",
                    "source": innovation_source,
                    "fitness_jump": round(gen_avg_selection - pre_mean, 6),
                    "threshold": float(innovation_fitness_jump_threshold),
                    "pre_mean_selection_score": round(pre_mean, 6),
                    "post_mean_selection_score": round(gen_avg_selection, 6),
                    "winner_civilization_id": str(best_gen.get("civilization_id", "")),
                    "winner_selection_score": round(_safe_float(best_gen.get("selection_score", 0.0), 0.0), 6),
                },
            )
            innovation_event_count += 1
        prev_generation_avg_selection = gen_avg_selection
        prev_generation_best_selection = gen_best_selection

        for pair in merge_pair_counter.values():
            _append_jsonl(
                ecosystem_flow_path,
                {
                    "version": "v0.1",
                    "timestamp": _now_iso(),
                    "run_id": run_id,
                    "generation": int(gen),
                    "flow_type": "merge_species",
                    "source": str(pair.get("source_species", "")),
                    "target": str(pair.get("target_species", "")),
                    "count": int(pair.get("count", 0)),
                },
            )
            ecosystem_flow_count += 1

        if gen < max(1, int(generations)) and bool(mutation_enabled) and best_gen:
            winner_genome = best_gen_genome
            winner_id = str(best_gen.get("genome_id", "winner"))
            next_genomes = generate_next_generation_v01(
                winner_genome=winner_genome if isinstance(winner_genome, dict) else {},
                civilization_count=max(1, int(civilization_count)),
                mutation_rate=float(mutation_rate),
                rng_seed=gen,
                parent_id=winner_id,
            )
            if bool(merge_enabled) and bool(speciation_enabled):
                merge_slots = min(
                    max(0, int(max_merge_offspring)),
                    max(0, int(round(max(1, int(civilization_count)) * max(0.0, float(merge_rate))))),
                    max(0, len(next_genomes) - 1),
                )
                merge_offspring = _build_merge_offspring_v01(
                    gen_rows=gen_rows,
                    merge_count=merge_slots,
                    rng_seed=gen,
                )
                if merge_offspring:
                    replace_n = min(len(merge_offspring), len(next_genomes) - 1)
                    next_genomes[-replace_n:] = merge_offspring[:replace_n]
            current_population = []
            for i, g in enumerate(next_genomes, start=1):
                merge_meta = g.get("merge_meta", {}) if isinstance(g.get("merge_meta", {}), dict) else {}
                current_population.append(
                    {
                        "civilization_id": f"civ_{i:02d}",
                        "genome_id": str(g.get("genome_id", f"g{gen:02d}_{i:02d}")),
                        "parent_genome_id": g.get("parent_id"),
                        "mutation_tag": str(g.get("mutation_tag", "mutated")),
                        "environment_profile": (
                            profiles[(i - 1) % len(profiles)] if bool(environment_variation_enabled) else "default"
                        ),
                        "genome": g.get("genome", {}),
                        "merge_meta": merge_meta,
                        "migration_meta": {},
                        "parent_avg_score": _safe_float(merge_meta.get("parent_avg_score", 0.0), 0.0),
                    }
                )
            if bool(migration_enabled) and bool(environment_variation_enabled):
                mig_kpi = _apply_migration_v01(
                    current_population=current_population,
                    gen_rows=gen_rows,
                    migration_rate=float(migration_rate),
                    max_migration_offspring=max(0, int(max_migration_offspring)),
                    rng_seed=gen,
                )
                migration_generation_kpi.append(
                    {
                        "generation": int(gen),
                        "migration_count": int(mig_kpi.get("migrated_count", 0)),
                        "migration_success_count": 0,
                        "migration_success_rate": 0.0,
                        "planned_count": int(mig_kpi.get("planned_count", 0)),
                        "flows": mig_kpi.get("flows", []),
                    }
                )
                for flow in mig_kpi.get("flows", []):
                    if not isinstance(flow, dict):
                        continue
                    _append_jsonl(
                        ecosystem_flow_path,
                        {
                            "version": "v0.1",
                            "timestamp": _now_iso(),
                            "run_id": run_id,
                            "generation": int(gen),
                            "flow_type": "migration_environment",
                            "source": str(flow.get("source_env", "")),
                            "target": str(flow.get("target_env", "")),
                            "count": int(flow.get("count", 0)),
                        },
                    )
                    ecosystem_flow_count += 1
        elif gen < max(1, int(generations)):
            # keep fixed population for next generation when mutation is disabled
            current_population = [
                {
                    "civilization_id": f"civ_{i:02d}",
                    "genome_id": str(civ.get("genome_id", f"g{gen:02d}_{i:02d}")),
                    "parent_genome_id": civ.get("parent_genome_id"),
                    "mutation_tag": str(civ.get("mutation_tag", "seed")),
                    "environment_profile": str(civ.get("environment_profile", "default")),
                    "genome": civ.get("genome", {}),
                    "merge_meta": civ.get("merge_meta", {}) if isinstance(civ.get("merge_meta", {}), dict) else {},
                    "migration_meta": civ.get("migration_meta", {}) if isinstance(civ.get("migration_meta", {}), dict) else {},
                    "parent_avg_score": _safe_float(civ.get("parent_avg_score", 0.0), 0.0),
                }
                for i, civ in enumerate(current_population, start=1)
            ]

    best = max(rows, key=lambda r: _safe_float(r.get("selection_score", 0.0), 0.0)) if rows else {}
    kpi = {
        "civilization_count": len(rows),
        "best_civilization": str(best.get("civilization_id", "")),
        "best_avg_winner_score": _safe_float(best.get("avg_winner_score", 0.0), 0.0),
        "best_selection_score": _safe_float(best.get("selection_score", 0.0), 0.0),
        "avg_validated_rate": (
            sum(_safe_float(r.get("validated_rate", 0.0), 0.0) for r in rows) / len(rows)
            if rows
            else 0.0
        ),
        "total_law_candidates": sum(_safe_int(r.get("law_candidate_count", 0), 0) for r in rows),
        "avg_experiments_per_min": (
            sum(_safe_float(r.get("avg_experiments_per_min", 0.0), 0.0) for r in rows) / len(rows)
            if rows
            else 0.0
        ),
        "total_budget_breaches": sum(_safe_int(r.get("budget_breach_count", 0), 0) for r in rows),
        "avg_generation_winner_gap": (
            sum(_safe_float(g.get("winner_gap", 0.0), 0.0) for g in generation_competition)
            / len(generation_competition)
            if generation_competition
            else 0.0
        ),
        "merge_success_rate": (
            sum(_safe_float(m.get("merge_success_rate", 0.0), 0.0) for m in merge_generation_kpi)
            / len(merge_generation_kpi)
            if merge_generation_kpi
            else 0.0
        ),
        "migration_success_rate": (
            sum(_safe_float(m.get("migration_success_rate", 0.0), 0.0) for m in migration_generation_kpi)
            / len(migration_generation_kpi)
            if migration_generation_kpi
            else 0.0
        ),
    }
    species_kpi = _build_species_kpi_v01(rows) if bool(speciation_enabled) else {"species_count": 0, "species": []}
    environment_kpi = (
        _build_environment_kpi_v01(rows) if bool(environment_variation_enabled) else {"environment_count": 0, "environments": []}
    )

    summary = {
        "version": "v0.1",
        "run_id": run_id,
        "started_at": started_at,
        "finished_at": _now_iso(),
        "base_output_dir": str(out_root),
        "civilizations": rows,
        "selection": {
            "winner": str(best.get("civilization_id", "")),
            "winner_score": _safe_float(best.get("selection_score", 0.0), 0.0),
            "winner_knowledge": {
                "law_candidates_json": str(Path(str(best.get("run_dir", ""))) / "law_candidates_from_hypothesis_v01.json")
                if best
                else "",
                "policy_hints_json": (
                    str(Path(str(best.get("run_dir", ""))) / "policy_hints_v01.json")
                    if best and bool(law_enabled)
                    else ""
                ),
                "hypotheses_jsonl": str(Path(str(best.get("run_dir", ""))) / "hypotheses_v01.jsonl") if best else "",
                "validations_jsonl": str(Path(str(best.get("run_dir", ""))) / "hypothesis_validations_v01.jsonl")
                if best
                else "",
            },
        },
        "generation_competition": generation_competition,
        "merge": {
            "enabled": bool(merge_enabled),
            "merge_rate": float(merge_rate),
            "max_merge_offspring": int(max_merge_offspring),
            "generations": merge_generation_kpi,
        },
        "migration": {
            "enabled": bool(migration_enabled),
            "migration_rate": float(migration_rate),
            "max_migration_offspring": int(max_migration_offspring),
            "generations": migration_generation_kpi,
        },
        "kpi": kpi,
        "speciation": {
            "enabled": bool(speciation_enabled),
            "species_count": int(species_kpi.get("species_count", 0)),
            "species": species_kpi.get("species", []),
        },
        "environment_variation": {
            "enabled": bool(environment_variation_enabled),
            "environment_count": int(environment_kpi.get("environment_count", 0)),
            "environments": environment_kpi.get("environments", []),
        },
        "sandbox_breaker": {
            "enabled": bool(sandbox_breaker_enabled),
            "generations": sandbox_breaker_generation_kpi,
            "avg_exploration_entropy": (
                sum(_safe_float(g.get("exploration_entropy", 0.0), 0.0) for g in sandbox_breaker_generation_kpi)
                / len(sandbox_breaker_generation_kpi)
                if sandbox_breaker_generation_kpi
                else 0.0
            ),
            "avg_policy_entropy": (
                sum(_safe_float(g.get("policy_entropy", 0.0), 0.0) for g in sandbox_breaker_generation_kpi)
                / len(sandbox_breaker_generation_kpi)
                if sandbox_breaker_generation_kpi
                else 0.0
            ),
            "total_migration_count": int(
                max([_safe_int(g.get("migration_count", 0), 0) for g in sandbox_breaker_generation_kpi], default=0)
            ),
            "dominance_history": [str(g.get("sandbox_dominance", "")) for g in sandbox_breaker_generation_kpi],
            "dominance_counts": {
                sid: sum(
                    1
                    for g in sandbox_breaker_generation_kpi
                    if str(g.get("sandbox_dominance", "")).strip() == sid
                )
                for sid in sorted(
                    {
                        str(g.get("sandbox_dominance", "")).strip()
                        for g in sandbox_breaker_generation_kpi
                        if str(g.get("sandbox_dominance", "")).strip()
                    }
                )
            },
            "sandbox_dominance": (
                max(
                    [
                        str(g.get("sandbox_dominance", "")).strip()
                        for g in sandbox_breaker_generation_kpi
                        if str(g.get("sandbox_dominance", "")).strip()
                    ],
                    key=lambda sid: sum(
                        1
                        for g in sandbox_breaker_generation_kpi
                        if str(g.get("sandbox_dominance", "")).strip() == sid
                    ),
                )
                if sandbox_breaker_generation_kpi
                else ""
            ),
            "destruction_rate": round(
                (
                    sum(_safe_float(g.get("destruction_count_cycle", 0.0), 0.0) for g in sandbox_breaker_generation_kpi)
                    / len(sandbox_breaker_generation_kpi)
                )
                if sandbox_breaker_generation_kpi
                else 0.0,
                6,
            ),
            "sandbox_breaker_event_log_jsonl": str(sandbox_breaker_event_path),
        },
        "observation_logs": {
            "lineage_event_log_jsonl": str(lineage_event_path),
            "lineage_event_count": int(lineage_event_count),
            "fitness_window_log_jsonl": str(fitness_window_path),
            "fitness_window_count": int(fitness_window_count),
            "ecosystem_flow_log_jsonl": str(ecosystem_flow_path),
            "ecosystem_flow_count": int(ecosystem_flow_count),
            "innovation_event_log_jsonl": str(innovation_event_path),
            "innovation_event_count": int(innovation_event_count),
            "sandbox_breaker_event_log_jsonl": str(sandbox_breaker_event_path),
            "sandbox_breaker_event_count": int(len(sandbox_breaker_generation_kpi)),
        },
        "config": {
            "civilization_count": int(civilization_count),
            "max_parallel": int(max_parallel),
            "generations": int(generations),
            "mutation_enabled": bool(mutation_enabled),
            "mutation_rate": float(mutation_rate),
            "workers": int(workers),
            "top_k": int(top_k),
            "merge_strategy": str(merge_strategy),
            "max_cycles": int(max_cycles),
            "execution_mode": str(execution_mode),
            "llm_backend": str(llm_backend),
            "llm_mode": str(llm_mode),
            "hypothesis_enabled": bool(hypothesis_enabled),
            "law_enabled": bool(law_enabled),
            "law_min_confidence": float(law_min_confidence),
            "law_top_k": int(law_top_k),
            "law_bias_strength": float(law_bias_strength),
            "mini_candidate_enabled": bool(mini_candidate_enabled),
            "mini_candidate_top_k": int(mini_candidate_top_k),
            "mini_candidate_min_effect_size": float(mini_candidate_min_effect_size),
            "mini_candidate_min_support": int(mini_candidate_min_support),
            "mini_candidates_json": str(mini_candidates_json),
            "mini_generated_dir": str(mini_generated_dir),
            "mini_shadow_queue_jsonl": str(mini_shadow_queue_jsonl),
            "law_influence_json": str(law_influence_json),
            "law_evolution_enabled": bool(law_evolution_enabled),
            "law_evolution_top_k": int(law_evolution_top_k),
            "law_evolution_min_support": int(law_evolution_min_support),
            "law_evolution_retire_effect_size": float(law_evolution_retire_effect_size),
            "law_evolution_mutation_strength": float(law_evolution_mutation_strength),
            "law_ranking_json": str(law_ranking_json),
            "law_mutations_json": str(law_mutations_json),
            "law_retired_json": str(law_retired_json),
            "law_cross_civ_eval_json": str(law_cross_civ_eval_json),
            "law_family_leaderboard_html": str(law_family_leaderboard_html),
            "law_family_leaderboard_json": str(law_family_leaderboard_json),
            "law_family_environment_heatmap_html": str(law_family_environment_heatmap_html),
            "law_family_environment_heatmap_json": str(law_family_environment_heatmap_json),
            "speciation_enabled": bool(speciation_enabled),
            "species_count": int(species_count),
            "merge_enabled": bool(merge_enabled),
            "merge_rate": float(merge_rate),
            "max_merge_offspring": int(max_merge_offspring),
            "environment_variation_enabled": bool(environment_variation_enabled),
            "environment_profiles": profiles if bool(environment_variation_enabled) else ["default"],
            "migration_enabled": bool(migration_enabled),
            "migration_rate": float(migration_rate),
            "max_migration_offspring": int(max_migration_offspring),
            "lineage_jsonl": str(lineage_path),
            "lineage_event_log_jsonl": str(lineage_event_path),
            "fitness_window_log_jsonl": str(fitness_window_path),
            "ecosystem_flow_log_jsonl": str(ecosystem_flow_path),
            "innovation_event_log_jsonl": str(innovation_event_path),
            "innovation_fitness_jump_threshold": float(innovation_fitness_jump_threshold),
            "sandbox_breaker_enabled": bool(sandbox_breaker_enabled),
            "sandbox_breaker_config_path": str(sandbox_breaker_config_path),
            "sandbox_breaker_seed": int(sandbox_breaker_seed),
            "sandbox_breaker_score_blend_alpha": float(sandbox_breaker_score_blend_alpha),
            "sandbox_breaker_migration_rate": float(sandbox_breaker_migration_rate),
            "sandbox_breaker_max_destructions_per_cycle": int(sandbox_breaker_max_destructions_per_cycle),
            "sandbox_breaker_post_switch_settling_cycles": int(sandbox_breaker_post_switch_settling_cycles),
            "sandbox_breaker_post_switch_destruction_scale": float(sandbox_breaker_post_switch_destruction_scale),
            "sandbox_breaker_post_switch_migration_scale": float(sandbox_breaker_post_switch_migration_scale),
            "sandbox_breaker_post_switch_refinement_cycles": int(sandbox_breaker_post_switch_refinement_cycles),
            "sandbox_breaker_post_switch_refinement_mutation_scale": float(
                sandbox_breaker_post_switch_refinement_mutation_scale
            ),
            "sandbox_breaker_post_switch_refinement_branch_bonus": int(
                sandbox_breaker_post_switch_refinement_branch_bonus
            ),
            "sandbox_breaker_post_switch_threshold_break_bias_cycles": int(
                sandbox_breaker_post_switch_threshold_break_bias_cycles
            ),
            "sandbox_breaker_post_switch_threshold_break_score_bonus": float(
                sandbox_breaker_post_switch_threshold_break_score_bonus
            ),
            "sandbox_breaker_event_log_jsonl": str(sandbox_breaker_event_path),
        },
    }

    summary_path = Path(multi_civ_summary_json)
    history_path = Path(multi_civ_history_jsonl)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    mini_candidates_payload: Dict[str, Any] | None = None
    summary_updated = False
    if bool(mini_candidate_enabled) or bool(law_evolution_enabled):
        build_law_influence_dashboard_v01(
            multi_civ_summary_json=str(summary_path),
            output_html=str(law_influence_html),
            output_json=str(law_influence_json),
            pre_window_size=max(1, int(law_influence_pre_window_size)),
            post_window_size=max(1, int(law_influence_post_window_size)),
        )
        if bool(law_evolution_enabled):
            winner_law_candidates = summary.get("selection", {}).get("winner_knowledge", {}).get("law_candidates_json", "")
            law_evolution_payload = build_law_evolution_v01(
                law_influence_json=str(law_influence_json),
                source_law_candidates_json=str(winner_law_candidates),
                output_ranking_json=str(law_ranking_json),
                output_mutated_json=str(law_mutations_json),
                output_retired_json=str(law_retired_json),
                top_k=max(0, int(law_evolution_top_k)),
                min_support=max(1, int(law_evolution_min_support)),
                retire_effect_size=float(law_evolution_retire_effect_size),
                mutation_strength=float(law_evolution_mutation_strength),
            )
            summary["law_evolution"] = law_evolution_payload
            cross_eval_payload = _build_law_cross_civ_eval_v01(
                rows=rows,
                winner_civilization_id=str(summary.get("selection", {}).get("winner", "")),
                law_mutations_json=str(law_mutations_json),
                output_json=str(law_cross_civ_eval_json),
                min_confidence=float(law_min_confidence),
            )
            summary["law_cross_civ_eval"] = {
                "count": int(cross_eval_payload.get("kpi", {}).get("count", 0)),
                "avg_generalization_score": _safe_float(
                    cross_eval_payload.get("kpi", {}).get("avg_generalization_score", 0.0), 0.0
                ),
                "law_cross_civ_eval_json": str(law_cross_civ_eval_json),
            }
            family_payload = build_law_family_leaderboard_v01(
                law_mutations_json=str(law_mutations_json),
                law_cross_civ_eval_json=str(law_cross_civ_eval_json),
                output_html=str(law_family_leaderboard_html),
                output_json=str(law_family_leaderboard_json),
            )
            summary["law_family_leaderboard"] = {
                "family_count": int(family_payload.get("kpi", {}).get("family_count", 0)),
                "top_family_id": str(family_payload.get("kpi", {}).get("top_family_id", "")),
                "top_family_score": _safe_float(family_payload.get("kpi", {}).get("top_family_score", 0.0), 0.0),
                "law_family_leaderboard_html": str(law_family_leaderboard_html),
                "law_family_leaderboard_json": str(law_family_leaderboard_json),
            }
            heatmap_payload = build_law_family_environment_heatmap_v01(
                law_family_leaderboard_json=str(law_family_leaderboard_json),
                multi_civ_summary_json=str(summary_path),
                output_html=str(law_family_environment_heatmap_html),
                output_json=str(law_family_environment_heatmap_json),
            )
            summary["law_family_environment_heatmap"] = {
                "cell_count": int(heatmap_payload.get("kpi", {}).get("cell_count", 0)),
                "family_count": int(heatmap_payload.get("kpi", {}).get("family_count", 0)),
                "environment_count": int(heatmap_payload.get("kpi", {}).get("environment_count", 0)),
                "law_family_environment_heatmap_html": str(law_family_environment_heatmap_html),
                "law_family_environment_heatmap_json": str(law_family_environment_heatmap_json),
            }
            summary_updated = True

    if bool(mini_candidate_enabled):
        mini_candidates_payload = build_mini_candidates_from_law_v01(
            law_influence_json=str(law_influence_json),
            top_k=max(0, int(mini_candidate_top_k)),
            min_effect_size=float(mini_candidate_min_effect_size),
            min_support=max(0, int(mini_candidate_min_support)),
            output_json=str(mini_candidates_json),
            generated_dir=str(mini_generated_dir),
        )
        queue_path = Path(mini_shadow_queue_jsonl)
        for cand in mini_candidates_payload.get("mini_candidates", []):
            if not isinstance(cand, dict):
                continue
            _append_jsonl(
                queue_path,
                {
                    "version": "v0.1",
                    "timestamp": _now_iso(),
                    "status": "pending",
                    "run_id": run_id,
                    "source": "law_to_mini_v01",
                    "mini_id": cand.get("mini_id"),
                    "source_law": cand.get("source_law"),
                    "effect_size": cand.get("effect_size"),
                    "support": cand.get("support"),
                    "impact_score": cand.get("impact_score"),
                    "candidate": cand,
                },
            )
        summary["mini_candidates"] = {
            "count": int(mini_candidates_payload.get("count", 0)),
            "mini_candidates_json": str(mini_candidates_json),
            "mini_shadow_queue_jsonl": str(mini_shadow_queue_jsonl),
            "law_influence_json": str(law_influence_json),
        }
        summary_updated = True

    if summary_updated:
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for row in rows:
        _append_jsonl(
            history_path,
            {
                "version": "v0.1",
                "timestamp": _now_iso(),
                "run_id": run_id,
                **row,
            },
        )

    dashboard_payload = _build_dashboard_payload(summary)
    dashboard_json_path = Path(dashboard_json)
    dashboard_html_path = Path(dashboard_html)
    dashboard_json_path.parent.mkdir(parents=True, exist_ok=True)
    dashboard_html_path.parent.mkdir(parents=True, exist_ok=True)
    dashboard_json_path.write_text(
        json.dumps(dashboard_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    dashboard_html_path.write_text(_render_dashboard_html(dashboard_payload), encoding="utf-8")
    return summary


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Parallel Civilization Runner v0.1")
    p.add_argument("--civilization-count", type=int, default=3)
    p.add_argument("--max-parallel", type=int, default=3)
    p.add_argument("--generations", type=int, default=1)
    p.add_argument("--mutation-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--mutation-rate", type=float, default=0.10)
    p.add_argument("--lineage-jsonl", default="no_stall/civilization/multi_civ_lineage_v01.jsonl")
    p.add_argument("--base-output-dir", default="no_stall/civilization/parallel_runs_v01")
    p.add_argument("--multi-civ-summary-json", default="no_stall/civilization/multi_civ_summary_v01.json")
    p.add_argument("--multi-civ-history-jsonl", default="no_stall/civilization/multi_civ_history_v01.jsonl")
    p.add_argument("--dashboard-html", default="no_stall/dashboard/parallel_civilizations_dashboard_v01.html")
    p.add_argument("--dashboard-json", default="no_stall/dashboard/parallel_civilizations_dashboard_v01.json")
    p.add_argument("--workers", type=int, default=5)
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--merge-strategy", default="hybrid", choices=["score", "stability", "hybrid"])
    p.add_argument("--interval-sec", type=float, default=0.0)
    p.add_argument("--max-cycles", type=int, default=3)
    p.add_argument("--execution-mode", default="queue", choices=["direct", "queue"])
    p.add_argument("--branch-run-limit", type=int, default=0)
    p.add_argument("--branch-time-limit-sec", type=float, default=0.0)
    p.add_argument("--budget-breach-limit", type=int, default=1)
    p.add_argument("--llm-backend", default="none")
    p.add_argument("--llm-mode", default="single", choices=["single", "multi_role"])
    p.add_argument("--llm-shadow-sampling-rate", type=float, default=0.1)
    p.add_argument("--hypothesis-enabled", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--hypothesis-window-size", type=int, default=10)
    p.add_argument("--law-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--law-min-confidence", type=float, default=0.60)
    p.add_argument("--law-top-k", type=int, default=5)
    p.add_argument("--law-bias-strength", type=float, default=0.50)
    p.add_argument("--mini-candidate-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--mini-candidate-top-k", type=int, default=5)
    p.add_argument("--mini-candidate-min-effect-size", type=float, default=0.80)
    p.add_argument("--mini-candidate-min-support", type=int, default=5)
    p.add_argument("--mini-candidates-json", default="no_stall/research/mini_candidates_v01.json")
    p.add_argument("--mini-generated-dir", default="no_stall/minis/generated")
    p.add_argument("--mini-shadow-queue-jsonl", default="no_stall/experiment/mini_shadow_queue_v01.jsonl")
    p.add_argument("--law-influence-html", default="no_stall/research/law_influence_dashboard_v01.html")
    p.add_argument("--law-influence-json", default="no_stall/research/law_influence_dashboard_v01.json")
    p.add_argument("--law-influence-pre-window-size", type=int, default=3)
    p.add_argument("--law-influence-post-window-size", type=int, default=3)
    p.add_argument("--law-evolution-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--law-evolution-top-k", type=int, default=5)
    p.add_argument("--law-evolution-min-support", type=int, default=3)
    p.add_argument("--law-evolution-retire-effect-size", type=float, default=-0.2)
    p.add_argument("--law-evolution-mutation-strength", type=float, default=0.05)
    p.add_argument("--law-ranking-json", default="no_stall/research/law_ranking_v01.json")
    p.add_argument("--law-mutations-json", default="no_stall/research/law_mutations_v01.json")
    p.add_argument("--law-retired-json", default="no_stall/research/law_retired_v01.json")
    p.add_argument("--law-cross-civ-eval-json", default="no_stall/research/law_cross_civ_eval_v01.json")
    p.add_argument("--law-family-leaderboard-html", default="no_stall/research/law_family_leaderboard_v01.html")
    p.add_argument("--law-family-leaderboard-json", default="no_stall/research/law_family_leaderboard_v01.json")
    p.add_argument(
        "--law-family-environment-heatmap-html",
        default="no_stall/research/law_family_environment_heatmap_v01.html",
    )
    p.add_argument(
        "--law-family-environment-heatmap-json",
        default="no_stall/research/law_family_environment_heatmap_v01.json",
    )
    p.add_argument("--speciation-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--species-count", type=int, default=2)
    p.add_argument("--merge-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--merge-rate", type=float, default=0.10)
    p.add_argument("--max-merge-offspring", type=int, default=2)
    p.add_argument("--environment-variation-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--environment-profiles", default="reasoning_heavy,exploration_heavy,generalization_heavy")
    p.add_argument("--migration-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--migration-rate", type=float, default=0.05)
    p.add_argument("--max-migration-offspring", type=int, default=2)
    p.add_argument("--lineage-event-log-jsonl", default="no_stall/research/lineage_event_log_v01.jsonl")
    p.add_argument("--fitness-window-log-jsonl", default="no_stall/research/fitness_window_log_v01.jsonl")
    p.add_argument("--ecosystem-flow-log-jsonl", default="no_stall/research/ecosystem_flow_log_v01.jsonl")
    p.add_argument("--innovation-event-log-jsonl", default="no_stall/research/innovation_event_log_v01.jsonl")
    p.add_argument("--innovation-fitness-jump-threshold", type=float, default=0.10)
    p.add_argument("--sandbox-breaker-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument(
        "--sandbox-breaker-config-path",
        default="no_stall/research/sandbox_breaker/sandbox_config_v01.json",
    )
    p.add_argument("--sandbox-breaker-seed", type=int, default=7)
    p.add_argument("--sandbox-breaker-score-blend-alpha", type=float, default=0.25)
    p.add_argument("--sandbox-breaker-migration-rate", type=float, default=0.20)
    p.add_argument("--sandbox-breaker-max-destructions-per-cycle", type=int, default=2)
    p.add_argument("--sandbox-breaker-post-switch-settling-cycles", type=int, default=0)
    p.add_argument("--sandbox-breaker-post-switch-destruction-scale", type=float, default=0.30)
    p.add_argument("--sandbox-breaker-post-switch-migration-scale", type=float, default=0.50)
    p.add_argument("--sandbox-breaker-post-switch-refinement-cycles", type=int, default=0)
    p.add_argument("--sandbox-breaker-post-switch-refinement-mutation-scale", type=float, default=0.50)
    p.add_argument("--sandbox-breaker-post-switch-refinement-branch-bonus", type=int, default=1)
    p.add_argument("--sandbox-breaker-post-switch-threshold-break-bias-cycles", type=int, default=0)
    p.add_argument("--sandbox-breaker-post-switch-threshold-break-score-bonus", type=float, default=0.0)
    p.add_argument("--sandbox-breaker-event-log-jsonl", default="no_stall/research/sandbox_breaker_event_log_v01.jsonl")
    return p


def main() -> None:
    args = _build_parser().parse_args()
    summary = run_parallel_civilizations_v01(
        civilization_count=args.civilization_count,
        max_parallel=args.max_parallel,
        generations=args.generations,
        mutation_enabled=args.mutation_enabled,
        mutation_rate=args.mutation_rate,
        lineage_jsonl=args.lineage_jsonl,
        base_output_dir=args.base_output_dir,
        multi_civ_summary_json=args.multi_civ_summary_json,
        multi_civ_history_jsonl=args.multi_civ_history_jsonl,
        dashboard_html=args.dashboard_html,
        dashboard_json=args.dashboard_json,
        workers=args.workers,
        top_k=args.top_k,
        merge_strategy=args.merge_strategy,
        interval_sec=args.interval_sec,
        max_cycles=args.max_cycles,
        execution_mode=args.execution_mode,
        branch_run_limit=args.branch_run_limit,
        branch_time_limit_sec=args.branch_time_limit_sec,
        budget_breach_limit=args.budget_breach_limit,
        llm_backend=args.llm_backend,
        llm_mode=args.llm_mode,
        llm_shadow_sampling_rate=args.llm_shadow_sampling_rate,
        hypothesis_enabled=args.hypothesis_enabled,
        hypothesis_window_size=args.hypothesis_window_size,
        law_enabled=args.law_enabled,
        law_min_confidence=args.law_min_confidence,
        law_top_k=args.law_top_k,
        law_bias_strength=args.law_bias_strength,
        mini_candidate_enabled=args.mini_candidate_enabled,
        mini_candidate_top_k=args.mini_candidate_top_k,
        mini_candidate_min_effect_size=args.mini_candidate_min_effect_size,
        mini_candidate_min_support=args.mini_candidate_min_support,
        mini_candidates_json=args.mini_candidates_json,
        mini_generated_dir=args.mini_generated_dir,
        mini_shadow_queue_jsonl=args.mini_shadow_queue_jsonl,
        law_influence_html=args.law_influence_html,
        law_influence_json=args.law_influence_json,
        law_influence_pre_window_size=args.law_influence_pre_window_size,
        law_influence_post_window_size=args.law_influence_post_window_size,
        law_evolution_enabled=bool(args.law_evolution_enabled),
        law_evolution_top_k=args.law_evolution_top_k,
        law_evolution_min_support=args.law_evolution_min_support,
        law_evolution_retire_effect_size=args.law_evolution_retire_effect_size,
        law_evolution_mutation_strength=args.law_evolution_mutation_strength,
        law_ranking_json=args.law_ranking_json,
        law_mutations_json=args.law_mutations_json,
        law_retired_json=args.law_retired_json,
        law_cross_civ_eval_json=args.law_cross_civ_eval_json,
        law_family_leaderboard_html=args.law_family_leaderboard_html,
        law_family_leaderboard_json=args.law_family_leaderboard_json,
        law_family_environment_heatmap_html=args.law_family_environment_heatmap_html,
        law_family_environment_heatmap_json=args.law_family_environment_heatmap_json,
        speciation_enabled=bool(args.speciation_enabled),
        species_count=args.species_count,
        merge_enabled=bool(args.merge_enabled),
        merge_rate=args.merge_rate,
        max_merge_offspring=args.max_merge_offspring,
        environment_variation_enabled=bool(args.environment_variation_enabled),
        environment_profiles=args.environment_profiles,
        migration_enabled=bool(args.migration_enabled),
        migration_rate=args.migration_rate,
        max_migration_offspring=args.max_migration_offspring,
        lineage_event_log_jsonl=args.lineage_event_log_jsonl,
        fitness_window_log_jsonl=args.fitness_window_log_jsonl,
        ecosystem_flow_log_jsonl=args.ecosystem_flow_log_jsonl,
        innovation_event_log_jsonl=args.innovation_event_log_jsonl,
        innovation_fitness_jump_threshold=args.innovation_fitness_jump_threshold,
        sandbox_breaker_enabled=bool(args.sandbox_breaker_enabled),
        sandbox_breaker_config_path=args.sandbox_breaker_config_path,
        sandbox_breaker_seed=args.sandbox_breaker_seed,
        sandbox_breaker_score_blend_alpha=args.sandbox_breaker_score_blend_alpha,
        sandbox_breaker_migration_rate=args.sandbox_breaker_migration_rate,
        sandbox_breaker_max_destructions_per_cycle=args.sandbox_breaker_max_destructions_per_cycle,
        sandbox_breaker_post_switch_settling_cycles=args.sandbox_breaker_post_switch_settling_cycles,
        sandbox_breaker_post_switch_destruction_scale=args.sandbox_breaker_post_switch_destruction_scale,
        sandbox_breaker_post_switch_migration_scale=args.sandbox_breaker_post_switch_migration_scale,
        sandbox_breaker_post_switch_refinement_cycles=args.sandbox_breaker_post_switch_refinement_cycles,
        sandbox_breaker_post_switch_refinement_mutation_scale=args.sandbox_breaker_post_switch_refinement_mutation_scale,
        sandbox_breaker_post_switch_refinement_branch_bonus=args.sandbox_breaker_post_switch_refinement_branch_bonus,
        sandbox_breaker_post_switch_threshold_break_bias_cycles=args.sandbox_breaker_post_switch_threshold_break_bias_cycles,
        sandbox_breaker_post_switch_threshold_break_score_bonus=args.sandbox_breaker_post_switch_threshold_break_score_bonus,
        sandbox_breaker_event_log_jsonl=args.sandbox_breaker_event_log_jsonl,
    )
    print(
        json.dumps(
            {
                "run_id": summary.get("run_id"),
                "civilization_count": summary.get("kpi", {}).get("civilization_count", 0),
                "best_civilization": summary.get("kpi", {}).get("best_civilization", ""),
                "multi_civ_summary_json": args.multi_civ_summary_json,
                "multi_civ_history_jsonl": args.multi_civ_history_jsonl,
                "dashboard_html": args.dashboard_html,
                "dashboard_json": args.dashboard_json,
                "lineage_jsonl": args.lineage_jsonl,
                "lineage_event_log_jsonl": args.lineage_event_log_jsonl,
                "fitness_window_log_jsonl": args.fitness_window_log_jsonl,
                "ecosystem_flow_log_jsonl": args.ecosystem_flow_log_jsonl,
                "innovation_event_log_jsonl": args.innovation_event_log_jsonl,
                "sandbox_breaker_event_log_jsonl": args.sandbox_breaker_event_log_jsonl,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
