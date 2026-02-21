from no_stall.minis.reasoning_log_mini.evaluation import (
    compute_core_score_v1,
    extract_reasoner_scores,
    judge_core_score_v1,
)
from no_stall.minis.reasoning_log_mini import log_core


def test_compute_core_score_v1_formula() -> None:
    score = compute_core_score_v1(
        {
            "coherence": 0.84,
            "drift": 0.10,
            "stability": 0.78,
            "reward_gain": 0.62,
        }
    )
    assert round(score, 4) == 0.81


def test_judge_core_score_v1_thresholds() -> None:
    assert judge_core_score_v1(0.72) == "success"
    assert judge_core_score_v1(0.60) == "retry"
    assert judge_core_score_v1(0.54) == "failure"


def test_extract_reasoner_scores_from_context() -> None:
    trace = {
        "context": {
            "coherence_score": 0.8,
            "drift_score": 0.2,
            "stability_score": 0.7,
            "reward_gain_score": 0.6,
        }
    }
    scores = extract_reasoner_scores(trace)
    assert scores == {
        "coherence": 0.8,
        "drift": 0.2,
        "stability": 0.7,
        "reward_gain": 0.6,
    }


def test_save_reasoning_trace_enriches_core_score(tmp_path) -> None:
    original_dir = log_core.LOG_DIR
    try:
        log_core.LOG_DIR = tmp_path
        trace = {
            "mini": "ReasonerMini",
            "task": "core_eval_test",
            "input": {"task": "x", "constraints": "y"},
            "context": {
                "coherence_score": 0.84,
                "drift_score": 0.10,
                "stability_score": 0.78,
                "reward_gain_score": 0.62,
                "safe_fallback_used": True,
            },
        }
        log_file = log_core.save_reasoning_trace(trace)
        assert log_file is not None

        record = log_file.read_text(encoding="utf-8").strip().splitlines()[-1]
        assert "\"core_score\": 0.81" in record
        assert "\"judgement\": \"success\"" in record
        assert "\"reasoner_version\": \"v1.0\"" in record
        assert "\"fallback_used\": true" in record
        assert "\"context_hash\"" in record
    finally:
        log_core.LOG_DIR = original_dir
