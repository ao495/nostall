from __future__ import annotations

import json
import time
from pathlib import Path

from no_stall.research.research_queue_v01 import (
    QueueAdmissionController,
    _task_effective_priority,
    complete_task_v01,
    enqueue_research_task_v01,
    lease_next_task_v01,
    recover_stale_running_tasks_v01,
)


def test_admission_rate_limit_observer_bucket():
    ctl = QueueAdmissionController()
    base = 1000.0
    task = {
        "source": "observer",
        "expected_gain": 0.8,
        "uncertainty": 0.8,
        "novelty": 1.0,
        "cost_estimate": 0.0,
        "risk": 0.0,
    }
    accepted = 0
    for _ in range(6):
        ok, reason, _ = ctl.allow_task(task, family_failures=0, now_ts=base)
        assert ok is True
        assert reason == "accepted"
        accepted += 1
    assert accepted == 6
    ok, reason, _ = ctl.allow_task(task, family_failures=0, now_ts=base)
    assert ok is False
    assert reason == "rate_limited"


def test_admission_score_gate_rejects_low_score():
    ctl = QueueAdmissionController()
    task = {
        "source": "observer",
        "expected_gain": 0.0,
        "uncertainty": 0.0,
        "novelty": 0.0,
        "cost_estimate": 10.0,
        "risk": 10.0,
    }
    ok, reason, score = ctl.allow_task(task, family_failures=0, now_ts=1000.0)
    assert ok is False
    assert reason == "score_too_low"
    assert score < ctl.threshold


def test_admission_family_cooldown_blocks_task():
    ctl = QueueAdmissionController()
    task = {
        "source": "observer",
        "expected_gain": 0.7,
        "uncertainty": 0.5,
        "novelty": 1.0,
        "cost_estimate": 0.1,
        "risk": 0.1,
    }
    ok, reason, _ = ctl.allow_task(task, family_failures=3, now_ts=1000.0)
    assert ok is False
    assert reason == "cooldown_family"


def test_effective_priority_applies_attempt_decay():
    now = time.time()
    task = {
        "priority": 1.0,
        "attempt": 3,
        "created_at": "2026-03-12T00:00:00+00:00",
    }
    val = _task_effective_priority(task, now_ts=now, aging_factor=0.0)
    assert abs(val - (1.0 * (0.7**3))) < 1e-9


def test_lease_prefers_non_decayed_task(tmp_path):
    root = str(tmp_path / "queue")
    first = enqueue_research_task_v01(
        kind="mutation_variance_test",
        priority=1.0,
        params={"m": 0.3},
        source="observer",
        root_dir=root,
        expected_gain=0.8,
        uncertainty=0.4,
    )
    second = enqueue_research_task_v01(
        kind="diversity_experiment",
        priority=1.0,
        params={"v": 2},
        source="observer",
        root_dir=root,
        expected_gain=0.8,
        uncertainty=0.4,
    )
    assert first["ok"] is True and second["ok"] is True

    # first task: running -> stale recovery => queued with attempt +1 (decay)
    lease1 = lease_next_task_v01(root_dir=root, aging_factor=0.0)
    assert lease1["ok"] is True
    recover = recover_stale_running_tasks_v01(root_dir=root, heartbeat_timeout_sec=0.0)
    assert recover["ok"] is True
    assert lease1["task_id"] in recover["task_ids"]

    lease2 = lease_next_task_v01(root_dir=root, aging_factor=0.0)
    assert lease2["ok"] is True
    assert lease2["task_id"] == second["task_id"]


def test_complete_sets_default_result_ref_and_map_event(tmp_path):
    root = str(tmp_path / "queue")
    created = enqueue_research_task_v01(
        kind="law_validation_test",
        priority=0.9,
        params={"x": 1},
        source="observer",
        root_dir=root,
        expected_gain=0.7,
        uncertainty=0.4,
    )
    assert created["ok"] is True
    task_id = created["task_id"]

    leased = lease_next_task_v01(root_dir=root)
    assert leased["ok"] is True
    assert leased["task_id"] == task_id

    done = complete_task_v01(task_id=task_id, root_dir=root)
    assert done["ok"] is True

    queue_rows = [json.loads(x) for x in (Path(root) / "research_queue.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    latest = next(row for row in reversed(queue_rows) if row.get("task_id") == task_id)
    assert latest["status"] == "done"
    assert latest["result_ref"] == f"artifacts/research/{task_id}/result.json"

    map_rows = [json.loads(x) for x in (Path(root) / "research_map.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert any(row.get("type") == "task_created" and row.get("task_id") == task_id for row in map_rows)
    assert any(row.get("type") == "experiment_result" and row.get("task_id") == task_id for row in map_rows)


def test_enqueue_supports_research_phase_field(tmp_path):
    root = str(tmp_path / "queue")
    created = enqueue_research_task_v01(
        kind="law_validation_test",
        priority=0.7,
        params={"k": 1},
        research_phase="validation",
        source="observer",
        root_dir=root,
        expected_gain=0.4,
        uncertainty=0.2,
    )
    assert created["ok"] is True
    assert created["task"]["research_phase"] == "validation"


def test_lease_respects_phase_deficit_priority(tmp_path):
    root = str(tmp_path / "queue")
    t1 = enqueue_research_task_v01(
        kind="seed_explore",
        priority=1.0,
        params={"n": 1},
        research_phase="exploration",
        source="observer",
        root_dir=root,
        expected_gain=0.5,
        uncertainty=0.4,
    )
    t2 = enqueue_research_task_v01(
        kind="seed_explore_2",
        priority=1.0,
        params={"n": 2},
        research_phase="exploration",
        source="observer",
        root_dir=root,
        expected_gain=0.5,
        uncertainty=0.4,
    )
    t3 = enqueue_research_task_v01(
        kind="seed_validate",
        priority=1.0,
        params={"n": 3},
        research_phase="validation",
        source="observer",
        root_dir=root,
        expected_gain=0.5,
        uncertainty=0.4,
    )
    assert t1["ok"] and t2["ok"] and t3["ok"]

    # Keep exploration running to create a phase deficit for validation.
    first_lease = lease_next_task_v01(root_dir=root, aging_factor=0.0, phase_balance_weight=1.0)
    assert first_lease["ok"] is True
    assert first_lease["task"]["research_phase"] == "exploration"

    second_lease = lease_next_task_v01(root_dir=root, aging_factor=0.0, phase_balance_weight=1.0)
    assert second_lease["ok"] is True
    assert second_lease["task"]["research_phase"] == "validation"
