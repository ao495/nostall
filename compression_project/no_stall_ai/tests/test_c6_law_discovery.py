from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.law_discovery_engine import discover_rule_candidates, run_law_discovery_cycle
from no_stall_ai.no_stall.map_kernel.map_kernel_state_manager import load_state


def _write_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def test_c6_discovery_generates_candidates(tmp_path: Path) -> None:
    log_root = tmp_path / "parallel_logs"
    fp = log_root / "step_logic_metrics_20260101.jsonl"
    rows = []
    for _ in range(12):
        rows.append(
            {
                "strategy_mode": "stabilize",
                "success": True,
                "metrics": {"drift_after": 0.05},
                "kernel_reward_signal": {"runtime_eff": 0.6},
            }
        )
    for _ in range(5):
        rows.append(
            {
                "strategy_mode": "explore",
                "success": False,
                "metrics": {"drift_after": 0.4},
                "kernel_reward_signal": {"runtime_eff": 0.2},
            }
        )
    _write_rows(fp, rows)

    out = discover_rule_candidates(log_root=log_root, max_records=200, min_confidence=0.55, max_candidates=3)
    assert out["rows"] == len(rows)
    assert isinstance(out["candidates"], list)


def test_c6_run_cycle_applies_rules_safely(tmp_path: Path) -> None:
    log_root = tmp_path / "parallel_logs"
    fp = log_root / "step_logic_metrics_20260101.jsonl"
    _write_rows(
        fp,
        [
            {"strategy_mode": "stabilize", "success": True, "metrics": {"drift_after": 0.05}},
            {"strategy_mode": "stabilize", "success": True, "metrics": {"drift_after": 0.06}},
            {"strategy_mode": "stabilize", "success": True, "metrics": {"drift_after": 0.04}},
            {"strategy_mode": "stabilize", "success": True, "metrics": {"drift_after": 0.03}},
        ],
    )
    state_path = tmp_path / "map_kernel_state.json"
    candidates_path = tmp_path / "law_candidates_latest.json"
    run_law_discovery_cycle(
        state_path=state_path,
        log_root=log_root,
        candidates_path=candidates_path,
        max_records=100,
    )
    state = load_state(state_path)
    assert "rules" in state
    assert isinstance(state["rules"], list)
    assert candidates_path.exists()

