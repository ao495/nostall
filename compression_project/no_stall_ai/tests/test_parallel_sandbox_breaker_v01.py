import json
from pathlib import Path

from no_stall.research.sandbox_breaker.run_parallel_sandbox_v01 import (
    SandboxBreakerConfigV01,
    run_parallel_sandbox_breaker_v01,
)


def test_parallel_sandbox_breaker_v01_runs_and_writes_artifacts(tmp_path: Path) -> None:
    out_dir = tmp_path / "sandbox_breaker_out"
    config = SandboxBreakerConfigV01(
        cycles=12,
        seed=11,
        output_dir=str(out_dir),
        migration_interval=4,
        max_destructions_per_cycle=2,
    )
    summary = run_parallel_sandbox_breaker_v01(config)

    assert summary["result"]["cycles"] == 12
    assert summary["result"]["sandbox_count"] == 5
    assert len(summary["result"]["sandboxes"]) == 5
    assert summary["result"]["winner_sandbox_id"]
    assert "sandbox_dominance" in summary["result"]
    assert "dominance_counts" in summary["result"]
    assert "destruction_rate" in summary["result"]

    summary_path = out_dir / "summary.json"
    history_path = out_dir / "history.jsonl"
    events_path = out_dir / "events.jsonl"
    assert summary_path.exists()
    assert history_path.exists()
    assert events_path.exists()

    history_rows = [line for line in history_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(history_rows) == (12 * 5)
    first_history = json.loads(history_rows[0])
    assert "exploration_entropy" in first_history
    assert "policy_entropy" in first_history
    assert "migration_count" in first_history
    assert "sandbox_role" in first_history

    event_rows = [json.loads(line) for line in events_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(event_rows) >= 1
    assert any(row.get("type") == "migration" for row in event_rows)
