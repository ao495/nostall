from __future__ import annotations

import json
from pathlib import Path

from no_stall.observation.local_observer_v01 import (
    build_from_paths_v01,
    build_local_observer_v01,
    render_local_observer_markdown_v01,
    write_local_observer_outputs_v01,
)


PHASE10_3_FIXED_DOC = """
## Status

- control_observation: fixed
- diagnostic_confirmation: fixed
- reproducibility: ensured via dataset, logs, and Codex diagnostic evidence

This completes Phase 10.3 control-observation freeze.
"""


def test_build_local_observer_reports_phase10_3_fixed() -> None:
    summary = build_local_observer_v01(
        phase_doc_text=PHASE10_3_FIXED_DOC,
        git_status_lines=[],
    )
    assert summary["current_status"] == "Phase 10.3 完全固定済み"
    assert summary["blocking_issue"] == "none"
    assert summary["next_action"] == "local_observer_v01 PoC を最小スコープで進める"


def test_build_local_observer_handoff_mentions_next_work() -> None:
    summary = build_local_observer_v01(
        phase_doc_text=PHASE10_3_FIXED_DOC,
        git_status_lines=[],
    )
    handoff = summary["handoff_summary"]
    assert "Phase 10.3 完全固定済み" in handoff
    assert "local_observer_v01 PoC" in handoff


def test_build_local_observer_keeps_git_status_summary() -> None:
    summary = build_local_observer_v01(
        phase_doc_text=PHASE10_3_FIXED_DOC,
        git_status_lines=[" M no_stall/example.py", "?? tests/example.py"],
    )
    git_status = summary["inputs"]["git_status"]
    assert git_status["dirty"] is True
    assert git_status["line_count"] == 2


def test_state_blocking_issue_overrides_default() -> None:
    summary = build_local_observer_v01(
        phase_doc_text=PHASE10_3_FIXED_DOC,
        git_status_lines=[],
        state={"blocking_issue": "manual_review_required"},
    )
    assert summary["blocking_issue"] == "manual_review_required"


def test_build_from_paths_reads_latest_log(tmp_path: Path) -> None:
    phase_doc = tmp_path / "phase.md"
    phase_doc.write_text(PHASE10_3_FIXED_DOC, encoding="utf-8")
    latest_log = tmp_path / "latest.jsonl"
    latest_log.write_text(
        json.dumps({"blocking_issue": "latest_log_hold"}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    summary = build_from_paths_v01(
        phase_doc_path=phase_doc,
        latest_log_path=latest_log,
        git_status_lines=[],
    )
    assert summary["blocking_issue"] == "latest_log_hold"
    assert summary["inputs"]["latest_log_available"] is True


def test_write_local_observer_outputs(tmp_path: Path) -> None:
    summary = build_local_observer_v01(
        phase_doc_text=PHASE10_3_FIXED_DOC,
        git_status_lines=[],
    )
    out_json = tmp_path / "local_observer.json"
    out_md = tmp_path / "local_observer.md"
    write_local_observer_outputs_v01(summary, out_json=out_json, out_md=out_md)
    written = json.loads(out_json.read_text(encoding="utf-8"))
    assert written["current_status"] == "Phase 10.3 完全固定済み"
    assert "Phase 10.3 完全固定済み" in out_md.read_text(encoding="utf-8")
    assert "Handoff Summary" in render_local_observer_markdown_v01(summary)
