
import pytest
import sys
import os
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from utils.rule_checker import enforce_min_rules

def test_no_change_needed():
    """ルール適用の必要がない場合、テキストは変更されず、フラグはFalseになるべき"""
    compressed = "This is a test."
    original = "This is a complete test sentence."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert modified_text == compressed
    assert not rule_hits

def test_paren_balance_fix():
    """開いた括弧が閉じられるべき"""
    compressed = "This is a (test"
    original = "This is a (test) of parenthesis."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert modified_text == "This is a (test)"
    assert any(hit["rule"] == "paren_balance" for hit in rule_hits)

def test_number_preservation():
    """数値が保持されるべき"""
    compressed = "The value is 123"
    original = "The value is 123 meters."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert "123" in modified_text
    assert not any(hit["rule"] == "number_preserve" for hit in rule_hits) # このテストは、ルールが適用されないことを期待します。

def test_avoid_cutoff_before_conjunctions():
    """'and', 'but', 'which', 'that' の前でカットオフされないようにする"""
    test_cases = [
        ("This is a test, and", "This is a test, and it continues.", "and it"),
        ("He ran fast, but", "He ran fast, but he was tired.", "but he"),
        ("This is the house which", "This is the house which Jack built.", "which Jack"),
        ("She said that", "She said that she would be late.", "that she"),
    ]
    for compressed, original, expected_fragment in test_cases:
        modified_text, rule_hits = enforce_min_rules(compressed, original)
        assert modified_text == f"{compressed} {expected_fragment.split(' ', 1)[1]}"
        assert any(hit["rule"] == "avoid_cutoff_before_conjunctions" for hit in rule_hits)

def test_colon_dash_preservation_fix():
    """コロンまたはダッシュの後にフレーズが保持されるべき"""
    # コロンの後にフレーズが欠落している場合
    compressed = "Note:"
    original = "Note: this is important."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert modified_text == "Note: this is important"
    assert any(hit["rule"] == "colon_dash_fix" for hit in rule_hits)

    # ダッシュの後にフレーズが欠落している場合
    compressed = "Warning –"
    original = "Warning – do not cut here."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert modified_text == "Warning – do not cut here"
    assert any(hit["rule"] == "colon_dash_fix" for hit in rule_hits)

    # 修正が不要な場合
    compressed = "Note: this is important"
    original = "Note: this is important."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert modified_text == "Note: this is important"
    assert not any(hit["rule"] == "colon_dash_fix" for hit in rule_hits)

    # 修正が不要な場合 (ダッシュ)
    compressed = "Warning – do not cut here"
    original = "Warning – do not cut here."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert modified_text == "Warning – do not cut here"
    assert not any(hit["rule"] == "colon_dash_fix" for hit in rule_hits)

def test_number_unit_preserve():
    """数値＋単位が保持されるべき"""
    compressed = "The package weighs."
    original = "The package weighs 42kg."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert "42kg" in modified_text
    assert any(hit["rule"] == "number_unit_preserve" for hit in rule_hits)

    compressed = "The temperature is 25C."
    original = "The temperature is 25C."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert "25C" in modified_text
    assert not any(hit["rule"] == "number_unit_preserve" for hit in rule_hits)

    compressed = "The value is 99.9%."
    original = "The value is 99.9%."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert "99.9%" in modified_text
    assert not any(hit["rule"] == "number_unit_preserve" for hit in rule_hits)

    compressed = "The value is 100μm."
    original = "The value is 100μm."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert "100μm" in modified_text
    assert not any(hit["rule"] == "number_unit_preserve" for hit in rule_hits)

    # 複数の数値＋単位が欠落している場合
    compressed = "Items."
    original = "Items: 10pcs, 50g, 1.5m."
    modified_text, rule_hits = enforce_min_rules(compressed, original)
    assert "10pcs" in modified_text
    assert "50g" in modified_text
    assert "1.5m" in modified_text
    assert any(hit["rule"] == "number_unit_preserve" for hit in rule_hits)
