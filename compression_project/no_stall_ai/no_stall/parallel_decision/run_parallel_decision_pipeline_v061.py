from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

from ..sandbox import ExecutionSandboxV01
from ..snapshot import SnapshotManagerV01
from .gantt_builder_v01 import GanttBuilderV01
from .parallel_decision_engine_v05 import ParallelDecisionEngineV05
from .parallel_decision_equilibrium_engine_v06 import ParallelDecisionEquilibriumEngineV06
from .snapshot_factory import SnapshotFactoryV01
from .snapshot_runtime_evaluator_v01 import SnapshotRuntimeEvaluatorV01


def run_parallel_decision_pipeline_v061(
    *,
    output_dir: str,
    snapshot_base_dir: str,
    parent_state: str,
    snapshot_store_dir: str = "no_stall/snapshots",
    snapshot_tag: str = "parallel_decision",
) -> Dict[str, Any]:
    target_out_dir = Path(output_dir)
    target_snap_dir = Path(snapshot_base_dir)
    target_out_dir.mkdir(parents=True, exist_ok=True)
    target_snap_dir.mkdir(parents=True, exist_ok=True)

    with ExecutionSandboxV01(tag="parallel_decision_v061") as sb:
        sandbox_out_dir = sb.work_dir / "parallel_decision_output"
        sandbox_snap_dir = sb.work_dir / "snapshots_v01"
        sandbox_out_dir.mkdir(parents=True, exist_ok=True)
        sandbox_snap_dir.mkdir(parents=True, exist_ok=True)

        snapshots = SnapshotFactoryV01(str(sandbox_snap_dir)).generate_all(parent_state=parent_state)
        gantt_path = GanttBuilderV01(str(sandbox_out_dir)).build(snapshots)
        gantt_tasks = json.loads(Path(gantt_path).read_text(encoding="utf-8"))
        runtime_eval = SnapshotRuntimeEvaluatorV01(str(sandbox_out_dir)).evaluate(snapshots)

        engine = ParallelDecisionEngineV05(str(sandbox_out_dir))
        first_v05 = engine.decide(snapshots, gantt_tasks, runtime_eval=runtime_eval)

        eq = ParallelDecisionEquilibriumEngineV06(str(sandbox_out_dir)).evaluate(
            history_jsonl_path=str(sandbox_out_dir / "parallel_decision_history_v01.jsonl"),
            decision_plan_v05_path=str(sandbox_out_dir / "decision_plan_v05.json"),
        )

        second_v05 = engine.decide(
            snapshots,
            gantt_tasks,
            runtime_eval=runtime_eval,
            equilibrium_v06_path=str(sandbox_out_dir / "decision_equilibrium_v06.json"),
        )

        # Commit only after all steps succeeded.
        sb.promote_tree(sandbox_out_dir, target_out_dir)
        sb.promote_tree(sandbox_snap_dir, target_snap_dir)

    eq_payload = (eq.get("equilibrium", {}) or {}) if isinstance(eq, dict) else {}
    phase_payload = (second_v05.get("phase", {}) or {}) if isinstance(second_v05, dict) else {}
    snapshot_sources = [
        target_out_dir / "decision_plan_v05.json",
        target_out_dir / "decision_equilibrium_v06.json",
        target_out_dir / "decision_phase_state_v01.json",
        target_out_dir / "parallel_decision_history_v01.jsonl",
        Path("no_stall/scheduler/scheduler_status.json"),
    ]
    snapshot_dir = SnapshotManagerV01(snapshot_store_dir).create_snapshot(
        snapshot_sources,
        tag=snapshot_tag,
        metadata={
            "source": "parallel_decision_v061",
            "phase": str(phase_payload.get("phase", "exploring")),
            "equilibrium_score": float(eq_payload.get("equilibrium_score", 0.0)),
            "lr_multiplier": float(phase_payload.get("lr_multiplier", 1.0)),
        },
    )

    return {
        "snapshot_count": len(snapshots),
        "gantt_path": str(target_out_dir / "gantt_v01.json"),
        "runtime_eval_path": str(target_out_dir / "snapshot_runtime_eval_v01.json"),
        "decision_plan_v05_path": str(target_out_dir / "decision_plan_v05.json"),
        "equilibrium_v06_path": str(target_out_dir / "decision_equilibrium_v06.json"),
        "phase_state_path": str(target_out_dir / "decision_phase_state_v01.json"),
        "history_path": str(target_out_dir / "parallel_decision_history_v01.jsonl"),
        "phase": str((second_v05.get("phase", {}) or {}).get("phase", "exploring")),
        "phase_score": float((second_v05.get("phase", {}) or {}).get("phase_score", 0.0)),
        "phase_lr_multiplier": float((second_v05.get("phase", {}) or {}).get("lr_multiplier", 1.0)),
        "first_v05_path": str(first_v05.get("output_path", target_out_dir / "decision_plan_v05.json")),
        "sandbox_committed": True,
        "snapshot_dir": snapshot_dir,
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Run Parallel Decision v05->v06->v06.1 pipeline.")
    p.add_argument("--output-dir", default="no_stall/parallel_decision/output")
    p.add_argument("--snapshot-base-dir", default="no_stall/snapshots_v01")
    p.add_argument("--snapshot-store-dir", default="no_stall/snapshots")
    p.add_argument("--snapshot-tag", default="parallel_decision")
    p.add_argument("--parent-state", default="nostall_main")
    args = p.parse_args()

    result = run_parallel_decision_pipeline_v061(
        output_dir=args.output_dir,
        snapshot_base_dir=args.snapshot_base_dir,
        parent_state=args.parent_state,
        snapshot_store_dir=args.snapshot_store_dir,
        snapshot_tag=args.snapshot_tag,
    )

    print(f"parallel_decision_v05={result['decision_plan_v05_path']}")
    print(f"parallel_decision_v06={result['equilibrium_v06_path']}")
    print(f"parallel_decision_phase_state={result['phase_state_path']}")
    print(f"parallel_decision_phase={result['phase']}")
    print(f"parallel_decision_phase_score={result['phase_score']:.6f}")
    print(f"parallel_decision_phase_lr_multiplier={result['phase_lr_multiplier']:.3f}")
    print(f"parallel_decision_snapshot={result['snapshot_dir']}")


if __name__ == "__main__":
    main()
