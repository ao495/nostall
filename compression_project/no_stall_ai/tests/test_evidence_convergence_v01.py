"""
Tests for Phase 5 Stage 1: Evidence Convergence Detection.

Coverage:
  1. Independent observations converging -> high strength, converged=True
  2. Repeated identical phrasing (caching, not learning) -> NOT converged
  3. Failed evidence drags consistency -> lower strength
  4. Non-ASCII / off-theme text -> no spurious match
  5. Broad theme + short text -> not penalized (coverage is aggregate)
  6. load_evidence parses real-shaped records and skips junk
  7. Smoke test against the live experience_db.jsonl if present
"""

import json
from pathlib import Path

import pytest

from no_stall.promotion.evidence_convergence_v01 import (
    Evidence,
    PatternTheme,
    DEFAULT_THEMES,
    tokenize,
    load_evidence,
    detect_convergence,
    build_report,
)


JSON_THEME = PatternTheme(
    name="JSON_Schema_Error_Handling",
    keywords=("json", "schema", "parse", "validate", "validator", "fallback"),
    min_hits=2,
)


def _ev(text: str, success: bool = True, score: float = 1.0) -> Evidence:
    return Evidence(
        text=text,
        operation="code_fix",
        success=success,
        score=score,
        tokens=tokenize(text),
    )


def _many(text: str, n: int, success: bool = True) -> list[Evidence]:
    """Simulate reuse: the same phrasing observed `n` times (as in real data,
    where each task phrasing recurs ~29x). Independence stays 1 per phrasing;
    support (reuse frequency) grows."""
    return [_ev(text, success=success) for _ in range(n)]


def _result_for(results, name):
    return next(r for r in results if r.pattern_name == name)


def test_independent_observations_converge():
    """Four distinct phrasings (each reused) about JSON schema converge strongly."""
    evidence = (
        _many("tighten json schema and add fallback validator", 8)
        + _many("tighten json schema and validate output", 8)
        + _many("validate json schema before parse", 8)
        + _many("repair the json validator fallback path", 8)
    )
    res = _result_for(detect_convergence(evidence, [JSON_THEME]), JSON_THEME.name)
    assert res.converged is True
    assert res.independence == 4
    assert res.consistency == 1.0
    assert res.convergence_strength >= 0.6


def test_repetition_is_not_convergence():
    """Ten identical log lines are caching, not learning -> not converged."""
    evidence = [_ev("fix parse error and validate json schema") for _ in range(10)]
    res = _result_for(detect_convergence(evidence, [JSON_THEME]), JSON_THEME.name)
    assert res.support == 10
    assert res.independence == 1          # only one distinct phrasing
    assert res.converged is False         # independence guard blocks promotion


def test_failures_reduce_strength():
    """Convergent phrasings that mostly failed should score lower than all-success."""
    all_success = [
        _ev("tighten json schema and validate output", success=True),
        _ev("switch parser only when schema mismatch appears", success=True),
    ]
    mostly_failed = [
        _ev("tighten json schema and validate output", success=False),
        _ev("switch parser only when schema mismatch appears", success=False),
    ]
    s_ok = _result_for(detect_convergence(all_success, [JSON_THEME]), JSON_THEME.name)
    s_bad = _result_for(detect_convergence(mostly_failed, [JSON_THEME]), JSON_THEME.name)
    assert s_ok.convergence_strength > s_bad.convergence_strength
    assert s_bad.consistency == 0.0
    assert s_bad.convergence_strength == 0.0


def test_offtheme_and_nonascii_do_not_match():
    """Japanese / unrelated text must not match an English keyword theme."""
    evidence = [
        _ev("設計方針を出力せよ"),
        _ev("12 + 30 を計算して答えて"),
        _ev("agent framework overview"),
    ]
    res = _result_for(detect_convergence(evidence, [JSON_THEME]), JSON_THEME.name)
    assert res.support == 0
    assert res.convergence_strength == 0.0
    assert res.converged is False


def test_broad_theme_short_text_not_penalized():
    """A short clean match against a rich theme should still converge.

    Regression guard for the original bug where per-record specificity
    (hits / total_keywords) crushed broad themes.
    """
    broad = PatternTheme(
        name="Broad",
        keywords=("json", "schema", "parse", "parser", "parsing",
                  "validate", "validator", "validation", "fallback", "mismatch"),
        min_hits=2,
    )
    evidence = (
        _many("tighten json schema and add fallback validator", 8)
        + _many("tighten json schema and validate output", 8)
        + _many("switch parser only when schema mismatch appears", 8)
    )
    res = _result_for(detect_convergence(evidence, [broad]), "Broad")
    assert res.converged is True
    assert res.convergence_strength >= 0.6


def test_load_evidence_parses_and_skips(tmp_path: Path):
    """load_evidence reads real-shaped records and skips blanks / junk / textless."""
    db = tmp_path / "db.jsonl"
    rows = [
        json.dumps({
            "timestamp": "2026-03-19T18:54:42",
            "task_payload": {"text": "tighten json schema", "operation": "code_fix"},
            "mini_results": [{"mini_id": "m1", "success": True, "final_score": 1.0}],
        }),
        "",                                   # blank -> skipped
        "{not valid json",                    # junk -> skipped
        json.dumps({"task_payload": {"operation": "repair"}}),  # no text -> skipped
        json.dumps({
            "task_payload": {"text": "parse error during repair", "operation": "repair"},
            "mini_results": [{"mini_id": "m1", "success": False, "final_score": 0.0}],
        }),
    ]
    db.write_text("\n".join(rows), encoding="utf-8")

    evidence = load_evidence(db)
    assert len(evidence) == 2
    assert evidence[0].success is True
    assert evidence[1].success is False
    assert evidence[1].operation == "repair"


def test_build_report_shape(tmp_path: Path):
    db = tmp_path / "db.jsonl"
    phrasings = (
        "tighten json schema and add fallback validator",
        "switch parser only when schema mismatch appears",
        "repair the json validator fallback path",
    )
    db.write_text(
        "\n".join(
            json.dumps({
                "task_payload": {"text": t, "operation": "code_fix"},
                "mini_results": [{"mini_id": "m1", "success": True, "final_score": 1.0}],
            })
            for t in phrasings
            for _ in range(6)
        ),
        encoding="utf-8",
    )
    report = build_report(db)
    assert report["version"] == "evidence_convergence_v01"
    assert report["total_evidence"] == 18
    assert "JSON_Schema_Error_Handling" in report["converged_patterns"]


@pytest.mark.parametrize("db_path", [Path("memory/experience_db.jsonl")])
def test_real_db_smoke(db_path: Path):
    """If the live experience_db is present, JSON schema handling must converge."""
    if not db_path.exists():
        pytest.skip(f"{db_path} not present in this checkout")
    report = build_report(db_path)
    assert report["total_evidence"] > 0
    assert "JSON_Schema_Error_Handling" in report["converged_patterns"]
    json_result = next(
        r for r in report["results"]
        if r["pattern_name"] == "JSON_Schema_Error_Handling"
    )
    assert json_result["convergence_strength"] >= 0.8
    assert json_result["independence"] >= 2
