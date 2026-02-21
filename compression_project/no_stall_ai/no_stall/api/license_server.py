"""FastAPI endpoints for managing NoStall AI license lifecycle."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import Body, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field

try:
    from no_stall.logger import StateLogger
except ImportError:  # pragma: no cover - fallback if logger unavailable during testing
    StateLogger = None  # type: ignore


def _utcnow() -> datetime:
    """Return an aware UTC timestamp."""
    return datetime.now(timezone.utc)


def _fingerprint(key: str) -> str:
    """Compute the hex fingerprint for a license key."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _rotate_global_loggers(fingerprint: Optional[str]) -> None:
    """Rotate both license API and main server loggers when available."""
    if LOGGER is not None:
        LOGGER.rotate_key(fingerprint)
    try:
        from no_stall import server as main_server
    except ImportError:  # pragma: no cover - server not loaded in this context
        return
    main_logger = getattr(main_server, "logger", None)
    rotate = getattr(main_logger, "rotate_key", None)
    if callable(rotate):
        rotate(fingerprint)


LOGGER_PATH = Path("license_events.jsonl")
LOGGER: Optional[StateLogger]
if StateLogger is not None:
    LOGGER = StateLogger(LOGGER_PATH)
else:
    LOGGER = None


def _log(event: str, **data: object) -> None:
    """Write structured events for observability."""
    if LOGGER is not None:
        LOGGER.write(event, data)


class LicenseStatus(BaseModel):
    """Current status of a license as exposed by the API."""

    valid: bool
    license_type: Literal["trial", "standard", "enterprise"]
    expires_at: datetime
    fingerprint: str
    last_check: Optional[datetime]
    safe_mode: bool
    message: Optional[str] = None


class LicenseError(BaseModel):
    """Error payload returned for invalid licenses."""

    valid: bool = Field(default=False)
    error_code: Literal["expired", "revoked", "invalid", "unknown"]
    message: str


class RevokeResult(BaseModel):
    """Response emitted when a license is revoked."""

    revoked: bool
    event: Literal["license_revoked"]
    timestamp: datetime
    message: str


class VerifyRequest(BaseModel):
    refresh: bool = Field(default=False, description="If true, force a remote validation check.")


class RenewRequest(BaseModel):
    plan: Literal["trial", "standard", "enterprise"]
    payment_token: str = Field(min_length=1, description="Token from payment processor (Stripe, etc.)")


class _LicenseState(BaseModel):
    key: str
    plan: Literal["trial", "standard", "enterprise"]
    expires_at: datetime
    last_check: Optional[datetime] = None
    safe_mode: bool = False

    @property
    def fingerprint(self) -> str:
        return _fingerprint(self.key)

    def to_status(self, *, message: Optional[str] = None) -> LicenseStatus:
        valid = not self.safe_mode and self.expires_at > _utcnow()
        safe_mode = self.safe_mode or not valid
        return LicenseStatus(
            valid=valid,
            license_type=self.plan,
            expires_at=self.expires_at,
            fingerprint=self.fingerprint,
            last_check=self.last_check,
            safe_mode=safe_mode,
            message=message,
        )


_PLAN_EXTENSION = {
    "trial": timedelta(days=7),
    "standard": timedelta(days=30),
    "enterprise": timedelta(days=365),
}

_LICENSE_STATE = _LicenseState(
    key="demo-license-key",
    plan="standard",
    expires_at=_utcnow() + _PLAN_EXTENSION["standard"],
)


app: FastAPI = FastAPI(title="NoStall License API", version="1.0.0")


def _require_headers(license_key: str, client_id: str) -> None:
    """Validate the presence of mandatory headers."""
    if not license_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=LicenseError(error_code="invalid", message="Missing X-License-Key header.").model_dump(),
        )
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=LicenseError(error_code="invalid", message="Missing X-Client-ID header.").model_dump(),
        )


@app.post("/verify_license", response_model=LicenseStatus)
def verify_license(
    payload: VerifyRequest = Body(default=VerifyRequest()),
    x_license_key: str = Header(alias="X-License-Key"),
    x_client_id: str = Header(alias="X-Client-ID"),
) -> LicenseStatus:
    """Verify or refresh the current license."""
    _require_headers(x_license_key, x_client_id)
    if x_license_key != _LICENSE_STATE.key:
        error = LicenseError(error_code="invalid", message="Unknown license key provided.")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=error.model_dump())

    if payload.refresh:
        _LICENSE_STATE.last_check = _utcnow()
        _log("license_refreshed", client_id=x_client_id, fingerprint=_LICENSE_STATE.fingerprint)

    status_payload = _LICENSE_STATE.to_status(message="License active. Next check in 24h.")
    if not status_payload.valid:
        error_code = "revoked" if _LICENSE_STATE.safe_mode else "expired"
        error = LicenseError(error_code=error_code, message="License is not valid.")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=error.model_dump())

    _log(
        "license_verified",
        client_id=x_client_id,
        fingerprint=_LICENSE_STATE.fingerprint,
        refresh=payload.refresh,
    )
    return status_payload


@app.post("/renew", response_model=LicenseStatus)
def renew_license(
    payload: RenewRequest,
    x_license_key: str = Header(alias="X-License-Key"),
    x_client_id: str = Header(alias="X-Client-ID"),
) -> LicenseStatus:
    """Renew a valid license key after payment confirmation."""
    _require_headers(x_license_key, x_client_id)

    if not payload.payment_token.startswith("pay_"):
        error = LicenseError(error_code="invalid", message="Payment authorization failed.")
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=error.model_dump())

    _LICENSE_STATE.key = x_license_key
    _LICENSE_STATE.plan = payload.plan
    _LICENSE_STATE.expires_at = _utcnow() + _PLAN_EXTENSION[payload.plan]
    _LICENSE_STATE.last_check = _utcnow()
    _LICENSE_STATE.safe_mode = False

    status_payload = _LICENSE_STATE.to_status(message="License renewed successfully.")

    _rotate_global_loggers(status_payload.fingerprint)

    _log(
        "license_renewed",
        client_id=x_client_id,
        plan=payload.plan,
        fingerprint=status_payload.fingerprint,
        expires_at=_LICENSE_STATE.expires_at.isoformat(),
    )
    return status_payload


@app.post("/revoke", response_model=RevokeResult)
def revoke_license(
    x_license_key: str = Header(alias="X-License-Key"),
) -> RevokeResult:
    """Revoke the currently active license and switch to safe mode."""
    if not x_license_key or x_license_key != _LICENSE_STATE.key:
        error = LicenseError(error_code="invalid", message="License not found or already revoked.")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=error.model_dump())

    _LICENSE_STATE.safe_mode = True
    _LICENSE_STATE.last_check = _utcnow()

    _rotate_global_loggers(None)

    result = RevokeResult(
        revoked=True,
        event="license_revoked",
        timestamp=_utcnow(),
        message="License revoked and system switched to safe mode.",
    )

    _log(
        "license_revoked",
        fingerprint=_LICENSE_STATE.fingerprint,
        timestamp=result.timestamp.isoformat(),
    )
    return result


__all__ = [
    "app",
    "LicenseStatus",
    "LicenseError",
    "RevokeResult",
]
