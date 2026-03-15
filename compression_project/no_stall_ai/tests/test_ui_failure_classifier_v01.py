from __future__ import annotations

from pathlib import Path

from analysis.ui_failure_classifier_v01 import classify_feature_vectors
from analysis.ui_failure_feature_extractor_v01 import load_feature_vectors_from_traces


REPO_ROOT = Path(__file__).resolve().parents[1]
TRACE_DIR = REPO_ROOT / "artifacts" / "trace_capture_v02"


def _classify_one(trace_name: str):
    vectors = load_feature_vectors_from_traces([str(TRACE_DIR / trace_name)])
    assert len(vectors) == 1
    result = classify_feature_vectors(vectors)[0]
    return result


def test_classifies_dynamic_relabel_after_save():
    result = _classify_one("dynamic_relabel_trace_v02.json")
    assert result["failure_type"] == "dynamic_relabel_after_save"
    assert result["axis"]["identity_drift"] is True


def test_classifies_iframe_like_relabel():
    result = _classify_one("iframe_like_relabel_trace_v02.json")
    assert result["failure_type"] == "iframe_like_relabel"
    assert result["axis"]["identity_drift"] is True
    assert result["axis"]["delayed_subtree"] is True


def test_classifies_duplicate_tab():
    result = _classify_one("duplicate_tab_trace_v02.json")
    assert result["failure_type"] == "duplicate_tab"
    assert result["axis"]["ambiguity"] is True


def test_classifies_duplicate_save_buttons():
    result = _classify_one("duplicate_save_trace_v02.json")
    assert result["failure_type"] == "duplicate_save_buttons"


def test_classifies_transient_duplicate_subtree():
    result = _classify_one("transient_duplicate_subtree_trace_v02.json")
    assert result["failure_type"] == "transient_duplicate_subtree"
