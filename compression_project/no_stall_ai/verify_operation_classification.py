#!/usr/bin/env python3
"""
verify_operation_classification.py - classify_operation_type の精度確認

experience_db.jsonl からランダムに20-30件抽出して、
実際の prompt に対して classify_operation_type の予測精度を検証します。

精度 < 70% の場合は修正が必要です。
"""

import json
import random
import sys
from pathlib import Path
from typing import List, Dict, Tuple


# ============================================================================
# Operation Classifier (from run_claude_commander_v01.py)
# ============================================================================

def classify_operation_type(prompt: str) -> str:
    """Classify using learned mapping + heuristic fallback"""
    from pathlib import Path
    import json

    # Load learned mapping
    if not hasattr(classify_operation_type, '_mapping_loaded'):
        mapping_file = Path("operation_mapping.json")
        classify_operation_type._mapping = {}
        classify_operation_type._mapping_loaded = True

        if mapping_file.exists():
            try:
                with open(mapping_file, "r", encoding="utf-8") as f:
                    classify_operation_type._mapping = json.load(f)
            except Exception:
                pass

    mapping = classify_operation_type._mapping
    prompt_lower = prompt.lower()

    # Strategy 1: Exact match
    if prompt in mapping:
        return mapping[prompt]

    # Strategy 2: Prefix/substring match
    for learned_prompt, operation in mapping.items():
        if learned_prompt in prompt:
            return operation
        if prompt in learned_prompt:
            return operation

    # Strategy 3: Heuristic fallback
    repair_keywords = ["repair", "restore", "recover", "rebuild", "patch", "stabilize", "prevent", "adjust", "correct", "normalize"]
    if any(kw in prompt_lower for kw in repair_keywords):
        return "repair"

    if any(kw in prompt_lower for kw in ["parse error", "malformed"]):
        return "repair"

    code_fix_keywords = [
        "schema", "validate", "validation", "tighten", "json",
        "config", "guard", "trailing comma", "optional fields",
        "missing fields", "type mismatch", "agent framework",
        "overview", "docs", "documentation", "official", "github"
    ]
    if any(kw in prompt_lower for kw in code_fix_keywords):
        return "code_fix"

    if any(kw in prompt_lower for kw in ["write code", "generate code", "create new", "implement new"]):
        return "code_generate"

    if any(kw in prompt_lower for kw in ["summarize", "summary", "tldr", "abstract", "shorten"]):
        return "summarize"

    if any(kw in prompt_lower for kw in ["edit", "modify", "change", "update", "refactor"]):
        return "edit"

    return "unknown"


# ============================================================================
# Data Loading
# ============================================================================

def load_experience_db(db_file: str = "memory/experience_db.jsonl") -> List[Dict]:
    """Load experience database"""
    db_path = Path(db_file)
    if not db_path.exists():
        print(f"[ERROR] {db_file} not found")
        return []

    records = []
    with open(db_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
                records.append(record)
            except json.JSONDecodeError:
                pass

    return records


# ============================================================================
# Verification
# ============================================================================

def verify_classification(records: List[Dict], sample_size: int = 25) -> Tuple[float, List[Dict]]:
    """Verify classification accuracy against ground truth"""

    if len(records) < sample_size:
        print(f"[WARNING] Only {len(records)} records available (need {sample_size})")
        sample_size = len(records)

    # Random sample
    sample = random.sample(records, sample_size)

    results = []
    correct = 0

    print("\n" + "=" * 100)
    print("OPERATION CLASSIFICATION VERIFICATION")
    print("=" * 100)
    print()

    for i, record in enumerate(sample, 1):
        task_payload = record.get("task_payload", {})
        prompt = task_payload.get("text", "")
        ground_truth = task_payload.get("operation", "unknown")

        predicted = classify_operation_type(prompt)
        is_correct = predicted == ground_truth

        if is_correct:
            correct += 1

        # Show results
        status = "[OK]" if is_correct else "[FAIL]"
        print(f"{status} #{i:2d}")
        print(f"     Prompt: {prompt[:60]}")
        print(f"     Ground Truth: {ground_truth:15s} | Predicted: {predicted:15s}")

        if not is_correct:
            # Show why it failed
            print(f"     Reason: Heuristic mismatch")

        print()

        results.append({
            "prompt": prompt,
            "ground_truth": ground_truth,
            "predicted": predicted,
            "correct": is_correct,
        })

    # Summary
    accuracy = (correct / sample_size) * 100
    print("=" * 100)
    print(f"RESULTS: {correct}/{sample_size} correct ({accuracy:.1f}%)")
    print("=" * 100)
    print()

    # Breakdown by operation type
    print("Accuracy by operation type:")
    print()

    operation_types = set(r["ground_truth"] for r in results)

    for op_type in sorted(operation_types):
        op_results = [r for r in results if r["ground_truth"] == op_type]
        op_correct = sum(1 for r in op_results if r["correct"])
        op_accuracy = (op_correct / len(op_results)) * 100

        print(f"  {op_type:15s}: {op_correct:2d}/{len(op_results):2d} correct ({op_accuracy:5.1f}%)")

    print()

    # Assessment
    print("=" * 100)
    if accuracy >= 80:
        print("[OK] Classification accuracy is GOOD (>=80%)")
        print("     Phase 2 foundation is solid. Proceed to Week 2 measurement.")
    elif accuracy >= 70:
        print("[CAUTION] Classification accuracy is ACCEPTABLE (70-80%)")
        print("     Consider refinement, but not critical for Week 2 measurement.")
    else:
        print("[FAIL] Classification accuracy is LOW (<70%)")
        print("     RECOMMEND: Fix classifier before proceeding to production.")
        print("     Options:")
        print("     1. Expand keyword lists for each operation type")
        print("     2. Use LLM-based classification instead of heuristics")
        print("     3. Manual mapping table for common prompts")

    print("=" * 100)
    print()

    return accuracy, results


# ============================================================================
# Detailed Failure Analysis
# ============================================================================

def analyze_failures(results: List[Dict]) -> None:
    """Analyze failed classifications"""
    failures = [r for r in results if not r["correct"]]

    if not failures:
        print("[OK] No failures to analyze")
        return

    print("\nFAILURE ANALYSIS")
    print("=" * 100)
    print()

    for i, failure in enumerate(failures, 1):
        print(f"Failure #{i}:")
        print(f"  Prompt: {failure['prompt']}")
        print(f"  Expected: {failure['ground_truth']}")
        print(f"  Got: {failure['predicted']}")
        print()

    print("RECOMMENDATION:")
    print()
    print("Add these keywords to the classifier:")
    print()

    # Group failures by ground truth type
    failures_by_type = {}
    for f in failures:
        gt = f["ground_truth"]
        if gt not in failures_by_type:
            failures_by_type[gt] = []
        failures_by_type[gt].append(f)

    for op_type, op_failures in sorted(failures_by_type.items()):
        print(f"{op_type}:")
        for f in op_failures:
            prompt_words = set(f["prompt"].lower().split())
            # Try to find distinctive words
            common_words = {"を", "せよ", "出力", "して", "の", "を"}
            distinctive = [w for w in prompt_words if w not in common_words and len(w) > 1]
            if distinctive:
                print(f"  Keywords: {', '.join(distinctive[:3])}")
        print()


# ============================================================================
# Main
# ============================================================================

def main():
    print("\n[OK] Loading experience_db.jsonl...")
    records = load_experience_db()

    if not records:
        print("[ERROR] No data to verify")
        return 1

    print(f"[OK] Loaded {len(records)} records")
    print()

    # Verify
    accuracy, results = verify_classification(records, sample_size=25)

    # Detailed analysis if failures exist
    analyze_failures(results)

    # Return code based on accuracy
    if accuracy < 70:
        return 1
    else:
        return 0


if __name__ == "__main__":
    sys.exit(main())
