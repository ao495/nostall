from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall import mini_evolution as evo


def test_v18_mini_decision_trace_written_on_apply(tmp_path: Path) -> None:
    minis_dir = tmp_path / "minis"
    (minis_dir / "m1").mkdir(parents=True, exist_ok=True)
    profile_path = minis_dir / "m1" / "profile.json"
    profile_path.write_text(
        json.dumps({"mini_id": "m1", "status": "active", "fitness": {"success_rate": 0.5}}, ensure_ascii=False),
        encoding="utf-8",
    )

    manager = evo.MiniEvolutionManager(minis_dir=minis_dir)
    trace_jsonl = tmp_path / "mini_decision_trace.jsonl"
    eval_result = {
        "m1": {
            "mini_id": "m1",
            "role": "evaluator",
            "evo_score": 0.7,
            "selector_score": 0.74,
            "elite": False,
            "retire": False,
            "scheduler_policy_score": 0.63,
            "scheduler_policy_bonus": 0.013,
            "scheduler_policy_trace": {"features": {"drift_rate": 0.1}},
        }
    }

    manager.apply_evolution_to_profiles(eval_result, trace_jsonl=trace_jsonl)

    assert trace_jsonl.exists()
    lines = [x for x in trace_jsonl.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row["mini_id"] == "m1"
    assert row["role"] == "evaluator"
    assert "scheduler_policy_score" in row
    assert "scheduler_policy_bonus" in row

