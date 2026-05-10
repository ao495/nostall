#!/usr/bin/env python3
"""
build_operation_mapping.py - experience_db.jsonl から operation mapping テーブルを生成

experience_db.jsonl に既に記録されている prompt → operation のペアから
辞書を構築して operation_mapping.json として保存します。

新規 prompt はこの mapping から学習された prefix match で分類されます。
"""

import json
import sys
from pathlib import Path
from typing import Dict, Tuple
from collections import Counter


# ============================================================================
# Mapping Builder
# ============================================================================

def build_mapping(db_file: str = "memory/experience_db.jsonl") -> Tuple[Dict[str, str], Dict]:
    """Build operation mapping from experience_db.jsonl"""
    db_path = Path(db_file)
    if not db_path.exists():
        print(f"[ERROR] {db_file} not found")
        return {}, {}

    mapping = {}
    stats = {
        "total_records": 0,
        "mapped_records": 0,
        "operation_counts": Counter(),
        "duplicate_prompts": 0,
    }

    print(f"[OK] Loading {db_file}...")

    with open(db_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            try:
                record = json.loads(line)
                stats["total_records"] += 1

                task_payload = record.get("task_payload", {})
                prompt = task_payload.get("text", "").strip()
                operation = task_payload.get("operation", "unknown")

                if not prompt:
                    continue

                # Track stats
                stats["operation_counts"][operation] += 1
                stats["mapped_records"] += 1

                # Store mapping (first occurrence wins in case of duplicates)
                if prompt not in mapping:
                    mapping[prompt] = operation
                else:
                    # Check for conflicts
                    if mapping[prompt] != operation:
                        stats["duplicate_prompts"] += 1
                        # Log conflict
                        print(f"[WARNING] Conflict: '{prompt[:50]}...'")
                        print(f"  First: {mapping[prompt]}, Duplicate: {operation}")

            except json.JSONDecodeError:
                pass

    return mapping, stats


# ============================================================================
# Save & Report
# ============================================================================

def save_mapping(mapping: Dict[str, str], output_file: str = "operation_mapping.json") -> None:
    """Save mapping to JSON file"""
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=2)

    print(f"[OK] Mapping saved to {output_file}")


def report_stats(mapping: Dict[str, str], stats: Dict) -> None:
    """Print mapping statistics"""
    print("\n" + "=" * 80)
    print("OPERATION MAPPING STATISTICS")
    print("=" * 80)
    print()

    print(f"Total records processed: {stats['total_records']}")
    print(f"Successfully mapped: {stats['mapped_records']}")
    print(f"Unique prompts: {len(mapping)}")
    print(f"Duplicate/conflict prompts: {stats['duplicate_prompts']}")
    print()

    print("Distribution by operation:")
    print()
    for op, count in sorted(stats["operation_counts"].items(), key=lambda x: -x[1]):
        pct = (count / stats["mapped_records"]) * 100 if stats["mapped_records"] > 0 else 0
        print(f"  {op:15s}: {count:4d} ({pct:5.1f}%)")

    print()
    print("=" * 80)


# ============================================================================
# Main
# ============================================================================

def main():
    print()
    mapping, stats = build_mapping()

    if not mapping:
        print("[ERROR] No mapping generated")
        return 1

    report_stats(mapping, stats)

    save_mapping(mapping)

    print()
    print("[OK] Operation mapping successfully built")
    print(f"    Use in classify_operation_type() for high-accuracy classification")
    print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
