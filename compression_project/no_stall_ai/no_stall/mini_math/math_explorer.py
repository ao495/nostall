"""Mini Math Explorer - Week3 Step1 minimal executable version."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List


def load_sequence(seq_str: str) -> List[int]:
    return [int(x.strip()) for x in seq_str.split(",") if x.strip()]


def is_monotonic(seq: List[int]) -> str:
    if len(seq) < 2:
        return "none"
    inc = all(seq[i] <= seq[i + 1] for i in range(len(seq) - 1))
    dec = all(seq[i] >= seq[i + 1] for i in range(len(seq) - 1))
    if inc:
        return "increasing"
    if dec:
        return "decreasing"
    return "none"


def detect_mod_pattern(seq: List[int], mod: int = 2) -> bool:
    if not seq:
        return False
    return len({x % mod for x in seq}) == 1


def detect_growth(seq: List[int]) -> str:
    if len(seq) < 3:
        return "irregular"
    diffs = [seq[i + 1] - seq[i] for i in range(len(seq) - 1)]
    if all(d == diffs[0] for d in diffs):
        return "linear"
    second_diffs = [diffs[i + 1] - diffs[i] for i in range(len(diffs) - 1)]
    if second_diffs and all(d == second_diffs[0] for d in second_diffs):
        return "quadratic"
    if all(seq[i + 1] > seq[i] * 1.5 for i in range(len(seq) - 1) if seq[i] != 0):
        return "exponential"
    return "irregular"


def halt_like(seq: List[int]) -> bool:
    if len(seq) != len(set(seq)):
        return True
    return is_monotonic(seq) != "none"


def explore_sequence(seq: List[int]) -> Dict[str, object]:
    mono = is_monotonic(seq)
    growth = detect_growth(seq)
    mod2 = detect_mod_pattern(seq, mod=2)
    h_like = halt_like(seq)
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sequence": seq,
        "length": len(seq),
        "monotonicity": mono,
        "growth_pattern": growth,
        "mod2_pattern": mod2,
        "halt_like": h_like,
        "exploration_depth": len(seq),
        "notes": "Mini/LLM analysis can be inserted here later.",
    }


def append_jsonl(path: Path, record: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Mini Math Explorer (Week3 Step1)")
    parser.add_argument("--sequence", required=True, help="Comma-separated sequence, e.g. '1,4,7,10'")
    parser.add_argument("--out", default="no_stall/mini_math/mini_math_results.jsonl", help="JSONL output file")
    args = parser.parse_args()

    seq = load_sequence(args.sequence)
    result = explore_sequence(seq)
    out_path = Path(args.out)
    append_jsonl(out_path, result)

    print("=== Mini Math Explorer ===")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"appended_to={out_path}")


if __name__ == "__main__":
    main()
