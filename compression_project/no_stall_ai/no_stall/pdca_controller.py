"""PDCA (Plan-Do-Check-Act) controller with license-aware key rotation."""

from __future__ import annotations

import hashlib
import sys
from datetime import date
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from no_stall_analyzer import analyze, write_action
from no_stall.licensing import LicenseManager
from no_stall.router import NoStallRouter


class PDCAController:
    """Orchestrates a Plan-Do-Check-Act cycle for self-tuning the router."""

    def __init__(
        self,
        router: NoStallRouter,
        log_path: str | Path = "nostall_log.enc",
        encryption_key: Optional[bytes] = None,
        *,
        license_manager: Optional[LicenseManager] = None,
        license_path: str | Path = "license.json",
    ) -> None:
        self.router = router
        self.log_path = Path(log_path)
        self.encryption_key = encryption_key
        self.initial_stats = None
        self.original_score_floor = self.router.policy.score_floor
        self.license_manager = license_manager or LicenseManager(license_path)

    def plan(self) -> None:
        """Analyze logs and propose new thresholds."""
        print("[PDCA] Plan: Analyzing logs...")
        stats = analyze(self.log_path, encryption_key=self.encryption_key)
        self.initial_stats = stats

        print(
            f"[PDCA] Plan: Current stats -> avg_score={stats['avg_score']:.2f}, loop_rate={stats['loop_rate']:.2f}"
        )

        if stats["run_count"] > 0 and stats["avg_score"] < self.original_score_floor:
            new_score_floor = self.router.policy.score_floor * 0.9
            print(f"[PDCA] Plan: Avg score is low. Proposing new score_floor: {new_score_floor:.2f}")
            self.router.policy.score_floor = new_score_floor
        else:
            print("[PDCA] Plan: Performance seems OK, no changes proposed.")

    def do(self, prompt: str) -> None:
        """Run the router with the given prompt."""
        print("[PDCA] Do: Running task...")
        self.router.run(prompt, metadata={"pdca_cycle": True})

    def check(self) -> float | None:
        """Check the results of the 'do' phase."""
        print("[PDCA] Check: Analyzing recent run...")
        if not self.initial_stats:
            print("[PDCA] Check: No initial stats to compare against.")
            return None

        current_stats = analyze(self.log_path, encryption_key=self.encryption_key)
        score_improvement = current_stats["avg_score"] - self.initial_stats["avg_score"]

        if score_improvement > 0.01:
            print(f"[PDCA] Check: avg_score improved by {score_improvement:+.3f}")
        else:
            print(f"[PDCA] Check: avg_score did not improve significantly ({score_improvement:+.3f}).")

        return score_improvement

    def act(self, improvement: float | None) -> None:
        """Act on the results of the 'check' phase."""
        if improvement is not None and improvement > 0.01:
            print("[PDCA] Act: Logging parameter adjustment.")
            write_action(
                self.log_path,
                "parameter_adjustment",
                {
                    "new_score_floor": self.router.policy.score_floor,
                    "improvement": improvement,
                },
                encryption_key=self.encryption_key,
            )
        else:
            print("[PDCA] Act: No significant improvement, reverting changes.")
            self.router.policy.score_floor = self.original_score_floor

        self._maybe_rotate_on_expiry()

    def _maybe_rotate_on_expiry(self) -> None:
        """Rotate log encryption when license nears expiry."""
        if not self.license_manager:
            return
        logger = getattr(self.router, "logger", None)
        rotate = getattr(logger, "rotate_key", None)
        if not callable(rotate):
            return
        try:
            status = self.license_manager.verify(update_last_check=False)
        except Exception:  # pragma: no cover - defensive guard against IO errors
            return
        if not status.valid or not status.expires or not status.key:
            return
        days_remaining = (status.expires - date.today()).days
        if days_remaining >= 7:
            return
        fingerprint = hashlib.sha256(status.key.encode("utf-8")).hexdigest()
        rotate(fingerprint)

    def run_cycle(self, prompt: str) -> float | None:
        """Run a full PDCA cycle."""
        self.router.reset()
        self.plan()
        self.do(prompt)
        improvement = self.check()
        self.act(improvement)
        return improvement
