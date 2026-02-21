from __future__ import annotations

from no_stall_ai.no_stall.zero_inference.zero_inference_v01 import (
    build_zero_inference_v01,
    compute_sensors_v01,
    fuse_outputs_v01,
    normalize_input_v01,
    run_mini_civilization_v01,
)


def test_normalize_input_v01_text() -> None:
    payload = normalize_input_v01("Python function to add two numbers with error handling")
    assert payload["version"] == "v0.1"
    assert payload["type"] == "text"
    assert payload["token_count"] > 0
    assert isinstance(payload["surface"], str) and payload["surface"]


def test_sensor_and_fusion_ranges() -> None:
    mini_outputs = [
        {"mini": "logic_mini", "output": "logic", "confidence": 0.7},
        {"mini": "structure_mini", "output": "structure", "confidence": 0.8},
        {"mini": "error_mini", "output": "error", "confidence": 0.6},
    ]
    sensors = compute_sensors_v01(mini_outputs)
    assert 0.0 <= sensors["drift"] <= 1.0
    assert 0.0 <= sensors["coherence"] <= 1.0
    assert 0.0 <= sensors["stability"] <= 1.0

    fusion = fuse_outputs_v01(mini_outputs, sensors)
    assert fusion["trace"]["best_mini"] in {"logic_mini", "structure_mini", "error_mini"}
    assert isinstance(fusion["weights"], list) and len(fusion["weights"]) == 3


def test_build_zero_inference_v01_end_to_end() -> None:
    raw = {
        "type": "code",
        "raw": "def add(a, b):\n    return a + b\n# handle error",
        "hints": ["python", "constraint"],
    }
    result = build_zero_inference_v01(raw)
    assert result["version"] == "v0.1"
    assert "input" in result and "mini_outputs" in result and "sensors" in result and "fusion" in result
    assert len(result["mini_outputs"]) == 5
    assert result["output"]["final_trace"]["best_mini"] in {
        "logic_mini",
        "structure_mini",
        "error_mini",
        "example_mini",
        "constraint_mini",
    }
    assert isinstance(run_mini_civilization_v01(result["input"]), list)

