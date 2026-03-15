from analysis.ui_failure_law_report_v01 import build_markdown


def test_build_markdown_contains_laws_and_scenarios():
    law_payload = {
        "laws": {
            "LAW_X": {"title": "Law X", "summary": "Summary X"},
        },
        "top_laws": [
            {"law_id": "LAW_X", "title": "Law X", "summary": "Summary X", "count": 2},
        ],
        "scenario_to_laws": [
            {
                "scenario": "sample.html",
                "failure_family": "ambiguity",
                "failure_type": "duplicate_save_buttons",
                "laws": ["LAW_X"],
            }
        ],
    }
    report_payload = {
        "confidence_summary": {
            "average_confidence": 0.8,
            "min_confidence": 0.6,
            "max_confidence": 0.9,
            "average_signal_margin": 3.2,
        },
        "low_confidence_cases": [
            {"scenario": "sample.html", "confidence": 0.7, "signal_margin": 0.4}
        ],
        "top_confusions": [
            {
                "scenario": "sample.html",
                "confusion_candidates": [{"failure_type": "other_case"}],
                "signal_margin": 0.4,
            }
        ],
        "law_stability_trend": {
            "LAW_X": {
                "previous_score": 0.8,
                "current_score": 0.6,
                "trend": "Declining",
                "declining_streak": 2,
            }
        },
        "law_stability_trend_summary": {
            "total_laws": 1,
            "improving_count": 0,
            "stable_count": 0,
            "declining_count": 1,
        },
        "law_stability_streak_summary": {
            "LAW_X": {
                "declining_streak": 2,
            }
        },
    }
    markdown = build_markdown(law_payload, report_payload)
    assert "# UI Failure Laws v01" in markdown
    assert "LAW_X" in markdown
    assert "`sample.html`" in markdown
    assert "confidence=0.7" in markdown
    assert "## Law Stability Trend" in markdown
    assert "declining=`1`" in markdown
    assert "⚠ `LAW_X` -> `Declining x2`" in markdown
