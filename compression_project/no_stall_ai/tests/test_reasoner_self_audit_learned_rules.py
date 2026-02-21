from __future__ import annotations

import json
from pathlib import Path

from no_stall.minis.reasoner_core.self_audit import generate_self_audit


def test_self_audit_uses_learned_rule_candidate(monkeypatch, tmp_path: Path) -> None:
    rule_file = tmp_path / "rule_candidate_v1.json"
    payload = {
        "rules": [
            {
                "name": "coherence_low_constraint_first_rule",
                "condition": {"rule_hit": "coherence_low"},
                "recommended_policy": "constraint-first",
                "support": 0.4,
                "confidence": 0.7,
                "impact_core_score": 0.2,
                "impact_drift_reduction": 0.1,
            },
            {
                "name": "drift_high_structure_first_rule",
                "condition": {"rule_hit": "drift_high"},
                "recommended_policy": "structure-first",
                "support": 0.5,
                "confidence": 0.6,
                "impact_core_score": 0.15,
                "impact_drift_reduction": 0.09,
            },
        ]
    }
    rule_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("NOSTALL_RULE_CANDIDATE_PATH", str(rule_file))

    result = {
        "scores": {
            "coherence": 0.45,
            "drift": 0.2,
            "stability": 0.7,
            "reward_gain": 0.7,
        },
        "meta": {"policy_mode_selected": "hybrid"},
    }
    audit = generate_self_audit({"task": "x"}, result)
    assert audit["recommended_policy"] == "constraint-first"
    assert audit["policy_source"] == "rule_candidate_v1"
    assert "coherence_low" in audit["rule_hits"]


def test_self_audit_fallback_when_no_learned_match(monkeypatch, tmp_path: Path) -> None:
    rule_file = tmp_path / "rule_candidate_v1.json"
    payload = {
        "rules": [
            {
                "name": "drift_high_structure_first_rule",
                "condition": {"rule_hit": "drift_high"},
                "recommended_policy": "structure-first",
                "support": 0.5,
                "confidence": 0.6,
                "impact_core_score": 0.15,
                "impact_drift_reduction": 0.09,
            }
        ]
    }
    rule_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("NOSTALL_RULE_CANDIDATE_PATH", str(rule_file))

    result = {
        "scores": {
            "coherence": 0.80,
            "drift": 0.10,
            "stability": 0.40,
            "reward_gain": 0.70,
        },
        "meta": {"policy_mode_selected": "hybrid"},
    }
    audit = generate_self_audit({"task": "x"}, result)
    assert audit["recommended_policy"] == "safety-first"
    assert audit["policy_source"] == "static_rules"
    assert "stability_low" in audit["rule_hits"]


def test_self_audit_prefers_higher_weighted_learned_rule(monkeypatch, tmp_path: Path) -> None:
    rule_file = tmp_path / "rule_candidate_v1.json"
    payload = {
        "rules": [
            {
                "name": "coherence_low_constraint_first_rule",
                "condition": {"rule_hit": "coherence_low"},
                "recommended_policy": "constraint-first",
                "support": 0.4,
                "confidence": 0.9,
                "impact_core_score": 0.12,
                "impact_drift_reduction": 0.03,
                "weight_next": 1.0,
            },
            {
                "name": "drift_high_structure_first_rule",
                "condition": {"rule_hit": "drift_high"},
                "recommended_policy": "structure-first",
                "support": 0.3,
                "confidence": 0.7,
                "impact_core_score": 0.2,
                "impact_drift_reduction": 0.1,
                "weight_next": 2.5,
            },
        ]
    }
    rule_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("NOSTALL_RULE_CANDIDATE_PATH", str(rule_file))

    result = {
        "scores": {
            "coherence": 0.45,
            "drift": 0.5,
            "stability": 0.7,
            "reward_gain": 0.7,
        },
        "meta": {"policy_mode_selected": "hybrid"},
    }
    audit = generate_self_audit({"task": "x"}, result)
    assert audit["recommended_policy"] == "structure-first"
    assert audit["policy_source"] == "rule_candidate_v1"
