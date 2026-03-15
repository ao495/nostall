import json

from analysis.ui_failure_law_mapper_v01 import load_law_definitions, map_classifier_results_to_laws


def test_maps_classifier_results_to_laws():
    classifier_payload = {
        "results": [
            {
                "scenario": "duplicate_save_buttons_v01.html",
                "failure_family": "ambiguity",
                "failure_type": "duplicate_save_buttons",
            },
            {
                "scenario": "dynamic_relabel_after_save_v01.html",
                "failure_family": "identity_drift",
                "failure_type": "dynamic_relabel_after_save",
            },
        ]
    }
    laws = load_law_definitions("analysis/ui_failure_laws_v01.json")
    payload = map_classifier_results_to_laws(classifier_payload, laws)

    assert payload["law_counts"]["LAW_AMBIGUITY_DUPLICATE_IDENTITY"] == 1
    assert payload["law_counts"]["LAW_IDENTITY_DRIFT_RELABEL"] == 1
    first = payload["scenario_to_laws"][0]
    second = payload["scenario_to_laws"][1]
    assert first["scenario"] == "duplicate_save_buttons_v01.html"
    assert "LAW_AMBIGUITY_DUPLICATE_IDENTITY" in first["laws"]
    assert second["scenario"] == "dynamic_relabel_after_save_v01.html"
    assert "LAW_IDENTITY_DRIFT_RELABEL" in second["laws"]
