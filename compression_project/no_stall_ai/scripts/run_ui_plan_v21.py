from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.zero_inference import plan_ui_actions_v01  # noqa: E402


def _tokenize(text: str) -> list[str]:
    return [x for x in re.split(r"[^a-zA-Z0-9\u3040-\u30FF\u4E00-\u9FFF]+", str(text).lower()) if x]


def _goal_page_alignment(state: dict, goal: str) -> dict:
    goal_tokens = set(_tokenize(goal))
    if not goal_tokens:
        return {"alignment": 0.0, "overlap": [], "goal_tokens": [], "page_tokens_sample": []}
    elements = state.get("elements", []) if isinstance(state, dict) else []
    page_bag: list[str] = []
    for e in elements[:800]:
        if not isinstance(e, dict):
            continue
        texts = [
            e.get("text", ""),
            e.get("aria_label", ""),
            e.get("title", ""),
            (e.get("semantic_labels") or {}).get("aria_label", ""),
            (e.get("semantic_labels") or {}).get("title", ""),
            (e.get("semantic_labels") or {}).get("placeholder", ""),
            (e.get("hierarchy") or {}).get("parent_text", ""),
        ]
        for t in texts:
            page_bag.extend(_tokenize(t))
    page_tokens = set(page_bag)
    overlap = sorted(goal_tokens.intersection(page_tokens))
    alignment = len(overlap) / max(1, len(goal_tokens))
    return {
        "alignment": round(alignment, 6),
        "overlap": overlap,
        "goal_tokens": sorted(goal_tokens),
        "page_tokens_sample": sorted(list(page_tokens))[:80],
    }


def _load_json(path: Path) -> Dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must be a JSON object")
    return payload


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run UI multi-step plan loop v0.1")
    parser.add_argument("--input-state-json", required=True, help="Input state json path")
    parser.add_argument("--goal", required=True, help="Goal text")
    parser.add_argument("--output-json", required=True, help="Output result json path")
    parser.add_argument("--max-steps", type=int, default=8, help="Max planning steps")
    parser.add_argument("--max-retries", type=int, default=2, help="Max retries per step")
    parser.add_argument("--no-parallel", action="store_true", help="Disable parallel scoring in v21")
    parser.add_argument("--strict", action="store_true", help="Strict ui_map validation mode")
    parser.add_argument(
        "--v21-defaults-json",
        default="no_stall/reasoning/config/v21_physics_defaults.json",
        help="Path to v21 physics defaults json",
    )
    parser.add_argument(
        "--goal-alignment-threshold",
        type=float,
        default=0.15,
        help="Warn if initial state semantic alignment to goal falls below this value",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    in_path = Path(args.input_state_json)
    out_path = Path(args.output_json)
    defaults_path: Optional[Path] = Path(args.v21_defaults_json) if args.v21_defaults_json else None

    state = _load_json(in_path)
    preflight = _goal_page_alignment(state, args.goal)
    threshold = float(args.goal_alignment_threshold)
    preflight["threshold"] = round(threshold, 6)
    preflight["is_mismatch"] = bool(preflight["alignment"] < threshold)
    if preflight["is_mismatch"]:
        print(
            f"[goal-check] warning: goal/state alignment is low "
            f"({preflight['alignment']:.4f} < {threshold:.4f})"
        )

    result = plan_ui_actions_v01(
        initial_state=state,
        goal=args.goal,
        max_steps=max(1, int(args.max_steps)),
        max_retries_per_step=max(0, int(args.max_retries)),
        parallel=not args.no_parallel,
        strict=args.strict,
        v21_defaults_path=defaults_path,
    )
    result["preflight_goal_alignment"] = preflight

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    plan_state = result.get("plan_state", {})
    print(f"plan_output={out_path}")
    print(f"status={plan_state.get('status', '')}")
    print(f"step_count={plan_state.get('step_count', 0)}")
    print(f"last_success_mode={plan_state.get('last_success_mode', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
