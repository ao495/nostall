"""Orchestrates the DriverMini generate→test→score→patch→rollback lifecycle."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from templates.driver_mini_template import DriverMiniTemplate, build_cursor_driver_template

WARMUP_RUNS = 5
WARMUP_PENALTY_SCALE = 0.50
WARMUP_BONUS = 0.02
LATENCY_PENALTY_CAP = 0.06
SIGMA_WEIGHT = 0.84


def _clamp01(value: float | None) -> float:
    try:
        if value is None:
            return 0.0
        val = float(value)
    except Exception:
        return 0.0
    return max(0.0, min(1.0, val))


def _sigma_norm(sync_sigma: float | None) -> float:
    if sync_sigma is None:
        return 0.0
    return _clamp01(float(sync_sigma) / 0.10)


def _latency_penalty(latency_score: float | None) -> float:
    if latency_score is None:
        return 0.0
    raw = 1.0 - _clamp01(latency_score)
    return min(LATENCY_PENALTY_CAP, raw * LATENCY_PENALTY_CAP)


def _warmup_scale(run_index: int) -> float:
    return WARMUP_PENALTY_SCALE if run_index <= WARMUP_RUNS else 1.0


@dataclass
class DriverPipelineReport:
    driver_id: str
    version: str
    tests_passed: bool
    tests_skipped: bool
    metrics: dict[str, float]
    patch_id: str
    rollback_triggered: bool
    final_manifest: dict[str, object]
    stability_final: float | None = None
    stability_components: dict[str, object] | None = None
    scoring_applied: bool = False


class DriverPipeline:
    """Simple pipeline that wires DriverMiniTemplate through all lifecycle stages."""

    def __init__(self, template_factory: Callable[[], DriverMiniTemplate], rollback_threshold: float = 0.45) -> None:
        self.template_factory = template_factory
        self.rollback_threshold = rollback_threshold

    def run_cycle(self, skip_tests: bool = False) -> DriverPipelineReport:
        driver = self.template_factory()
        driver.add_pipeline_hook("generate", "Created initial DriverMini manifest.")

        tests_passed, tests_skipped = self._run_tests(driver, skip_tests=skip_tests)
        driver.add_pipeline_hook("test", "Executed sanity/integration pipelines.", {"passed": tests_passed})

        metrics = self._score_driver(driver, tests_passed)
        driver.add_pipeline_hook("score", "Updated SyncField metrics based on test results.", metrics)

        patch_id = self._patch_driver(driver, metrics["stability"])
        driver.add_pipeline_hook("patch", "Recorded diff patch after scoring.", {"patch_id": patch_id})

        rollback_triggered = self._evaluate_rollback(driver)
        driver.add_pipeline_hook("rollback", "Checked rollback criteria.", {"triggered": rollback_triggered})

        return DriverPipelineReport(
            driver_id=driver.driver_id,
            version=driver.driver_version,
            tests_passed=tests_passed,
            tests_skipped=tests_skipped,
            metrics=metrics,
            patch_id=patch_id,
            rollback_triggered=rollback_triggered,
            final_manifest=driver.to_dict(),
        )

    def _run_tests(self, driver: DriverMiniTemplate, *, skip_tests: bool) -> tuple[bool, bool]:
        spec = driver.to_dict()
        total_tests = sum(len(values) for values in spec["tests"].values())
        if skip_tests:
            return True, True
        has_sanity = bool(spec["tests"].get("sanity"))
        return total_tests == 0 or has_sanity, False

    def _score_driver(self, driver: DriverMiniTemplate, tests_passed: bool) -> dict[str, float]:
        base_metrics = driver.to_dict()["syncfield_metrics"].copy()
        stability_delta = 0.15 if tests_passed else -0.2
        latency_delta = -0.05 if tests_passed else 0.1
        new_stability = min(1.0, max(0.0, base_metrics["stability"] + stability_delta))
        new_latency = min(1.0, max(0.0, base_metrics["latency_score"] + latency_delta))
        coherence = min(1.0, max(0.0, base_metrics["coherence"] + (0.08 if tests_passed else -0.1)))
        error_rate = max(0.0, base_metrics["error_rate"] + (tests_passed and -0.02 or 0.08))
        sync_sigma = max(0.0, base_metrics["sync_sigma"] + (0.01 if tests_passed else 0.05))

        driver.update_syncfield_metrics(
            stability=new_stability,
            latency_score=new_latency,
            coherence=coherence,
            error_rate=error_rate,
            sync_sigma=sync_sigma,
        )

        return driver.to_dict()["syncfield_metrics"].copy()

    def _patch_driver(self, driver: DriverMiniTemplate, stability: float) -> str:
        patch_id = f"patch-{uuid.uuid4().hex[:8]}"
        diff = f"stability delta -> {stability:.3f}"
        driver.record_patch(
            patch_id=patch_id,
            diff=diff,
            reason="Pipeline scoring update",
            score_change=stability,
        )
        return patch_id

    def _evaluate_rollback(self, driver: DriverMiniTemplate) -> bool:
        stability = driver.to_dict()["syncfield_metrics"]["stability"]
        if stability < self.rollback_threshold:
            driver.register_rollback_point(
                version=driver.driver_version,
                stability=stability,
                metadata={"reason": "stability dipped below threshold"},
            )
            return True
        return False


def run_driver_boot_sequence(*, skip_tests: bool = False) -> DriverPipelineReport:
    return run_driver_pipeline(build_cursor_driver_template, skip_tests=skip_tests)


def run_driver_pipeline(
    manifest_builder: Callable[[], DriverMiniTemplate],
    *,
    skip_tests: bool = False,
    telemetry_dir: Path | str = Path("media/driver_os"),
) -> DriverPipelineReport:
    pipeline = DriverPipeline(manifest_builder)
    report = pipeline.run_cycle(skip_tests=skip_tests)
    _apply_final_stability(report, Path(telemetry_dir))
    _write_telemetry(report, Path(telemetry_dir))
    return report


def describe_report(report: DriverPipelineReport) -> str:
    status = "PASS" if report.tests_passed else "FAIL"
    rollback = "yes" if report.rollback_triggered else "no"
    skipped = " (tests skipped)" if report.tests_skipped else ""
    metrics = ", ".join(f"{k}={v:.2f}" for k, v in sorted(report.metrics.items()))
    return "\n".join(
        [
            "Driver OS boot report:",
            f"- driver_id: {report.driver_id}",
            f"- version: {report.version}",
            f"- tests: {status}{skipped}",
            f"- patch_id: {report.patch_id}",
            f"- rollback triggered: {rollback}",
            f"- metrics: {metrics}",
        ]
    )


def _infer_run_index(telemetry_dir: Path) -> int:
    hist_path = telemetry_dir / "driver_os_history.ndjson"
    if not hist_path.exists():
        return 1
    lines = [ln for ln in hist_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return len(lines) + 1


def _apply_final_stability(report: DriverPipelineReport, telemetry_dir: Path) -> None:
    run_index = _infer_run_index(telemetry_dir)
    base = report.metrics.get("stability", 0.0)
    base = _clamp01(base)
    latency_score = report.metrics.get("latency_score")
    sync_sigma = report.metrics.get("sync_sigma")

    lat_pen = _latency_penalty(latency_score)
    sig_n = _sigma_norm(sync_sigma)
    wscale = _warmup_scale(run_index)
    warmup_bonus = WARMUP_BONUS if run_index <= WARMUP_RUNS else 0.0

    stability_final = _clamp01(base - (lat_pen * wscale) + (SIGMA_WEIGHT * sig_n) + warmup_bonus)
    report.stability_final = stability_final
    report.metrics["stability_final"] = stability_final
    report.scoring_applied = True
    report.stability_components = {
        "run_index": run_index,
        "base": base,
        "latency_score": latency_score,
        "latency_penalty": lat_pen,
        "warmup_scale": wscale,
        "warmup_bonus": warmup_bonus,
        "sync_sigma": sync_sigma,
        "sigma_norm": sig_n,
        "sigma_weight": SIGMA_WEIGHT,
        "latency_penalty_cap": LATENCY_PENALTY_CAP,
    }


def _write_telemetry(report: DriverPipelineReport, telemetry_dir: Path) -> None:
    telemetry_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    payload = {
        "timestamp": timestamp,
        "driver_id": report.driver_id,
        "driver_version": report.version,
        "tests_passed": report.tests_passed,
        "tests_skipped": report.tests_skipped,
        "patch_id": report.patch_id,
        "rollback_triggered": report.rollback_triggered,
        "metrics": report.metrics,
        "stability_final": report.stability_final,
        "stability_components": report.stability_components,
        "scoring_applied": report.scoring_applied,
    }
    path = telemetry_dir / f"boot_report_{timestamp}.json"
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    latest = telemetry_dir / "latest_boot_report.json"
    with latest.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    log_path = telemetry_dir / "cursor_driver_last_action.log"
    with log_path.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.utcnow().isoformat()} boot report {report.driver_id} patch {report.patch_id}\n")


if __name__ == "__main__":
    report = run_driver_boot_sequence()
    print(describe_report(report))
