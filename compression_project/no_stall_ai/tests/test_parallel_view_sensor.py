from __future__ import annotations

from no_stall_ai.no_stall.reasoning.parallel_view_sensor import ParallelViewSensor


def test_parallel_view_sensor_returns_expected_schema() -> None:
    sensor = ParallelViewSensor()
    context = {
        "expected_role": "architect",
        "domain": "scheduler",
        "structural_field": {"drift": 0.2},
    }
    out = "architect scheduler これは矛盾を含む"

    r = sensor.evaluate(context, out)

    assert set(r.keys()) == {"scores", "failed", "stability_score", "trace"}
    assert isinstance(r["scores"], dict)
    assert isinstance(r["failed"], list)
    assert isinstance(r["trace"], dict)
    assert 0.0 <= float(r["stability_score"]) <= 1.0
    assert "consistency" in r["scores"]
    assert "consistency" in r["failed"]

