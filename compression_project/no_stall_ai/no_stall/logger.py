"""JSONL logger that records stall-related events."""

from __future__ import annotations

import base64
import gzip
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

from cryptography.fernet import Fernet, InvalidToken

from .log_rotation import build_rotator


def _derive_material(source: Optional[str | bytes]) -> tuple[Optional[str], Optional[Fernet], Optional[bytes]]:
    """Derive fingerprint, Fernet cipher, and AES key from the given source."""
    if not source:
        return None, None, None

    if isinstance(source, bytes):
        fingerprint = source.hex()
    else:
        fingerprint = str(source).strip()
        if not fingerprint:
            return None, None, None

    seed = hashlib.sha256(fingerprint.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(seed)
    cipher = Fernet(fernet_key)
    return fingerprint, cipher, seed


class StateLogger:
    """Append timestamped events to an encrypted JSON Lines file."""

    def __init__(
        self,
        path: str | Path = "nostall_log.enc",
        *,
        encryption_key: str | bytes | None = None,
        rotation: Mapping[str, object] | None = None,
    ) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._rotation_config = dict(rotation) if rotation else None
        self._fingerprint: Optional[str] = None
        self._fernet: Optional[Fernet] = None
        self._aes_key: Optional[bytes] = None
        self._set_encryption(encryption_key)

    @property
    def encryption_key(self) -> Optional[bytes]:
        """Return the AES key used for log rotation, if any."""
        return self._aes_key

    @property
    def fingerprint(self) -> Optional[str]:
        """Return the active license fingerprint."""
        return self._fingerprint

    def _set_encryption(self, source: str | bytes | None) -> None:
        self._fingerprint, self._fernet, self._aes_key = _derive_material(source)
        self._rotator = build_rotator(self.path, self._aes_key, self._rotation_config)

    def rotate_key(self, fingerprint: Optional[str]) -> None:
        """Rotate encryption materials to match the provided fingerprint."""
        previous = self._fingerprint
        self._set_encryption(fingerprint)
        if previous == self._fingerprint:
            return
        self.write(
            "key_rotated",
            {
                "fingerprint": self._fingerprint,
                "encryption_enabled": bool(self._fernet),
            },
        )

    def update_encryption_key(self, key: bytes | str | None) -> None:
        """Backward-compatible method for updating encryption material."""
        if isinstance(key, bytes):
            fingerprint = key.hex()
        else:
            fingerprint = key
        self.rotate_key(fingerprint)

    def write(self, event_type: str, data: Mapping[str, Any]) -> None:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": event_type,
            "data": dict(data),
        }
        line = json.dumps(payload, ensure_ascii=False)
        if self._fernet:
            token = self._fernet.encrypt(line.encode("utf-8"))
            line = token.decode("utf-8")
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        if self._rotator:
            self._rotator.on_write()

    @staticmethod
    def _decrypt(raw: str, cipher: Optional[Fernet]) -> str:
        if not cipher:
            return raw
        try:
            decrypted = cipher.decrypt(raw.encode("utf-8"))
            return decrypted.decode("utf-8")
        except InvalidToken:
            return ""

    @classmethod
    def iter_events(
        cls,
        path: str | Path,
        *,
        encryption_key: Optional[str | bytes] = None,
        fingerprint: Optional[str] = None,
    ) -> Iterable[dict[str, Any]]:
        log_path = Path(path)
        if not log_path.exists():
            return []
        cipher_fingerprint = fingerprint if fingerprint is not None else encryption_key
        _, cipher, _ = _derive_material(cipher_fingerprint)
        with log_path.open("r", encoding="utf-8") as fh:
            for raw_line in fh:
                raw_line = raw_line.strip()
                if not raw_line:
                    continue
                decoded = cls._decrypt(raw_line, cipher)
                if not decoded:
                    continue
                try:
                    yield json.loads(decoded)
                except json.JSONDecodeError:
                    continue

    @classmethod
    def read_archive_text(
        cls,
        archive_path: Path,
        *,
        encryption_key: Optional[str | bytes] = None,
        fingerprint: Optional[str] = None,
    ) -> Optional[str]:
        material_source = fingerprint if fingerprint is not None else encryption_key
        _, _, aes_key = _derive_material(material_source)
        if not aes_key:
            return None
        if not archive_path.exists():
            return None
        try:
            encoded = archive_path.read_text(encoding="utf-8").strip()
            if not encoded:
                return None
            blob = base64.b64decode(encoded)
            nonce, ciphertext = blob[:12], blob[12:]
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # local import to avoid global dependency

            aes = AESGCM(aes_key)
            decompressed = aes.decrypt(nonce, ciphertext, None)
            return gzip.decompress(decompressed).decode("utf-8")
        except Exception:  # pylint: disable=broad-except
            return None

    @classmethod
    def iter_archive(
        cls,
        archive_path: Path,
        *,
        encryption_key: Optional[str | bytes] = None,
        fingerprint: Optional[str] = None,
    ) -> Iterable[dict[str, Any]]:
        decoded = cls.read_archive_text(archive_path, encryption_key=encryption_key, fingerprint=fingerprint)
        if not decoded:
            return []
        for line in decoded.splitlines():
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


__all__ = ["StateLogger"]
