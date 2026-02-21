"""API server to expose NoStall AI functionality."""

# This module requires: pip install fastapi uvicorn python-multipart cryptography

import json
from collections import deque
from datetime import date, datetime, timezone
import sys
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.config import ConfigManager
from no_stall.licensing import LicenseManager, LicenseStatus
from no_stall.router import NoStallRouter
from no_stall.context import ContextMonitor
from no_stall.checkpoints import CheckpointManager
from no_stall.detectors import LoopDetector
from no_stall.policy import SwitchPolicy
from no_stall.scorer import StateScorer
from no_stall.logger import StateLogger
from no_stall.version import VERSION_INFO, check_update, __version__
from no_stall.watchdog import Watchdog
from tools.no_stall_analyzer import analyze
from no_stall.api import license_server

app = FastAPI(title="NoStall AI Server", version="1.3.0")
config_manager = ConfigManager(config_path="config.yaml")
app.include_router(license_server.app.router, prefix="/license", tags=["license"])

log_path = Path(config_manager.get("log.path", "nostall_log.enc")).expanduser()
pdca_state_path = Path(config_manager.get("pdca.state_path", ".pdca_state.json")).expanduser()
license_path = Path(config_manager.get("license.path", "license.json")).expanduser()

license_manager = LicenseManager(license_path)
logger = StateLogger(
    log_path,
    encryption_key=license_manager.encryption_key,
    rotation=config_manager.get("log.rotation", {}),
)
watchdog_config = config_manager.get("watchdog", {})
updates_config = config_manager.get("updates", {})
watchdog = Watchdog(
    name="nostall-server",
    logger=logger,
    heartbeat_interval=float(watchdog_config.get("interval", 15)),
    heartbeat_timeout=float(watchdog_config.get("timeout", 60)),
    max_failures=int(watchdog_config.get("max_failures", 3)),
)

_SAFE_MODE_EVENT_LOGGED = False


_UPDATE_TIMEOUT = float(updates_config.get("timeout", 5.0))
_AUTO_CHECK = bool(updates_config.get("auto_check", False))
_UPDATE_REPO = updates_config.get("repo")


def _version_status(refresh: bool = False) -> dict[str, Any]:
    info = {
        "package": VERSION_INFO.name,
        "version": VERSION_INFO.version,
        "sha256": VERSION_INFO.sha256,
    }
    repo = _UPDATE_REPO
    if not repo:
        return info
    do_check = refresh or _AUTO_CHECK
    if not do_check:
        return info
    try:
        update = check_update(repo, current_version=VERSION_INFO.version, timeout=_UPDATE_TIMEOUT)
    except Exception as exc:  # pragma: no cover - network failure
        info["update"] = {"error": str(exc)}
        return info
    info["update"] = {
        "latest_version": update.get("latest_version"),
        "current_version": update.get("current_version", VERSION_INFO.version),
        "has_update": update.get("has_update", False),
        "release_url": update.get("release_url"),
        "error": update.get("error"),
    }
    return info



def dummy_ai_call(prompt: str) -> str:
    """A simple AI stub for demonstration purposes."""
    return f"This is a server response to the prompt: '{prompt}'"


router = NoStallRouter(
    base_call=dummy_ai_call,
    scorer=StateScorer(),
    loop_detector=LoopDetector(
        similarity_threshold=config_manager.get("thresholds.sim_thr", 0.9)
    ),
    switch_policy=SwitchPolicy(
        score_floor=config_manager.get("thresholds.score_floor", 0.5)
    ),
    context_monitor=ContextMonitor(),
    checkpoint_manager=CheckpointManager(),
    logger=logger,
)
watchdog.set_notifier(router.notifier)
watchdog.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    watchdog.stop()

class RunRequest(BaseModel):
    prompt: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class RunOutcome(BaseModel):
    result: str
    score: float | None = None
    route: str | None = None
    looping: bool | None = None
    branch_prompt: str | None = None


class EventRecord(BaseModel):
    timestamp: str
    event: str
    data: dict[str, Any] | None = None


class StatsResponse(BaseModel):
    run_count: int
    avg_score: float
    loop_rate: float
    log_path: str
    recent_events: list[EventRecord] = Field(default_factory=list)
    fail_rate: float | None = None
    compression_ratio: float | None = None
    uptime_hours: float | None = None


class PDCAStateResponse(BaseModel):
    exists: bool
    path: str
    state: dict[str, Any] | None = None
    last_updated: str | None = None


class LicenseStatusResponse(BaseModel):
    key: str | None
    expires: str | None
    last_check: str | None
    valid: bool
    safe_mode: bool
    reason: str | None
    days_remaining: int | None


class LicenseUpdateRequest(BaseModel):
    key: str = Field(..., min_length=1)
    expires: date
    last_check: date | None = None


def _status_to_response(status: LicenseStatus) -> LicenseStatusResponse:
    expires = status.expires.isoformat() if status.expires else None
    last_check = status.last_check.isoformat() if status.last_check else None
    days_remaining: int | None = None
    if status.expires:
        days_remaining = max((status.expires - date.today()).days, 0)
    return LicenseStatusResponse(
        key=status.key,
        expires=expires,
        last_check=last_check,
        valid=status.valid,
        safe_mode=status.safe_mode,
        reason=status.reason,
        days_remaining=days_remaining,
    )


def _update_license_status(*, persist: bool = False) -> LicenseStatusResponse:
    global _SAFE_MODE_EVENT_LOGGED  # noqa: PLW0603
    status = license_manager.verify(update_last_check=persist)

    if status.safe_mode and not _SAFE_MODE_EVENT_LOGGED:
        logger.write(
            "license_expired",
            {
                "reason": status.reason or "unknown",
                "expires": status.expires.isoformat() if status.expires else None,
            },
        )
        _SAFE_MODE_EVENT_LOGGED = True
    elif not status.safe_mode and _SAFE_MODE_EVENT_LOGGED:
        logger.write(
            "license_restored",
            {
                "expires": status.expires.isoformat() if status.expires else None,
            },
        )
        _SAFE_MODE_EVENT_LOGGED = False

    return _status_to_response(status)


def _ensure_active_license() -> None:
    license_status = _update_license_status(persist=False)
    if license_status.safe_mode:
        raise HTTPException(
            status_code=403,
            detail="License invalid or expired. System running in safe mode.",
        )


@app.get("/api/license", response_model=LicenseStatusResponse)
def get_license_status():
    """Return the current license status without updating last_check."""
    return _update_license_status(persist=False)


@app.post("/api/license/verify", response_model=LicenseStatusResponse)
def verify_license_api():
    """Force a license verification and update last_check when valid."""
    return _update_license_status(persist=True)


@app.put("/api/license", response_model=LicenseStatusResponse)
def update_license(payload: LicenseUpdateRequest):
    """Replace the license file contents and refresh encryption."""
    try:
        license_manager.update(
            key=payload.key,
            expires=payload.expires,
            last_check=payload.last_check,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    logger.update_encryption_key(license_manager.encryption_key)
    response = _update_license_status(persist=False)
    logger.write(
        "license_updated",
        {
            "expires": response.expires,
            "last_check": response.last_check,
            "valid": response.valid,
            "safe_mode": response.safe_mode,
        },
    )
    return response


def _run_router(prompt: str, metadata: dict[str, Any]) -> RunOutcome:
    _ensure_active_license()
    router.reset()
    record = router.run(prompt=prompt, metadata=metadata)
    return RunOutcome(
        result=record.response,
        score=record.score,
        route=record.route,
        looping=record.looping,
        branch_prompt=record.branch_prompt,
    )

def _recent_events(limit: int = 10) -> list[EventRecord]:
    events_queue: deque[dict[str, Any]] = deque(
        StateLogger.iter_events(logger.path, encryption_key=license_manager.encryption_key),
        maxlen=max(limit, 0),
    )
    events: list[EventRecord] = []
    for payload in events_queue:
        events.append(
            EventRecord(
                timestamp=payload.get("timestamp", ""),
                event=payload.get("event", "unknown"),
                data=payload.get("data"),
            )
        )
    return events


def _read_pdca_state() -> PDCAStateResponse:
    if not pdca_state_path.exists():
        return PDCAStateResponse(
            exists=False,
            path=str(pdca_state_path),
            state=None,
            last_updated=None,
        )

    try:
        contents = pdca_state_path.read_text(encoding="utf-8")
        state = json.loads(contents) if contents.strip() else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail=f"PDCA state file is not valid JSON: {exc}") from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Unable to read PDCA state file: {exc}") from exc

    modified = datetime.fromtimestamp(pdca_state_path.stat().st_mtime, tz=timezone.utc)
    return PDCAStateResponse(
        exists=True,
        path=str(pdca_state_path),
        state=state,
        last_updated=modified.isoformat(),
    )


def _build_stats(limit: int = 10) -> StatsResponse:
    analytics = analyze(logger.path, encryption_key=license_manager.encryption_key)
    events = _recent_events(limit=limit)
    return StatsResponse(
        run_count=analytics.get("run_count", 0),
        avg_score=analytics.get("avg_score", 0.0),
        loop_rate=analytics.get("loop_rate", 0.0),
        fail_rate=analytics.get("fail_rate"),
        compression_ratio=analytics.get("compression_ratio"),
        uptime_hours=analytics.get("uptime_hours"),
        log_path=str(logger.path),
        recent_events=events,
    )

@app.post("/run")
def run_prompt(request: RunRequest):
    """Run a prompt through the NoStallRouter and get the result."""
    outcome = _run_router(request.prompt, request.metadata)
    return outcome.dict()


@app.post("/api/run", response_model=RunOutcome)
def run_prompt_api(request: RunRequest):
    """API endpoint for executing prompts that returns RunOutcome schema."""
    return _run_router(request.prompt, request.metadata)


@app.get("/api/stats", response_model=StatsResponse)
def get_stats(limit: int = 10):
    """Return aggregate statistics and recent events from the log file."""
    return _build_stats(limit)


@app.get("/stats", response_model=StatsResponse)
def get_stats_alias(limit: int = 10):
    """Alias for /api/stats to support dashboard polling."""
    return _build_stats(limit)


@app.get("/api/pdca-state", response_model=PDCAStateResponse)
def get_pdca_state():
    """Expose the PDCA controller's persisted state file."""
    return _read_pdca_state()


@app.get("/pdca-state", response_model=PDCAStateResponse)
def get_pdca_state_alias():
    """Alias for /api/pdca-state."""
    return _read_pdca_state()


@app.get("/pdca_state.json")
def get_pdca_state_raw():
    """Serve the PDCA state file as raw JSON."""
    record = _read_pdca_state()
    if not record.exists:
        raise HTTPException(status_code=404, detail="PDCA state file not found.")
    return JSONResponse(content=record.state or {})


@app.post("/verify_license", response_model=LicenseStatusResponse)
def verify_license():
    """Verify the current license and update its last_check date."""
    return _update_license_status(persist=True)


@app.get("/")
def read_root():
    """Root endpoint providing server status."""
    return {"message": "NoStall AI Server active"}


@app.get("/version")
def get_version(refresh: bool = False):
    """Return package version metadata (optionally checking for updates)."""
    return _version_status(refresh=refresh)


def start_server():
    """Starts the FastAPI server based on the configuration."""
    server_config = config_manager.get("server", {})
    host = server_config.get("host", "127.0.0.1")
    port = int(server_config.get("port", 8000))
    print(f"Starting NoStall AI server at http://{host}:{port}")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    start_server()

