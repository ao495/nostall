import json
from collections import defaultdict
from pathlib import Path

LOG_PATH = Path("xp_log.jsonl")


def main() -> None:
    per_mini: dict[str, float] = defaultdict(float)
    per_problem: dict[str, float] = defaultdict(float)

    if not LOG_PATH.exists():
        print("No XP log yet.")
        return

    for line in LOG_PATH.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        record = json.loads(line)
        per_mini[record["mini_id"]] += record["xp_delta"]
        per_problem[record["problem_id"]] += record["xp_delta"]

    print("=== XP by Mini ===")
    for mini_id, total in sorted(per_mini.items(), key=lambda item: -item[1]):
        print(f"{mini_id}: {total:.3f}")

    print("\n=== XP by Problem ===")
    for problem_id, total in sorted(per_problem.items(), key=lambda item: -item[1]):
        print(f"{problem_id}: {total:.3f}")


if __name__ == "__main__":
    main()
