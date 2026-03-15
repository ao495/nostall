from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import sys
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from analysis.driver.runtime_driver_v01 import BrowserAdapter, RuntimeDriverV01


class MockBrowserAdapter(BrowserAdapter):
    def __init__(self) -> None:
        self._present = {
            "#content": object(),
            "#save_button": object(),
            "#confirm_button": object(),
            "#label": object(),
            "#root": object(),
            "iframe, #editor, #settings_subtree": object(),
            ".dropdown-item, [role='option'], [data-flicker-target='true']": object(),
        }
        self._texts = {
            "#content": "loaded",
            "#save_button": "save",
            "#confirm_button": "confirm",
            "#label": "ready",
        }
        self._visible = {
            "#save_button": True,
            "#confirm_button": True,
            ".dropdown-item, [role='option'], [data-flicker-target='true']": True,
        }
        self._enabled = {
            "#save_button": True,
            "button[type='submit']": True,
            "#save_button, button[type='submit']": True,
        }
        self._snapshot_index: Dict[str, int] = {}

    def query(self, selector: str) -> Any:
        return self._present.get(selector)

    def inner_text(self, selector: str) -> str:
        return self._texts.get(selector, "ok")

    def is_visible(self, selector: str) -> bool:
        return self._visible.get(selector, True)

    def is_enabled(self, selector: str) -> bool:
        return self._enabled.get(selector, True)

    def eval_js(self, script: str) -> Any:
        if script == "document.readyState":
            return "complete"
        return True

    def subtree_snapshot(self, selector: str) -> Dict[str, Any]:
        idx = self._snapshot_index.get(selector, 0) + 1
        self._snapshot_index[selector] = idx
        # Stable snapshot by design for PoC.
        return {"selector": selector, "stable_hash": 1}


def load_json(path: str | Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def build_execution_summary(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_hint_type: Dict[str, Dict[str, Any]] = {}
    by_subtype: Dict[str, Dict[str, Any]] = {}
    by_law: Dict[str, Dict[str, Any]] = {}
    by_scenario: Dict[str, Dict[str, Any]] = {}
    by_scenario_and_subtype: Dict[str, Dict[str, Dict[str, Any]]] = {}
    by_scenario_and_law: Dict[str, Dict[str, Dict[str, Any]]] = {}
    failure_reasons: Dict[str, int] = {}
    success_count = 0
    failure_count = 0

    for record in records:
        scenario = str(record.get("scenario", ""))
        hint_type = str(record.get("hint", {}).get("hint_type", "unknown"))
        failure_type = str(record.get("hint", {}).get("trigger", {}).get("failure_type", "unknown"))
        law = str(record.get("hint", {}).get("trigger", {}).get("law", "unknown"))
        result = record.get("result", {}).get("result", {})
        is_success = bool(result.get("success"))
        reason = str(result.get("reason", "UNKNOWN"))

        by_hint_stats = by_hint_type.setdefault(
            hint_type,
            {"total": 0, "success": 0, "failure": 0, "success_rate": 0.0},
        )
        by_hint_stats["total"] += 1

        by_scenario_stats = by_scenario.setdefault(
            scenario,
            {"total": 0, "success": 0, "failure": 0, "success_rate": 0.0},
        )
        by_scenario_stats["total"] += 1

        by_subtype_stats = by_subtype.setdefault(
            failure_type,
            {"total": 0, "success": 0, "failure": 0, "success_rate": 0.0},
        )
        by_subtype_stats["total"] += 1

        by_law_stats = by_law.setdefault(
            law,
            {"total": 0, "success": 0, "failure": 0, "success_rate": 0.0},
        )
        by_law_stats["total"] += 1

        scenario_subtype_stats = by_scenario_and_subtype.setdefault(scenario, {}).setdefault(
            failure_type,
            {"total": 0, "success": 0, "failure": 0, "success_rate": 0.0},
        )
        scenario_subtype_stats["total"] += 1

        scenario_law_stats = by_scenario_and_law.setdefault(scenario, {}).setdefault(
            law,
            {"total": 0, "success": 0, "failure": 0, "success_rate": 0.0},
        )
        scenario_law_stats["total"] += 1

        if is_success:
            success_count += 1
            by_hint_stats["success"] += 1
            by_scenario_stats["success"] += 1
            by_subtype_stats["success"] += 1
            by_law_stats["success"] += 1
            scenario_subtype_stats["success"] += 1
            scenario_law_stats["success"] += 1
        else:
            failure_count += 1
            by_hint_stats["failure"] += 1
            by_scenario_stats["failure"] += 1
            by_subtype_stats["failure"] += 1
            by_law_stats["failure"] += 1
            scenario_subtype_stats["failure"] += 1
            scenario_law_stats["failure"] += 1
            failure_reasons[reason] = failure_reasons.get(reason, 0) + 1

    for stats in by_hint_type.values():
        total = int(stats["total"])
        stats["success_rate"] = round((stats["success"] / total), 3) if total else 0.0

    for stats in by_subtype.values():
        total = int(stats["total"])
        stats["success_rate"] = round((stats["success"] / total), 3) if total else 0.0

    for stats in by_law.values():
        total = int(stats["total"])
        stats["success_rate"] = round((stats["success"] / total), 3) if total else 0.0

    for stats in by_scenario.values():
        total = int(stats["total"])
        stats["success_rate"] = round((stats["success"] / total), 3) if total else 0.0

    for subtype_map in by_scenario_and_subtype.values():
        for stats in subtype_map.values():
            total = int(stats["total"])
            stats["success_rate"] = round((stats["success"] / total), 3) if total else 0.0

    for law_map in by_scenario_and_law.values():
        for stats in law_map.values():
            total = int(stats["total"])
            stats["success_rate"] = round((stats["success"] / total), 3) if total else 0.0

    success_rate = round((success_count / len(records)), 3) if records else 0.0

    return {
        "version": "runtime_execution_summary_v01",
        "total_hints": len(records),
        "success_count": success_count,
        "failure_count": failure_count,
        "success_rate": success_rate,
        "by_hint_type": dict(sorted(by_hint_type.items())),
        "by_subtype": dict(sorted(by_subtype.items())),
        "by_law": dict(sorted(by_law.items())),
        "failure_reasons": dict(sorted(failure_reasons.items())),
        "by_scenario": dict(sorted(by_scenario.items())),
        "by_scenario_and_subtype": dict(sorted(by_scenario_and_subtype.items())),
        "by_scenario_and_law": dict(sorted(by_scenario_and_law.items())),
    }


def build_perturbed_result(hint: Dict[str, Any], reason: str = "TIMEOUT") -> Dict[str, Any]:
    return {
        "version": "runtime_execution_log_v01",
        "hint_type": hint.get("hint_type"),
        "trigger": hint.get("trigger", {}),
        "result": {
            "success": False,
            "reason": reason,
            "attempts": 1,
            "time_ms": 0,
            "logs": [
                {
                    "timestamp": "1970-01-01T00:00:00Z",
                    "event": "perturbation_injected",
                    "details": {
                        "law": (hint.get("trigger", {}) or {}).get("law"),
                        "reason": reason,
                    },
                }
            ],
        },
    }


def apply_policy_jitter(hint: Dict[str, Any], jitter_ms: int, rng: random.Random) -> Dict[str, Any]:
    if jitter_ms <= 0:
        return hint

    mutated = json.loads(json.dumps(hint))
    policy = dict(mutated.get("policy", {}))
    timeout_ms = int(policy.get("timeout_ms", 0))
    interval_ms = int(policy.get("interval_ms", 0))
    timeout_delta = rng.randint(-jitter_ms, jitter_ms)
    interval_delta = rng.randint(-jitter_ms, jitter_ms)
    policy["timeout_ms"] = max(1, timeout_ms + timeout_delta)
    policy["interval_ms"] = max(1, interval_ms + interval_delta)
    mutated["policy"] = policy
    return mutated


def run_execution_phase(
    runtime_hints_payload: Dict[str, Any],
    perturb_law: str | None = None,
    perturb_fail_count: int = 0,
    shuffle_hints: bool = False,
    policy_jitter_ms: int = 0,
) -> Dict[str, Any]:
    driver = RuntimeDriverV01(MockBrowserAdapter())
    records: List[Dict[str, Any]] = []
    remaining_perturb_failures = max(0, int(perturb_fail_count))
    rng = random.Random(0)

    for scenario_item in runtime_hints_payload.get("scenario_to_runtime_hints", []):
        scenario = str(scenario_item.get("scenario", ""))
        hints = list(scenario_item.get("runtime_repair_hints", []))
        if shuffle_hints:
            rng.shuffle(hints)
        for index, hint in enumerate(hints):
            effective_hint = apply_policy_jitter(hint, policy_jitter_ms, rng)
            hint_law = str((effective_hint.get("trigger", {}) or {}).get("law", ""))
            if perturb_law and remaining_perturb_failures > 0 and hint_law == perturb_law:
                result = build_perturbed_result(effective_hint)
                remaining_perturb_failures -= 1
            else:
                result = driver.execute_runtime_hint(effective_hint)
            records.append(
                {
                    "hint_id": f"{scenario}/{hint.get('action', 'unknown')}/{index}",
                    "scenario": scenario,
                    "hint": effective_hint,
                    "result": result,
                }
            )

    return {
        "version": "runtime_execution_phase_v01",
        "records": records,
        "summary": build_execution_summary(records),
    }


def write_outputs(payload: Dict[str, Any], output_dir: Path) -> Dict[str, str]:
    logs_dir = output_dir / "runtime_execution_logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    for record in payload["records"]:
        hint_id = str(record["hint_id"]).replace("/", "__")
        path = logs_dir / f"{hint_id}.json"
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    summary_path = output_dir / "execution_summary.json"
    summary_path.write_text(json.dumps(payload["summary"], ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "logs_dir": str(logs_dir),
        "summary_json": str(summary_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run runtime execution phase PoC with a mock browser adapter.")
    parser.add_argument("--runtime-hints-json", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--perturb-law", default=None)
    parser.add_argument("--perturb-fail-count", type=int, default=0)
    parser.add_argument("--shuffle-hints", action="store_true")
    parser.add_argument("--policy-jitter-ms", type=int, default=0)
    args = parser.parse_args()

    runtime_hints_payload = load_json(args.runtime_hints_json)
    payload = run_execution_phase(
        runtime_hints_payload,
        perturb_law=args.perturb_law,
        perturb_fail_count=args.perturb_fail_count,
        shuffle_hints=args.shuffle_hints,
        policy_jitter_ms=args.policy_jitter_ms,
    )
    outputs = write_outputs(payload, Path(args.output_dir))

    print(f"runtime_execution_logs_dir={outputs['logs_dir']}")
    print(f"execution_summary_json={outputs['summary_json']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
