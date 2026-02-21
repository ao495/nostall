from __future__ import annotations

from no_stall_ai.no_stall.reasoning import OutputConvergenceLoopV01


def test_output_converges_when_drift_and_delta_are_small() -> None:
    loop = OutputConvergenceLoopV01(max_iter=5, drift_threshold=0.4, delta_drift_eps=0.02, coherence_threshold=0.8)

    drifts = iter([0.80, 0.52, 0.39, 0.385])

    def gen(input_text: str, prev: str, i: int, ctx: dict) -> list[str]:
        return [f"{input_text}-cand-{i}"]

    def fuse(candidates: list[str], prev: str, i: int, ctx: dict) -> str:
        return candidates[0]

    result = loop.run(
        input_text="task",
        generate_candidates=gen,
        fuse_candidates=fuse,
        context={
            "coherence_evaluator": lambda *_: 0.92,
            "drift_evaluator": lambda *_: next(drifts),
            "contradiction_evaluator": lambda *_: 0,
        },
    )

    assert result["converged"] is True
    assert result["iterations"] == 4
    assert len(result["trace"]) == 4
    assert result["trace"][-1]["converged"] is True


def test_output_not_converged_when_contradiction_remains() -> None:
    loop = OutputConvergenceLoopV01(max_iter=3, drift_threshold=0.4, delta_drift_eps=0.02, coherence_threshold=0.8)

    result = loop.run(
        input_text="task",
        generate_candidates=lambda *_: ["x"],
        fuse_candidates=lambda c, *_: c[0],
        context={
            "coherence_evaluator": lambda *_: 0.95,
            "drift_evaluator": lambda *_: 0.20,
            "contradiction_evaluator": lambda *_: 1,
        },
    )

    assert result["converged"] is False
    assert result["iterations"] == 3
    assert all(row["contradiction_count"] == 1 for row in result["trace"])


def test_output_not_converged_when_drift_not_improving() -> None:
    loop = OutputConvergenceLoopV01(max_iter=3, drift_threshold=0.4, delta_drift_eps=0.005, coherence_threshold=0.8)
    drifts = iter([0.60, 0.59, 0.58])

    result = loop.run(
        input_text="task",
        generate_candidates=lambda *_: ["x"],
        fuse_candidates=lambda c, *_: c[0],
        context={
            "coherence_evaluator": lambda *_: 0.90,
            "drift_evaluator": lambda *_: next(drifts),
            "contradiction_evaluator": lambda *_: 0,
        },
    )

    assert result["converged"] is False
    assert result["iterations"] == 3
    assert result["trace"][-1]["drift"] == 0.58

