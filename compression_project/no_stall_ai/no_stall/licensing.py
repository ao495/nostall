"""License management utilities for NoStall AI."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

_DATE_FORMAT = "%Y-%m-%d"
_DEFAULT_KEY = hashlib.sha256(b"nostall-default-key").digest()


@dataclass
class LicenseStatus:
    """Serializable state for license health."""

    key: str | None
    expires: Optional[date]
    last_check: Optional[date]
    valid: bool
    safe_mode: bool
    reason: Optional[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "expires": _format_date(self.expires),
            "last_check": _format_date(self.last_check),
            "valid": self.valid,
            "safe_mode": self.safe_mode,
            "reason": self.reason,
        }


def _parse_date(raw: Any) -> Optional[date]:
    if not raw:
        return None
    if isinstance(raw, date):
        return raw
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, str):
        return datetime.strptime(raw, _DATE_FORMAT).date()
    raise ValueError(f"Unsupported date value: {raw!r}")


def _format_date(value: Optional[date]) -> Optional[str]:
    if value is None:
        return None
    return value.strftime(_DATE_FORMAT)


class LicenseManager:
    """Load and validate NoStall license files."""

    def __init__(self, license_path: str | Path):
        self.path = Path(license_path)
        self._status: LicenseStatus = LicenseStatus(
            key=None,
            expires=None,
            last_check=None,
            valid=False,
            safe_mode=True,
            reason="license file not loaded",
        )
        self._encryption_key = _DEFAULT_KEY
        self._load()

    @property
    def safe_mode(self) -> bool:
        return self._status.safe_mode

    @property
    def encryption_key(self) -> bytes:
        return self._encryption_key

    @property
    def status(self) -> LicenseStatus:
        """Return the last loaded license status without reloading."""
        return self._status

    def _load(self) -> None:
        if not self.path.exists():
            self._status = LicenseStatus(
                key=None,
                expires=None,
                last_check=None,
                valid=False,
                safe_mode=True,
                reason=f"license file not found at {self.path}",
            )
            self._encryption_key = _DEFAULT_KEY
            return

        try:
            data = json.loads(self.path.read_text(encoding="utf-8-sig"))
            key = str(data.get("key", "")).strip()
            expires = _parse_date(data.get("expires"))
            last_check = _parse_date(data.get("last_check"))
            if not key or expires is None:
                raise ValueError("license requires 'key' and 'expires'")
            valid = date.today() <= expires
            self._status = LicenseStatus(
                key=key,
                expires=expires,
                last_check=last_check,
                valid=valid,
                safe_mode=not valid,
                reason=None if valid else "license expired",
            )
            self._encryption_key = hashlib.sha256(key.encode("utf-8")).digest()
        except Exception as exc:  # pylint: disable=broad-except
            self._status = LicenseStatus(
                key=None,
                expires=None,
                last_check=None,
                valid=False,
                safe_mode=True,
                reason=f"license load error: {exc}",
            )
            self._encryption_key = _DEFAULT_KEY

    def verify(self, *, update_last_check: bool = True) -> LicenseStatus:
        """Return the current license status, optionally updating last_check."""
        previous_key = self._encryption_key
        self._load()
        today = date.today()
        if self._status.expires and today > self._status.expires:
            self._status.valid = False
            self._status.safe_mode = True
            self._status.reason = "license expired"
        if update_last_check and self._status.valid:
            if self._status.last_check != today:
                self._status.last_check = today
                self._persist()
        if self._status.key is None:
            self._encryption_key = previous_key or _DEFAULT_KEY
        return self._status

    def update(self, *, key: str, expires: date | str, last_check: date | str | None = None) -> LicenseStatus:
        """Replace the current license details and persist them to disk."""
        key = str(key).strip()
        if not key:
            raise ValueError("license key cannot be empty")
        expires_date = _parse_date(expires)
        if expires_date is None:
            raise ValueError("license requires 'expires'")
        last_check_date = _parse_date(last_check) if last_check else None
        today = date.today()
        valid = today <= expires_date
        reason = None if valid else "license expired"
        self._status = LicenseStatus(
            key=key,
            expires=expires_date,
            last_check=last_check_date,
            valid=valid,
            safe_mode=not valid,
            reason=reason,
        )
        self._encryption_key = hashlib.sha256(key.encode("utf-8")).digest()
        self._persist()
        return self._status

    def _persist(self) -> None:
        payload = {
            "key": self._status.key,
            "expires": _format_date(self._status.expires),
            "last_check": _format_date(self._status.last_check),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def as_dict(self) -> dict[str, Any]:
        return self._status.to_dict()


__all__ = ["LicenseManager", "LicenseStatus"]
