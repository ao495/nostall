from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.codegen.step_interaction_graph import (
    interaction_prior_for_strategy,
    record_step_interaction_event,
)


def test_interaction_graph_records_edges_and_prior(tmp_path: Path) -> None:
    state_path = tmp_path / "interaction_state.json"
    out_dir = tmp_path
    for i in range(12):
        event = {
            "node": f"n{i}",
            "failure_type": "schema_mismatch",
            "router_dominant_cause": "sigma_drop",
            "strategy_mode": "research_opt",
            "patch_strategy": "schema_clamp",
            "success": True,
        }
        record_step_interaction_event(event, state_path=state_path, out_dir=out_dir)

    files = list(tmp_path.glob("step_interaction_edges_*.jsonl"))
    assert files
    rows = [json.loads(x) for x in files[0].read_text(encoding="utf-8").splitlines() if x.strip()]
    assert rows
    assert "edges" in rows[-1]

    prior = interaction_prior_for_strategy(
        "schema_clamp",
        failure_type="schema_mismatch",
        router_cause="sigma_drop",
        strategy_mode="research_opt",
        state_path=state_path,
    )
    assert prior > 0.0
