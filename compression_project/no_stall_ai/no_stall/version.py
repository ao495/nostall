"""Version metadata and update utilities for NoStall AI."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from types import SimpleNamespace
from pathlib import Path
from typing import Any, Mapping, Optional

import requests

PACKAGE_NAME = "no_stall_ai"
VERSION_FILE = Path(__file__).resolve().parent / ".." / "version.json"
VERSION_FILE = VERSION_FILE.resolve()


@dataclass(frozen=True)
class VersionInfo:
    name: str
    version: str
    sha256: str


def _load_version() -> dict:
    try:
        if not VERSION_FILE.exists():
            raise FileNotFoundError(f"version metadata not found at {VERSION_FILE}")

        raw = VERSION_FILE.read_text(encoding="utf-8")
        data = json.loads(raw)
        version = data.get("version")
        name = data.get("name", PACKAGE_NAME)
        sha = data.get("sha256")

        if not version or not sha:
            raise ValueError("version.json missing required fields")

        expected = hashlib.sha256(version.encode("utf-8")).hexdigest()
        if sha != expected:
            raise ValueError("version signature mismatch")

        return {"version": version, "signature": sha}

    except Exception as e:
        print(f"[Version] Warning: {e} - fallback to default version info")
        return {"version": "0.0.0-dev", "signature": "dev"}



class AttrDict(dict):
    """Dict with attribute-style access for keys.

    Provides both mapping semantics (VERSION_INFO["version"]) and
    attribute semantics (VERSION_INFO.version) to avoid breaking
    existing code while enabling dot-access.
    """

    def __getattr__(self, name: str) -> Any:
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def __setattr__(self, name: str, value: Any) -> None:
        # Preserve dict semantics for attribute assignment
        self[name] = value


VERSION_INFO = AttrDict(_load_version())
__version__ = VERSION_INFO.version


def check_update(
    repo: str,
    *,
    current_version: Optional[str] = None,
    timeout: float = 5.0,
    session: Optional[requests.Session] = None,
) -> Mapping[str, Any]:
    """Query GitHub releases and detect newer versions.

    Returns a dict containing current_version, latest_version, has_update,
    release_url, and error (if any). No auto-update is performed.
    """

    if not current_version:
        current_version = VERSION_INFO.version

    result: dict[str, Any] = {
        "current_version": current_version,
        "latest_version": current_version,
        "has_update": False,
        "release_url": None,
        "error": None,
    }

    if os.environ.get("NOSTALL_DISABLE_UPDATE_CHECK", "").lower() in {"1", "true", "yes"}:
        return result

    url = f"https://api.github.com/repos/{repo}/releases/latest"
    http = session or requests.Session()
    headers = {"Accept": "application/vnd.github+json"}

    try:
        response = http.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        result["error"] = str(exc)
        return result
    finally:
        if session is None:
            http.close()

    tag = payload.get("tag_name") or payload.get("name")
    if not tag:
        return result

    latest = tag.lstrip("v")
    result["latest_version"] = latest
    result["release_url"] = payload.get("html_url")

    def _parse(v: str) -> tuple[int, ...]:
        parts = []
        for piece in v.split('.'):
            try:
                parts.append(int(piece))
            except ValueError:
                parts.append(0)
        return tuple(parts)

    try:
        result["has_update"] = _parse(latest) > _parse(current_version)
    except Exception:
        result["has_update"] = False

    return result


__all__ = ["__version__", "VERSION_INFO", "check_update", "VersionInfo"]
