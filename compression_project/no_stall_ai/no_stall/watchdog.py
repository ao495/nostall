"""Heartbeat watchdog and restart helpers for NoStall AI."""

from __future__ import annotations

import os
import sys
import threading
import time
from datetime import UTC, datetime
from typing import Callable, Mapping, Optional, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - hints only
    from .logger import StateLogger
    NotifyFunc = Callable[[str, str, Optional[Mapping[str, object]]], None]
else:
    NotifyFunc = Callable[[str, str, Optional[Mapping[str, object]]], None]


def restart_process(reason: str, context: Optional[Mapping[str, object]] = None) -> None:
    """Restart the current Python process unless explicitly disabled."""

    if os.environ.get("NOSTALL_DISABLE_RESTART", "").lower() in {"1", "true", "yes"}:
        return

    args = [sys.executable, *sys.argv]
    try:
        os.execv(sys.executable, args)
    except OSError:
        os._exit(1)


class Watchdog:
    """Monitor heartbeats and trigger restarts after repeated failures."""

    def __init__(
        self,
        name: str,
        *,
        logger: "StateLogger" | None = None,
        notifier: NotifyFunc | None = None,
        heartbeat_interval: float = 15.0,
        heartbeat_timeout: float = 60.0,
        max_failures: int = 3,
        restart_callback: Callable[[str, Optional[Mapping[str, object]]], None] | None = None,
    ) -> None:
        self.name = name
        self.logger = logger
        self._notifier = notifier
        self._heartbeat_interval = max(1.0, heartbeat_interval)
        self._heartbeat_timeout = max(self._heartbeat_interval, heartbeat_timeout)
        self._max_failures = max(1, max_failures)
        self._restart_callback = restart_callback or restart_process

        self._lock = threading.Lock()
        self._failures = 0
        self._last_beat = time.monotonic()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def set_notifier(self, notifier: NotifyFunc | None) -> None:
        """Attach or replace the notification callback."""
        self._notifier = notifier

    def start(self) -> None:
        """Start the watchdog monitor thread."""
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._monitor, name=f"{self.name}-watchdog", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the watchdog monitor thread."""
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1)

    def heartbeat(self) -> None:
        """Record a successful heartbeat and reset failure counters."""
        with self._lock:
            self._last_beat = time.monotonic()
            self._failures = 0

    def failure(self, reason: str, context: Optional[Mapping[str, object]] = None) -> None:
        """Register a failure and trigger restart when threshold is exceeded."""
        event_data = {
            "watchdog": self.name,
            "reason": reason,
            "context": dict(context or {}),
            "timestamp": datetime.now(UTC).isoformat(),
        }
        if self.logger:
            self.logger.write("system_error", event_data)
        if self._notifier:
            self._notifier("system_error", f"[{self.name}] {reason}", event_data)

        trigger_restart = False
        with self._lock:
            self._failures += 1
            trigger_restart = self._failures >= self._max_failures
            if trigger_restart:
                self._failures = 0

        if trigger_restart:
            self._trigger_restart(reason, context)

    def _trigger_restart(self, reason: str, context: Optional[Mapping[str, object]] = None) -> None:
        restart_data = {
            "watchdog": self.name,
            "reason": reason,
            "context": dict(context or {}),
            "timestamp": datetime.now(UTC).isoformat(),
        }
        if self.logger:
            self.logger.write("restart", restart_data)
        if self._notifier:
            self._notifier("system_error", f"[{self.name}] Restart triggered ({reason})", restart_data)
        self._restart_callback(reason, context)

    def _monitor(self) -> None:
        check_interval = min(self._heartbeat_interval, self._heartbeat_timeout / 2)
        while not self._stop.wait(check_interval):
            with self._lock:
                elapsed = time.monotonic() - self._last_beat
            if elapsed > self._heartbeat_timeout:
                self.failure("heartbeat_timeout", {"elapsed": elapsed})


__all__ = ["Watchdog", "restart_process"]
