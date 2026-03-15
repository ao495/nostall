from scripts.run_runtime_execution_phase_v01 import run_execution_phase


def test_run_execution_phase_builds_success_summary():
    runtime_hints_payload = {
        "scenario_to_runtime_hints": [
            {
                "scenario": "language_delay_v01.html",
                "runtime_repair_hints": [
                    {
                        "action": "WAIT_CONTENT_READY",
                        "hint_type": "wait_condition",
                        "selector": "#content",
                        "conditions": [
                            {"type": "dom_ready", "params": {}},
                            {"type": "non_empty_text", "params": {"min_length": 1}},
                        ],
                        "policy": {"timeout_ms": 10, "interval_ms": 1, "retry": 0},
                        "trigger": {
                            "law": "LAW_DELAYED_CONTENT_READY",
                            "failure_type": "delayed_content_ready",
                            "scenario": "language_delay_v01.html",
                        },
                    }
                ],
            }
        ]
    }

    payload = run_execution_phase(runtime_hints_payload)

    assert payload["summary"]["total_hints"] == 1
    assert payload["summary"]["success_count"] == 1
    assert payload["summary"]["failure_count"] == 0
    assert payload["summary"]["success_rate"] == 1.0
    assert payload["summary"]["by_hint_type"]["wait_condition"]["total"] == 1
    assert payload["summary"]["by_hint_type"]["wait_condition"]["success"] == 1
    assert payload["summary"]["by_hint_type"]["wait_condition"]["failure"] == 0
    assert payload["summary"]["by_subtype"]["delayed_content_ready"]["total"] == 1
    assert payload["summary"]["by_subtype"]["delayed_content_ready"]["success"] == 1
    assert payload["summary"]["by_law"]["LAW_DELAYED_CONTENT_READY"]["total"] == 1
    assert payload["summary"]["by_law"]["LAW_DELAYED_CONTENT_READY"]["success"] == 1
    assert payload["summary"]["by_scenario"]["language_delay_v01.html"]["success"] == 1
    assert payload["summary"]["by_scenario_and_subtype"]["language_delay_v01.html"]["delayed_content_ready"]["success"] == 1
    assert payload["summary"]["by_scenario_and_law"]["language_delay_v01.html"]["LAW_DELAYED_CONTENT_READY"]["success"] == 1
    assert payload["summary"]["failure_reasons"] == {}
    assert payload["records"][0]["result"]["result"]["success"] is True


def test_run_execution_phase_injects_single_failure_for_target_law():
    runtime_hints_payload = {
        "scenario_to_runtime_hints": [
            {
                "scenario": "language_delay_v01.html",
                "runtime_repair_hints": [
                    {
                        "action": "WAIT_CONTENT_READY",
                        "hint_type": "wait_condition",
                        "selector": "#content",
                        "conditions": [
                            {"type": "dom_ready", "params": {}},
                            {"type": "non_empty_text", "params": {"min_length": 1}},
                        ],
                        "policy": {"timeout_ms": 10, "interval_ms": 1, "retry": 0},
                        "trigger": {
                            "law": "LAW_DELAYED_CONTENT_READY",
                            "failure_type": "delayed_content_ready",
                            "scenario": "language_delay_v01.html",
                        },
                    }
                ],
            }
        ]
    }

    payload = run_execution_phase(
        runtime_hints_payload,
        perturb_law="LAW_DELAYED_CONTENT_READY",
        perturb_fail_count=1,
    )

    assert payload["summary"]["total_hints"] == 1
    assert payload["summary"]["success_count"] == 0
    assert payload["summary"]["failure_count"] == 1
    assert payload["summary"]["failure_reasons"]["TIMEOUT"] == 1
    assert payload["summary"]["by_law"]["LAW_DELAYED_CONTENT_READY"]["failure"] == 1
    assert payload["records"][0]["result"]["result"]["success"] is False
    assert payload["records"][0]["result"]["result"]["reason"] == "TIMEOUT"


def test_run_execution_phase_shuffle_and_jitter_keep_success():
    runtime_hints_payload = {
        "scenario_to_runtime_hints": [
            {
                "scenario": "mixed_v01.html",
                "runtime_repair_hints": [
                    {
                        "action": "WAIT_CONTENT_READY",
                        "hint_type": "wait_condition",
                        "selector": "#content",
                        "conditions": [
                            {"type": "dom_ready", "params": {}},
                            {"type": "non_empty_text", "params": {"min_length": 1}},
                        ],
                        "policy": {"timeout_ms": 10, "interval_ms": 1, "retry": 0},
                        "trigger": {
                            "law": "LAW_DELAYED_CONTENT_READY",
                            "failure_type": "delayed_content_ready",
                            "scenario": "mixed_v01.html",
                        },
                    },
                    {
                        "action": "WAIT_STATE_ENABLE",
                        "hint_type": "wait_state_enable",
                        "selector": "#save_button",
                        "conditions": [{"type": "element_enabled", "params": {}}],
                        "policy": {"timeout_ms": 10, "interval_ms": 1, "retry": 0},
                        "trigger": {
                            "law": "LAW_DELAYED_STATE_ENABLE",
                            "failure_type": "delayed_state_enable",
                            "scenario": "mixed_v01.html",
                        },
                    },
                ],
            }
        ]
    }

    payload = run_execution_phase(
        runtime_hints_payload,
        shuffle_hints=True,
        policy_jitter_ms=5,
    )

    assert payload["summary"]["total_hints"] == 2
    assert payload["summary"]["success_count"] == 2
    assert payload["summary"]["failure_count"] == 0
    assert payload["summary"]["success_rate"] == 1.0
    assert sorted(payload["summary"]["by_hint_type"].keys()) == ["wait_condition", "wait_state_enable"]
