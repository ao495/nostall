"""
generate_promotion_e2e_synthetic_v01.py
Writes the SYNTHETIC fixture used to run the Knowledge Promotion Layer end to
end (theme link -> cluster map -> phase7c adapter -> Stage 7/8 -> Stage 9 ->
Stage 6 -> Stage 10).

Why synthetic: the real data on the development PC is too thin to exercise the
path (experience_db: a few days of repeated test requests with no
pattern_hash; no phase7c snapshot was ever persisted; pattern_registry.json
holds one factory test pattern that matches no theme). Every record written
here carries ``"synthetic": true``.

Output (deterministic; re-running overwrites with identical content):
    data/synthetic/promotion_e2e_v01/
        experience_db.jsonl          Stage 1 input (themes converge)
        phase7c_run_01.json ...      phase7c snapshots, one per observation run
        soft_gate_audit_run_01.jsonl soft-gate audit rows per run (Stage 7)
        README.md                    scenario + expected outcome

Scenario:
    - Stage 1-3 build two clusters: the pipeline cluster (JSON schema /
      config recovery / retry backoff) is promoted SOFT; the encoding cluster
      is not promoted.
    - phase7c patterns: two realize JSON, one config, one retry, one encoding;
      one is ambiguous (two themes), one matches nothing. Several share the
      operation_name "code_fix" across clusters, so only pattern_hash can tell
      them apart.
    - The retry pattern decays over four runs: 0.95 (healthy), 0.82 and 0.80
      with no degradation flags yet (silent decay -> Stage 10 caps the
      promoted cluster at WATCHING after the second low run), then 0.78 with
      timeout / recovery-latency flags (Stage 8 + Stage 5 -> DEGRADED).

Run:
    python scripts/generate_promotion_e2e_synthetic_v01.py [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

DEFAULT_OUT_DIR = Path("data/synthetic/promotion_e2e_v01")

# --------------------------------------------------------------------------
# Stage 1 evidence: distinct phrasings per theme (independence drives strength)
# --------------------------------------------------------------------------

_EVIDENCE: Dict[str, List[str]] = {
    "json": [
        "tighten json schema and add fallback validator",
        "validate json output against schema before parse",
        "switch parser only when schema mismatch appears",
        "json parse error handled by fallback validator",
        "schema validation catches json mismatch early",
        "add json schema validator with parse fallback",
        "validate parser output with json schema",
        "json schema mismatch triggers fallback parsing",
    ],
    "config": [
        "recover config after drift with non-fatal repair",
        "config drift repair keeps warnings non-fatal",
        "repair config schema drift during recovery",
        "config recovery emits warnings instead of crash",
        "recover from config drift using repair step",
        "non-fatal config repair after schema drift",
    ],
    "retry": [
        "retry network call with exponential backoff",
        "backoff and retry on network timeout",
        "exponential backoff stops retry loop",
        "network timeout handled by retry with backoff",
        "retry loop guarded by exponential backoff",
        "timeout retry uses exponential backoff on network",
    ],
    "encoding": [
        "force utf-8 encoding for console logging",
        "cp932 console encoding fixed to utf-8",
        "logging encoding set to utf-8 for console",
        "utf-8 logging avoids cp932 console errors",
        "console logging encoding pinned to utf-8",
    ],
}
_REPEATS = 6  # each phrasing observed several times


def experience_records() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    n = 0
    for theme, texts in _EVIDENCE.items():
        for rep in range(_REPEATS):
            for i, text in enumerate(texts):
                n += 1
                # the encoding theme is weaker: a third of its runs fail
                ok = not (theme == "encoding" and (rep + i) % 3 == 0)
                rows.append({
                    "timestamp": f"2026-11-{1 + n % 28:02d}T09:{n % 60:02d}:00+09:00",
                    "task_payload": {"text": text, "operation": "code_fix"},
                    "mini_results": [{"success": ok, "final_score": 0.9 if ok else 0.3}],
                    "source": "synthetic",
                    "synthetic": True,
                })
    return rows


# --------------------------------------------------------------------------
# phase7c snapshots (save_snapshot shape: {"patterns": {hash: record}})
# --------------------------------------------------------------------------

_DEG_KEYS = (
    "recovery_latency_increasing", "timeout_rate_increasing",
    "rollback_frequency_increasing", "pressure_increasing", "variance_increasing",
)

# hash -> (operation_name, step_sequence, metadata text)
_PATTERNS: Dict[str, Dict[str, Any]] = {
    "syn_h_json_validate": {
        "operation_name": "code_fix",
        "step_sequence": ["factory:json_validate", "check schema"],
    },
    "syn_h_json_fallback": {
        "operation_name": "code_fix",
        "step_sequence": ["parse json", "fallback validator"],
    },
    "syn_h_config_repair": {
        "operation_name": "repair",
        "step_sequence": ["detect config drift", "repair config"],
    },
    "syn_h_retry_backoff": {
        "operation_name": "code_fix",
        "step_sequence": ["retry network call", "exponential backoff"],
    },
    "syn_h_encoding": {
        "operation_name": "code_fix",
        "metadata": {"factory_operation": "fix utf-8 console encoding"},
    },
    "syn_h_ambiguous": {
        "operation_name": "code_fix",
        "step_sequence": ["config recovery", "json schema parse"],
    },
    "syn_h_unmatched": {
        "operation_name": "package_check",
        "step_sequence": ["factory:package_check"],
    },
}

# per run: hash -> (decay_factor, active degradation signals)
#   run 1: healthy                         -> Stage 6 HARD_ELIGIBLE
#   run 2: silent decay (no flags yet)      -> still HARD_ELIGIBLE (1 low run)
#   run 3: silent decay again               -> Stage 10 caps to WATCHING
#   run 4: decay + degradation flags        -> Stage 8/5 mark DEGRADED
_RUNS: List[Dict[str, Any]] = [
    {"syn_h_retry_backoff": (0.95, ())},
    {"syn_h_retry_backoff": (0.82, ())},
    {"syn_h_retry_backoff": (0.80, ())},
    {"syn_h_retry_backoff": (0.78, ("timeout_rate_increasing",
                                    "recovery_latency_increasing"))},
]
_STABLE = (0.97, ())


def phase7c_snapshot(run_index: int) -> Dict[str, Any]:
    run = _RUNS[run_index]
    patterns: Dict[str, Any] = {}
    for h, base in _PATTERNS.items():
        decay, active = run.get(h, _STABLE)
        patterns[h] = {
            "pattern_hash": h,
            **base,
            "decay_factor": decay,
            "degradation_signals": {k: (k in active) for k in _DEG_KEYS},
            "synthetic": True,
        }
    return {
        "timestamp": f"2026-12-{run_index + 1:02d}T00:00:00+00:00",
        "pattern_count": len(patterns),
        "patterns": patterns,
        "source": "synthetic",
        "synthetic": True,
    }


# --------------------------------------------------------------------------
# soft-gate audit rows (Stage 7 input): clean, diverse outcomes per run
# --------------------------------------------------------------------------

_AUDIT_PER_CLUSTER = 12


def soft_gate_audit(run_index: int, cluster_ids: List[str]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for cid in cluster_ids:
        for i in range(_AUDIT_PER_CLUSTER):
            rows.append({
                "audit_id": f"syn_audit_r{run_index + 1}_{cid}_{i:02d}",
                "timestamp": f"2026-12-{run_index + 1:02d}T01:{i:02d}:00+00:00",
                "cluster_id": cid,
                "decision": "WATCH",
                "enforcement": False,
                "environment": f"env_{i % 3}",
                "participant_id": f"user_{i % 4}",
                "latency_ms": 120 + i,
                "source": "synthetic",
                "synthetic": True,
            })
    return rows


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def generate(out_dir: Path = DEFAULT_OUT_DIR) -> Dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(out_dir / "experience_db.jsonl", experience_records())
    # audit rows are written for the cluster ids Stage 2 assigns to this data
    # (cluster_00 = pipeline cluster, cluster_01 = encoding cluster)
    for i in range(len(_RUNS)):
        with (out_dir / f"phase7c_run_{i + 1:02d}.json").open("w", encoding="utf-8") as fh:
            json.dump(phase7c_snapshot(i), fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        _write_jsonl(
            out_dir / f"soft_gate_audit_run_{i + 1:02d}.jsonl",
            soft_gate_audit(i, ["cluster_00", "cluster_01"]),
        )
    return {"out_dir": str(out_dir), "runs": len(_RUNS)}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    args = p.parse_args()
    print(json.dumps(generate(Path(args.out_dir)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
