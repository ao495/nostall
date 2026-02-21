"""Command line entry point for no_stall_ai."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from . import (
    LoopDetector,
    NoStallRouter,
    StateLogger,
    StateScorer,
    SwitchPolicy,
    TokenUsageMonitor,
)
from .licensing import LicenseManager


def _build_router(
    log_path: Path | None,
    score_floor: float,
    similarity: float,
    encryption_key: bytes | None,
) -> NoStallRouter:
    base_template = "Reiterating the same answer about {prompt}."

    def base_call(prompt: str) -> str:
        return base_template.format(prompt=prompt)

    logger = StateLogger(log_path, encryption_key=encryption_key) if log_path else None

    router = NoStallRouter(
        base_call,
        scorer=StateScorer(),
        loop_detector=LoopDetector(similarity_threshold=similarity, max_repeats=2),
        switch_policy=SwitchPolicy(score_floor=score_floor),
        logger=logger,
    )
    return router


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Detect stalled AI responses and route automatically.")
    parser.add_argument("--prompt", help="Prompt passed to the dummy AI.")
    parser.add_argument("--log", help="Optional encrypted log path.")
    parser.add_argument("--score-floor", type=float, default=0.6, help="Score floor before switching routes (0-1).")
    parser.add_argument("--similarity", type=float, default=0.9, help="Loop similarity threshold (0-1).")
    parser.add_argument("--token-limit", type=int, default=4000, help="Token budget for usage monitor.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output instead of text.")
    parser.add_argument("--license", default="license.json", help="Path to the license file.")
    return parser.parse_args(argv)


def _resolve_prompt(args: argparse.Namespace) -> str:
    if args.prompt:
        return args.prompt
    data = sys.stdin.read().strip()
    if data:
        return data
    raise SystemExit("Prompt not provided via --prompt or stdin")


def _emit_result(record: Any, usage_ratio: float, args: argparse.Namespace) -> None:
    payload: Mapping[str, Any] = {
        "route": record.route,
        "score": record.score,
        "looping": record.looping,
        "response": record.response,
        "token_usage_ratio": usage_ratio,
    }
    if record.branch_prompt is not None:
        payload["branch_prompt"] = record.branch_prompt
    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
        return

    print("Token usage ratio:", f"{usage_ratio:.3f}")
    if record.branch_prompt:
        print("Branch prompt:\n" + record.branch_prompt)
    print("Response:\n" + record.response)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    prompt = _resolve_prompt(args)
    log_path = Path(args.log) if args.log else Path("nostall_log.enc")

    license_manager = LicenseManager(Path(args.license))
    router = _build_router(log_path, args.score_floor, args.similarity, license_manager.encryption_key)

    metadata = {"timestamp": datetime.utcnow().isoformat(), "prompt": prompt}
    record = router.run(prompt, metadata=metadata)

    monitor = TokenUsageMonitor(limit=args.token_limit)
    monitor.add_text(record.response)

    _emit_result(record, monitor.usage_ratio, args)
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI guard
    raise SystemExit(main())
