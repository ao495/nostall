from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.zero_inference import (  # noqa: E402
    PlaywrightExecutorV01,
    append_ui_map_mini_v01,
    build_ui_map_from_state_v01,
    extract_ui_map_mini_structure_features_v03,
    plan_ui_actions_v01,
    query_ui_map_mini_v01,
)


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


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run UI planning v21 with Playwright")
    parser.add_argument("--url", required=True, help="Target URL")
    parser.add_argument("--goal", required=True, help="Goal text")
    parser.add_argument("--output-json", required=True, help="Output json path")
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")
    parser.add_argument("--max-steps", type=int, default=8, help="Max planning steps")
    parser.add_argument("--max-retries", type=int, default=2, help="Max retries per step")
    parser.add_argument(
        "--v21-defaults-json",
        default="no_stall/reasoning/config/v21_physics_defaults.json",
        help="Path to v21 physics defaults json",
    )
    parser.add_argument("--no-parallel", action="store_true", help="Disable parallel scoring")
    parser.add_argument("--strict", action="store_true", help="Strict ui_map validation")
    parser.add_argument("--max-nodes", type=int, default=500, help="Max DOM nodes captured per snapshot")
    parser.add_argument("--timeout-ms", type=int, default=5000, help="Playwright timeout in milliseconds")
    parser.add_argument(
        "--goal-alignment-threshold",
        type=float,
        default=0.15,
        help="Warn if initial DOM semantic alignment to goal falls below this value",
    )
    parser.add_argument(
        "--ui-map-mini-dir",
        default="",
        help="Optional directory for UI-Map Mini cache (store/query)",
    )
    parser.add_argument(
        "--ui-map-mini-top-k",
        type=int,
        default=5,
        help="Top-K matches for UI-Map Mini query",
    )
    parser.add_argument(
        "--ui-map-mini-store",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Store initial ui_map into UI-Map Mini cache",
    )
    parser.add_argument(
        "--ui-map-mini-query",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Query similar ui_map entries from UI-Map Mini cache",
    )
    parser.add_argument(
        "--ui-map-mini-bias-log-jsonl",
        default="",
        help="Optional JSONL path for per-action UI-Map Mini bias logs",
    )
    parser.add_argument(
        "--ui-map-mini-outcome-log-jsonl",
        default="",
        help="Optional JSONL path for per-run UI-Map Mini outcome logs",
    )
    parser.add_argument(
        "--action-mini",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable Action Mini score adjustment",
    )
    parser.add_argument(
        "--retry-mini",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable Retry Mini same-action retry",
    )
    parser.add_argument(
        "--wait-mini",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable Wait Mini short readiness wait",
    )
    return parser.parse_args()


def _append_jsonl(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def main() -> int:
    args = _parse_args()
    out_path = Path(args.output_json)
    defaults_path: Optional[Path] = Path(args.v21_defaults_json) if args.v21_defaults_json else None
    session_id = uuid.uuid4().hex

    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        raise SystemExit(
            "playwright が利用できません。`pip install playwright` と "
            "`playwright install` を実行してください。"
            f" detail={exc}"
        )

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=bool(args.headless))
        context = browser.new_context()
        page = context.new_page()
        page.goto(args.url, wait_until="domcontentloaded")

        executor = PlaywrightExecutorV01(
            page=page,
            max_nodes=max(50, int(args.max_nodes)),
            timeout_ms=max(1000, int(args.timeout_ms)),
        )
        initial_state = executor.capture_ui_state()
        preflight = _goal_page_alignment(initial_state, args.goal)
        threshold = float(args.goal_alignment_threshold)
        preflight["threshold"] = round(threshold, 6)
        preflight["is_mismatch"] = bool(preflight["alignment"] < threshold)
        if preflight["is_mismatch"]:
            print(
                f"[goal-check] warning: goal/page alignment is low "
                f"({preflight['alignment']:.4f} < {threshold:.4f})"
            )
            print(
                "[goal-check] hint: goal文をページ内容に合わせるか、"
                "検証用の設定ページを使ってください。"
            )

        ui_map_mini_meta = {"enabled": False, "error": "", "store": {}, "query": {}}
        ui_map_mini_meta["session_id"] = session_id
        ui_map_mini_meta["action_mini_enabled"] = bool(args.action_mini)
        ui_map_mini_meta["discovery_mini_enabled"] = True
        ui_map_mini_meta["retry_mini_enabled"] = bool(args.retry_mini)
        ui_map_mini_meta["wait_mini_enabled"] = bool(args.wait_mini)
        if str(args.ui_map_mini_dir).strip():
            ui_map_mini_meta["enabled"] = True
            try:
                ui_map = build_ui_map_from_state_v01(initial_state, goal=args.goal, strict=False)
                if bool(args.ui_map_mini_store):
                    ui_map_mini_meta["store"] = append_ui_map_mini_v01(
                        ui_map=ui_map,
                        goal=args.goal,
                        out_dir=Path(args.ui_map_mini_dir),
                    )
                if bool(args.ui_map_mini_query):
                    ui_map_mini_meta["query"] = query_ui_map_mini_v01(
                        out_dir=Path(args.ui_map_mini_dir),
                        goal=args.goal,
                        current_ui_map=ui_map,
                        top_k=max(1, int(args.ui_map_mini_top_k)),
                    )
                ui_map_mini_meta["ui_map_snap_id"] = str(ui_map.get("snap_id", ""))
                ui_map_mini_meta["structure_features"] = extract_ui_map_mini_structure_features_v03(
                    ui_map,
                    goal=args.goal,
                )
            except Exception as exc:
                ui_map_mini_meta["error"] = str(exc)
        if str(args.ui_map_mini_bias_log_jsonl).strip():
            ui_map_mini_meta["bias_log_jsonl"] = str(Path(args.ui_map_mini_bias_log_jsonl))
        elif str(args.ui_map_mini_dir).strip():
            ui_map_mini_meta["bias_log_jsonl"] = str(Path(args.ui_map_mini_dir) / "ui_map_mini_bias_log.jsonl")
        if str(args.ui_map_mini_outcome_log_jsonl).strip():
            ui_map_mini_meta["outcome_log_jsonl"] = str(Path(args.ui_map_mini_outcome_log_jsonl))
        elif str(args.ui_map_mini_dir).strip():
            ui_map_mini_meta["outcome_log_jsonl"] = str(Path(args.ui_map_mini_dir) / "ui_map_mini_outcome_log.jsonl")
        if str(args.ui_map_mini_dir).strip():
            ui_map_mini_meta["action_mini_log_jsonl"] = str(Path(args.ui_map_mini_dir) / "action_mini_bias_log.jsonl")
            ui_map_mini_meta["discovery_mini_log_jsonl"] = str(Path(args.ui_map_mini_dir) / "discovery_mini_log.jsonl")
            ui_map_mini_meta["retry_mini_log_jsonl"] = str(Path(args.ui_map_mini_dir) / "retry_mini_log.jsonl")
            ui_map_mini_meta["wait_mini_log_jsonl"] = str(Path(args.ui_map_mini_dir) / "wait_mini_log.jsonl")
        initial_state["ui_map_mini"] = ui_map_mini_meta

        result = plan_ui_actions_v01(
            initial_state=initial_state,
            goal=args.goal,
            max_steps=max(1, int(args.max_steps)),
            max_retries_per_step=max(0, int(args.max_retries)),
            parallel=not args.no_parallel,
            strict=args.strict,
            v21_defaults_path=defaults_path,
            execute_action_fn=executor.execute_action,
            observe_next_state_fn=executor.create_observer(),
        )
        result["preflight_goal_alignment"] = preflight
        result["ui_map_mini"] = ui_map_mini_meta
        result["session_id"] = session_id

        browser.close()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    state = result.get("plan_state", {})
    outcome_log_path = str(ui_map_mini_meta.get("outcome_log_jsonl", "")).strip()
    if outcome_log_path:
        success_flag = bool(state.get("status", "") == "success")
        _append_jsonl(
            Path(outcome_log_path),
            {
                "session_id": session_id,
                "goal": args.goal,
                "url": args.url,
                "output_json": str(out_path),
                "status": str(state.get("status", "")),
                "step_count": int(state.get("step_count", 0)),
                "last_success_mode": str(state.get("last_success_mode", "")),
                "success_flag": success_flag,
                "ui_map_enabled": bool(ui_map_mini_meta.get("enabled", False)),
                "ui_map_query_match_count": len((ui_map_mini_meta.get("query") or {}).get("matches", []) or []),
            },
        )
    print(f"plan_output={out_path}")
    print(f"status={state.get('status', '')}")
    print(f"step_count={state.get('step_count', 0)}")
    print(f"last_success_mode={state.get('last_success_mode', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
