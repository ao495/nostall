"""Encrypted log rotation utilities for NoStall AI."""

from __future__ import annotations

import base64
import gzip
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class EncryptedRotator:
    """Handle daily rotation of encrypted logs and archive retention."""

    def __init__(
        self,
        log_path: Path,
        *,
        encryption_key: bytes,
        enabled: bool = True,
        interval: str = "daily",
        retention_days: int = 365,
        max_archives: int = 90,
    ) -> None:
        self.log_path = log_path
        self.key = encryption_key
        self.enabled = enabled and encryption_key is not None
        self.interval = interval
        self.retention_days = max(1, retention_days)
        self.max_archives = max(1, max_archives)
        self._last_rotation_date = datetime.now(timezone.utc).date()

    def on_write(self) -> None:
        if not self.enabled:
            return
        if not self.log_path.exists():
            return
        now = datetime.now(timezone.utc)
        current_date = now.date()
        if self.interval == "daily" and current_date != self._last_rotation_date:
            self._rotate(now)
            self._last_rotation_date = current_date

    def force_rotate(self) -> None:
        if not self.enabled:
            return
        now = datetime.now(timezone.utc)
        self._rotate(now)
        self._last_rotation_date = now.date()

    def _rotate(self, timestamp: datetime) -> None:
        try:
            raw_text = self.log_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        if not raw_text.strip():
            return

        compressed = gzip.compress(raw_text.encode("utf-8"))
        aes = AESGCM(self.key)
        nonce = os.urandom(12)
        encrypted = aes.encrypt(nonce, compressed, None)
        payload = base64.b64encode(nonce + encrypted).decode("utf-8")

        archive_name = f"{self.log_path.stem}_{timestamp.strftime('%Y%m%dT%H%M%S')}"
        archive_path = self.log_path.with_name(f"{archive_name}.enc")
        archive_path.write_text(payload, encoding="utf-8")

        # Clear current log file while keeping permissions
        self.log_path.write_text("", encoding="utf-8")

        self._enforce_retention()

    def _enforce_retention(self) -> None:
        archives = sorted(self.log_path.parent.glob(f"{self.log_path.stem}_*.enc"))
        now = datetime.now(timezone.utc)
        for archive in archives:
            age_days = (now - datetime.fromtimestamp(archive.stat().st_mtime, tz=timezone.utc)).days
            if age_days > self.retention_days:
                archive.unlink(missing_ok=True)
        archives = sorted(self.log_path.parent.glob(f"{self.log_path.stem}_*.enc"))
        if len(archives) > self.max_archives:
            for archive in archives[:-self.max_archives]:
                archive.unlink(missing_ok=True)


def build_rotator(log_path: Path, encryption_key: bytes | None, config: Mapping[str, object] | None) -> EncryptedRotator | None:
    if not encryption_key or not config:
        return None
    enabled = bool(config.get("enabled", True))
    if not enabled:
        return None
    return EncryptedRotator(
        log_path,
        encryption_key=encryption_key,
        enabled=enabled,
        interval=str(config.get("interval", "daily")),
        retention_days=int(config.get("retention_days", 365)),
        max_archives=int(config.get("max_archives", 90)),
    )


__all__ = ["EncryptedRotator", "build_rotator"]
