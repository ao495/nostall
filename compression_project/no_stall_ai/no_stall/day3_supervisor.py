"""Day 3 supervisor that schedules Day-2 loops and integrates with Driver OS."""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from driver_pipeline import build_cursor_driver_template, run_driver_pipeline

from no_stall.adaptive_syncfield import AdaptiveSyncField
from no_stall.day2_mini_loop import (
    Day2LoopResult,
    LAW_HISTORY_PATH,
    SYNCFIELD_PATH,
    SyncFieldState,
    run_day2_loop,
)
from no_stall.day5_config import load_day5_config
from no_stall.day5_runtime import get_status, update_status
from no_stall.law_cluster import LawClusterService
from no_stall.phase_scheduler import PhaseScheduler
from no_stall.predictive_drift import DriftPredictor
from mini_core.persona_mixer.integration import get_latest_persona_blend
from no_stall.learning.config import LEARNING_STATE_PATH
from no_stall.learning.persona_learning import (
    apply_persona_learning,
    build_delta_stats,
    evaluate_stats,
)

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="[day3-supervisor] %(message)s")

STATE_PATH = Path(__file__).resolve().parent / "day3_supervisor.json"
QUARANTINE_PATH = Path(__file__).resolve().parent / "day2_law_history_quarantine.json"

SOFT_THRESHOLD = 0.25
HARD_THRESHOLD = 0.4


def _load_learning_state() -> Dict[str, Any]:
    if not LEARNING_STATE_PATH.exists():
        return {}
    try:
        return json.loads(LEARNING_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_learning_state(state: Dict[str, Any]) -> None:
    LEARNING_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEARNING_STATE_PATH.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")


def _persona_weights_from_state() -> Dict[str, float]:
    state = _load_learning_state()
    tuning = state.get("persona_tuning") or {}
    weights = tuning.get("weights") or {}
    normalized: Dict[str, float] = {}
    total = 0.0
    for name, value in weights.items():
        try:
            score = float(value)
        except Exception:
            continue
        if score <= 0:
            continue
        normalized[name] = score
        total += score
    if total <= 0:
        return {}
    return {name: score / total for name, score in normalized.items()}


def _set_persona_weights(weights: Dict[str, float]) -> None:
    state = _load_learning_state()
    tuning = state.setdefault("persona_tuning", {})
    tuning["weights"] = weights
    _save_learning_state(state)


class DriftState:
    def __init__(self, state: Dict[str, Any]) -> None:
        self.state = state

    def drift_level(self, drift_value: float) -> str:
        if drift_value >= HARD_THRESHOLD:
            return "safe"
        if drift_value >= SOFT_THRESHOLD:
            return "damp"
        return "rollback"


class Day3Supervisor:
    def __init__(
        self,
        interval: int = 600,
        max_history: int = 64,
        rollback_threshold: float = 0.05,
        damping_factor: float = 0.5,
    ) -> None:
        self.interval = interval
        self.max_history = max_history
        self.rollback_threshold = rollback_threshold
        self.damping_factor = damping_factor
        self.state = self._load_state()
        config = load_day5_config()
        self.predictor = DriftPredictor(config.get("drift", {}))
        self.cluster_service = LawClusterService(config.get("clusters"))
        ps_cfg = config.get("phase_scheduler", {})
        self.phase_scheduler = PhaseScheduler(ps_cfg)
        self.phase_policy = self.phase_scheduler.run(
            {"drift": 0.0, "sigma": 0.5, "law_density": 0.0}
        )
        self.auto_tune_enabled = ps_cfg.get("auto_tune_enabled", False)
        self.auto_tune_every = ps_cfg.get("auto_tune_every", 0)
        self.phase_log_path = Path(ps_cfg.get("log_path", "logs/phase_transition_log.ndjson"))
        self.cycle = 0
        self.sync_target = AdaptiveSyncField(
            SyncFieldState(
                SYNCFIELD_PATH,
                {
                    "stability": 0.5,
                    "latency_score": 0.5,
                    "coherence": 0.5,
                    "error_rate": 0.0,
                    "sync_sigma": 0.0,
                },
            )
        )
        self._prev_phase: Optional[str] = None
        self._prev_drift: Optional[float] = None
        self._prev_centroid_phase: Optional[float] = None

    def _load_state(self) -> Dict[str, Any]:
        if STATE_PATH.exists():
            try:
                return json.loads(STATE_PATH.read_text(encoding="utf-8"))
            except Exception:
                logger.warning("Resetting Day3 state due to parse failure.")
        return {"cycles": [], "last_sync": None, "last_good_sync": None, "paused": False, "commands": []}

    def _persist(self) -> None:
        STATE_PATH.write_text(json.dumps(self.state, indent=2, ensure_ascii=False), encoding="utf-8")

    def _record_event(self, event: Dict[str, Any]) -> None:
        self.state["cycles"].append(event)
        if len(self.state["cycles"]) > self.max_history:
            self.state["cycles"] = self.state["cycles"][-self.max_history :]
        self.state["last_sync"] = event["sync_metrics"]
        if not event.get("rolled_back"):
            self.state["last_good_sync"] = event["sync_metrics"]
        self._persist()

    def _remove_law_entry(self, law_id: str) -> None:
        if not LAW_HISTORY_PATH.exists():
            return
        history = json.loads(LAW_HISTORY_PATH.read_text(encoding="utf-8"))
        remaining = [entry for entry in history if entry["law_id"] != law_id]
        quarantined = [entry for entry in history if entry["law_id"] == law_id]
        if quarantined:
            LAW_HISTORY_PATH.write_text(json.dumps(remaining, indent=2, ensure_ascii=False), encoding="utf-8")
            archive = (
                json.loads(QUARANTINE_PATH.read_text(encoding="utf-8"))
                if QUARANTINE_PATH.exists()
                else []
            )
            archive.extend(quarantined)
            QUARANTINE_PATH.write_text(json.dumps(archive, indent=2, ensure_ascii=False), encoding="utf-8")

    def _restore_sync_metrics(self) -> Dict[str, float]:
        fallback = {"stability": 0.5, "latency_score": 0.5, "coherence": 0.5, "error_rate": 0.0, "sync_sigma": 0.0}
        target = self.state.get("last_good_sync") or fallback
        SYNCFIELD_PATH.write_text(json.dumps(target, indent=2), encoding="utf-8")
        return target

    def _compute_damping(self, drift: float) -> float:
        if drift >= 0.0:
            return 1.0
        multiplier = 1.0 + (drift / self.rollback_threshold) * self.damping_factor
        return max(0.1, min(1.0, multiplier))

    def _monitor_drift(self, event: Dict[str, Any]) -> None:
        drift = event["stability_drift"]
        if drift < -self.rollback_threshold:
            event["rolled_back"] = True
            event["damping_multiplier"] = self._compute_damping(drift)
            self._remove_law_entry(event["law_id"])
            restored = self._restore_sync_metrics()
            event["sync_metrics"] = restored
            logger.warning(
                "Drift %.3f below threshold %.3f; rolled back %s",
                drift,
                -self.rollback_threshold,
                event["law_id"],
            )
        else:
            event["rolled_back"] = False
            event["damping_multiplier"] = 1.0

    def _append_phase_log(self, event: Dict[str, Any]) -> None:
        if not self.phase_log_path:
            return
        try:
            self.phase_log_path.parent.mkdir(parents=True, exist_ok=True)
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "phase": event.get("phase"),
                "drift": event.get("stability_drift"),
                "sigma": event.get("sync_metrics", {}).get("sync_sigma"),
                "law_density": event.get("law_density"),
                "lr_scale": event.get("lr_scale"),
                "scaled_lr": event.get("scaled_lr"),
                "rollback_strength": event.get("rollback_strength"),
                "weighting": event.get("phase_weighting"),
                "risk_band": event.get("risk_band"),
            }
            persona_blend = get_latest_persona_blend()
            if persona_blend:
                entry["persona"] = persona_blend.persona
                entry["persona_description"] = persona_blend.description
                entry["persona_contributions"] = persona_blend.contributions
            if event.get("persona_bias"):
                entry["persona_bias"] = event["persona_bias"]
            if event.get("persona_phase_scores"):
                entry["persona_phase_scores"] = event["persona_phase_scores"]
            if event.get("persona_weights"):
                entry["persona_weights"] = event["persona_weights"]
            if event.get("evaluation_label"):
                entry["evaluation_label"] = event["evaluation_label"]
                entry["evaluation_detail"] = event.get("evaluation_detail")
            with self.phase_log_path.open("a", encoding="utf-8") as fd:
                fd.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as exc:
            logger.warning("[PhaseLog] failed to append: %s", exc)

    def _maybe_auto_tune(self) -> None:
        if not self.auto_tune_enabled or self.auto_tune_every <= 0:
            return
        if self.cycle == 0 or self.cycle % self.auto_tune_every != 0:
            return
        try:
            from tools.phase_boundary_analyzer import analyze_phase_boundaries

            result = analyze_phase_boundaries(self.phase_log_path)
            suggested = result.get("suggested_thresholds", {})
            if suggested:
                thresholds = self.config["phase_scheduler"].setdefault("thresholds", {})
                thresholds.update(suggested)
                self.phase_scheduler.reload(self.config["phase_scheduler"])
                logger.info("[Self-Tune] Applied thresholds %s", suggested)
        except Exception as exc:
            logger.warning("[Self-Tune] tuning failed: %s", exc)
    def _compute_law_density(self, summary: Dict[str, Any]) -> float:
        clusters = summary.get("clusters", [])
        if not clusters:
            return 0.0
        avg_size = sum(cluster.get("size", 0) for cluster in clusters) / len(clusters)
        return min(1.0, avg_size / 10.0)

    def run_cycle(self) -> Dict[str, Any]:
        loop_result: Day2LoopResult = run_day2_loop(self.phase_policy)
        driver_report = run_driver_pipeline(build_cursor_driver_template, skip_tests=True)
        last_sync = self.state.get("last_sync")
        stability_drift = 0.0
        if last_sync:
            stability_drift = loop_result.sync_metrics.get("stability", 0.0) - last_sync.get("stability", 0.0)
        prediction = self.predictor.analyze(stability_drift, loop_result.sync_metrics)
        self.cluster_service.ingest(loop_result.law_entry)
        cluster_summary = self.cluster_service.summary()
        metrics = {
            "drift": prediction.predicted_drift,
            "sigma": loop_result.sync_metrics.get("sync_sigma", 0.0),
            "law_density": self._compute_law_density(cluster_summary),
        }
        persona_blend = get_latest_persona_blend()
        persona_weights = _persona_weights_from_state()
        persona_payload = None
        if persona_blend or persona_weights:
            persona_payload = {
                "centroid": persona_blend.centroid if persona_blend else {},
                "contributions": persona_blend.contributions if persona_blend else {},
                "normalized_weights": persona_weights,
                "persona": persona_blend.persona if persona_blend else None,
            }
        persona_centroid = persona_payload.get("centroid") if persona_payload else None
        policy = self.phase_scheduler.run(metrics, centroid=persona_centroid, persona=persona_payload)
        self.phase_policy = policy
        event: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "law_id": loop_result.law_entry["law_id"],
            "score": loop_result.law_entry["quality"],
            "sync_metrics": loop_result.sync_metrics,
            "stability_drift": stability_drift,
            "driver_metrics": driver_report.metrics,
            "tests_passed": driver_report.tests_passed,
            "rollback_triggered": driver_report.rollback_triggered,
            "driver_patch": driver_report.patch_id,
            "phase": policy.get("phase"),
            "phase_weighting": policy.get("weighting", {}),
            "lr": prediction.suggested_lr,
            "lr_scale": policy.get("lr_scale", 1.0),
            "scaled_lr": prediction.suggested_lr * policy.get("lr_scale", 1.0),
            "risk_band": prediction.risk_band,
            "clusters": cluster_summary,
            "law_density": metrics["law_density"],
            "rollback_strength": policy.get("rollback", 0.0),
            "persona_bias": policy.get("persona_bias", {}),
            "persona_phase_scores": policy.get("persona_phase_scores", {}),
            "persona_weights": persona_payload.get("normalized_weights", {}) if persona_payload else {},
            "persona_explanations": policy.get("persona_explanations", {}),
            "centroid_phase": persona_centroid.get("phase") if persona_centroid else None,
        }
        stats = build_delta_stats(
            before_phase=self._prev_phase,
            after_phase=event["phase"],
            before_drift=self._prev_drift,
            after_drift=event.get("stability_drift"),
            before_cp=self._prev_centroid_phase,
            after_cp=event["centroid_phase"],
        )
        evaluation = evaluate_stats(stats)
        event["evaluation_label"] = evaluation["label"]
        event["evaluation_detail"] = evaluation["detail"]
        apply_persona_learning(
            evaluation_label=evaluation["label"],
            good_event_id=event["timestamp"],
            w_good=event.get("persona_weights", {}),
            get_current_weights=_persona_weights_from_state,
            set_current_weights=_set_persona_weights,
            stats=stats,
        )
        self._prev_phase = event["phase"]
        self._prev_drift = event["stability_drift"]
        self._prev_centroid_phase = event["centroid_phase"]
        update_status(event["phase"], event["risk_band"], float(event["scaled_lr"]))
        self.sync_target.apply_with_lr(
            loop_result.sync_metrics.get("stability", 0.5),
            float(event["scaled_lr"]),
        )
        self._append_phase_log(event)
        self._monitor_drift(event)
        self._record_event(event)
        self.cycle += 1
        self._maybe_auto_tune()
        logger.info(
            "Day3 cycle done law=%s score=%.2f drift=%.3f tests=%s phase=%s",
            event["law_id"],
            event["score"],
            event["stability_drift"],
            event["tests_passed"],
            event["phase"],
        )
        return event

    def schedule(self, cycles: int = 1) -> List[Dict[str, Any]]:
        events: List[Dict[str, Any]] = []
        count = 0
        while cycles == 0 or count < cycles:
            if self.state.get("paused"):
                logger.info("Day3 supervisor is paused; skipping cycles.")
                break
            start = time.time()
            events.append(self.run_cycle())
            count += 1
            if cycles != 0 and count >= cycles:
                break
            elapsed = time.time() - start
            if self.interval > elapsed:
                time.sleep(self.interval - elapsed)
        return events

    def _record_command(self, command: str) -> None:
        self.state["commands"].append({"command": command, "timestamp": datetime.now(timezone.utc).isoformat()})
        self._persist()

    def force_command(self, command: str) -> None:
        if command == "status":
            latest = self.state["cycles"][-1] if self.state["cycles"] else {}
            phase_note = latest.get("phase") or get_status().phase
            logger.info(
                "Status: law=%s phase=%s drift=%.3f",
                latest.get("law_id"),
                phase_note,
                latest.get("stability_drift", 0.0),
            )
        elif command == "pause":
            self.state["paused"] = True
            self._record_command("pause")
            logger.info("Supervisor paused.")
        elif command == "resume":
            self.state["paused"] = False
            self._record_command("resume")
            logger.info("Supervisor resumed.")
        elif command == "rollback":
            if not self.state["cycles"]:
                logger.warning("No cycles to roll back.")
                return
            last = self.state["cycles"][-1]
            self._remove_law_entry(last["law_id"])
            restored = self._restore_sync_metrics()
            last["rolled_back"] = True
            last["sync_metrics"] = restored
            self._record_command("rollback")
            self._persist()
            logger.warning("Manual rollback applied to %s", last["law_id"])
        else:
            logger.warning("Unknown command: %s", command)


def main() -> None:
    parser = argparse.ArgumentParser(description="Day-3 supervisor for NoStall growth loop.")
    parser.add_argument("--cycles", type=int, default=1, help="How many Day-3 cycles to run (0 for continuous).")
    parser.add_argument("--interval", type=int, default=600, help="Seconds between cycles.")
    parser.add_argument("--history", type=int, default=64, help="How many cycle events to keep in state.")
    parser.add_argument(
        "--command",
        choices=["status", "pause", "resume", "rollback"],
        help="Driver-facing command to execute before scheduling cycles.",
    )
    args = parser.parse_args()

    supervisor = Day3Supervisor(
        interval=args.interval,
        max_history=args.history,
    )
    if args.command:
        supervisor.force_command(args.command)
    else:
        supervisor.schedule(cycles=args.cycles)


if __name__ == "__main__":
    main()
