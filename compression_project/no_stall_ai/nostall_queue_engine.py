"""Queue-based NoStall engine that guarantees FIFO processing for Local LLM requests."""
from __future__ import annotations

import json
import os
import shutil
import time
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests


BASE_DIR = Path(".nostall")
QUEUE_DIR = BASE_DIR / "queue"
INBOX_DIR = QUEUE_DIR / "inbox"
PROCESSING_DIR = QUEUE_DIR / "processing"
OUTBOX_DIR = QUEUE_DIR / "outbox"
FAILED_DIR = QUEUE_DIR / "failed"

STATE_FILE = BASE_DIR / "state.json"
SELECTION_LOG = BASE_DIR / "selection_log.json"
ENGINE_LOG = BASE_DIR / "engine.log"
MODEL_PROBE_CACHE = BASE_DIR / "model_probe_cache.json"

LOCAL_MODEL_PRIORITY = ["phi3", "gemma", "llama"]
OLLAMA_API_BASE = os.environ.get("OLLAMA_API_BASE", "http://localhost:11434")
OLLAMA_GENERATE_URL = f"{OLLAMA_API_BASE.rstrip('/')}/api/generate"
CLOUD_PROVIDERS = [
    {"name": "claude", "url": os.environ.get("CLAUDE_URL"), "api_key": os.environ.get("CLAUDE_API_KEY")},
    {"name": "gpt", "url": os.environ.get("GPT_URL"), "api_key": os.environ.get("GPT_API_KEY")},
]
DEFAULT_TIMEOUT = 30
PROBE_CACHE_TTL_SEC = int(os.environ.get("NOSTALL_PROBE_CACHE_TTL_SEC", "600"))

_probe_refresh_lock = threading.Lock()
_probe_refresh_running = False


def ensure_directories() -> None:
    """Create required directories and recover processing requests."""
    for path in (BASE_DIR, QUEUE_DIR, INBOX_DIR, PROCESSING_DIR, OUTBOX_DIR, FAILED_DIR):
        path.mkdir(exist_ok=True, parents=True)
    for file in PROCESSING_DIR.glob("*.json"):
        try:
            shutil.move(str(file), str(INBOX_DIR / file.name))
        except Exception:
            append_engine_log(f"failed to recover processing file: {file.name}")
    for path in (STATE_FILE, SELECTION_LOG, MODEL_PROBE_CACHE, ENGINE_LOG):
        if not path.exists():
            path.write_text("{}", encoding="utf-8") if path != ENGINE_LOG else path.write_text("", encoding="utf-8")


def append_engine_log(message: str) -> None:
    timestamp = datetime.now(timezone.utc).isoformat()
    ENGINE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with ENGINE_LOG.open("a", encoding="utf-8") as stream:
        stream.write(f"[{timestamp}] {message}\n")


def _safe_console_print(message: str) -> None:
    """Print diagnostics without failing on non-cp932 console encodings."""
    try:
        print(message)
    except UnicodeEncodeError:
        try:
            safe = message.encode("cp932", errors="replace").decode("cp932", errors="replace")
            print(safe)
        except Exception:
            pass


def read_json(path: Path) -> Dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            return {}
        return json.loads(text)
    except Exception as exc:
        append_engine_log(f"json read error ({path.name}): {exc}")
        return {}


def write_json(path: Path, data: Dict[str, Any]) -> None:
    try:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        append_engine_log(f"json write error ({path.name}): {exc}")


def call_local_model(model: str, prompt: str, timeout: int) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "max_tokens": 256,
    }
    try:
        _safe_console_print(
            f"[call_local_model] URL={OLLAMA_GENERATE_URL} model={model} timeout={timeout}"
        )
        # Honor the timeout argument while keeping separate connect/read timeouts.
        read_timeout = max(10, int(timeout))
        connect_timeout = min(10, read_timeout)
        response = requests.post(OLLAMA_GENERATE_URL, json=payload, timeout=(connect_timeout, read_timeout))
        response.raise_for_status()
        data = response.json()
        result = (
            data.get("response")
            or data.get("results", [{}])[0].get("content")
            or data.get("text")
            or json.dumps(data, ensure_ascii=False)
        )
        preview = result[:100].encode("unicode_escape", errors="backslashreplace").decode("ascii")
        _safe_console_print(
            f"[call_local_model] OK model={model} response_len={len(result)} "
            f"result_preview='{preview}'"
        )
        return result
    except Exception as exc:
        _safe_console_print(f"[call_local_model] ERROR model={model} error={exc}")
        raise


def probe_model(model: str) -> Tuple[bool, float, Optional[str]]:
    start = time.monotonic()
    try:
        print(f"[probe_model] START model={model}")
        result = call_local_model(model, "ping", timeout=60)
        elapsed = time.monotonic() - start
        print(f"[probe_model] SUCCESS model={model} elapsed={elapsed:.2f}s result_len={len(result)}")
        return True, elapsed, None
    except Exception as exc:
        elapsed = time.monotonic() - start
        error_str = str(exc)
        print(f"[probe_model] FAILED model={model} elapsed={elapsed:.2f}s error={error_str}")
        return False, elapsed, error_str


def _probe_ordered_models_and_update_cache(ordered: List[str]) -> None:
    global _probe_refresh_running
    try:
        findings: List[Dict[str, Any]] = []
        probe_updates: Dict[str, Dict[str, Any]] = {}
        best_model: Optional[str] = None
        best_time = float("inf")
        for model in ordered:
            print(f"[select_local_model][bg] PROBE model={model}")
            available, duration, error = probe_model(model)
            findings.append(
                {
                    "model": model,
                    "available": available,
                    "response_time": duration,
                    "error": error,
                }
            )
            probe_updates[model] = {
                "available": available,
                "response_time": duration,
                "error": error,
                "checked_epoch": time.time(),
            }
            if available and duration < best_time:
                best_model = model
                best_time = duration

        write_json(
            MODEL_PROBE_CACHE,
            {
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "probes": probe_updates,
                "ttl_sec": PROBE_CACHE_TTL_SEC,
                "selected_model": best_model,
            },
        )
        update_selection_log(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "ordered_models": ordered,
                "candidate_results": findings,
                "selected_model": best_model,
                "cache_hit": False,
                "background_refresh": True,
            }
        )
        print(f"[select_local_model][bg] REFRESH_DONE best_model={best_model}")
    finally:
        with _probe_refresh_lock:
            _probe_refresh_running = False


def _start_probe_refresh_async(ordered: List[str]) -> bool:
    global _probe_refresh_running
    with _probe_refresh_lock:
        if _probe_refresh_running:
            return False
        _probe_refresh_running = True
    thread = threading.Thread(
        target=_probe_ordered_models_and_update_cache,
        args=(ordered,),
        daemon=True,
    )
    thread.start()
    return True


def update_selection_log(entry: Dict[str, Any]) -> None:
    data = read_json(SELECTION_LOG) or {}
    history: List[Dict[str, Any]] = data.get("history", [])
    history.append(entry)
    data["history"] = history
    write_json(SELECTION_LOG, data)


def cloud_fallback(prompt: str, metadata: Dict[str, Any]) -> Tuple[str, str]:
    provider_hint = str(metadata.get("provider") or "").strip()
    ordered_providers = CLOUD_PROVIDERS
    if provider_hint:
        ordered_providers = sorted(
            CLOUD_PROVIDERS,
            key=lambda p: 0 if p.get("name") == provider_hint else 1,
        )
    for provider in ordered_providers:
        if not provider["url"] or not provider["api_key"]:
            continue
        try:
            payload = {
                "prompt": prompt,
                "metadata": metadata,
            }
            headers = {"Authorization": f"Bearer {provider['api_key']}"}
            response = requests.post(provider["url"], json=payload, headers=headers, timeout=DEFAULT_TIMEOUT)
            response.raise_for_status()
            text = response.json().get("response", "")
            if text:
                return text, provider["name"]
        except Exception as exc:
            append_engine_log(f"cloud fallback ({provider['name']}) failed: {exc}")
    return "[cloud_fallback] unavailable", "none"


def get_next_inbox_file() -> Optional[Path]:
    files = sorted(INBOX_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime)
    return files[0] if files else None


def move_to_processing(path: Path) -> Path:
    dest = PROCESSING_DIR / path.name
    return Path(shutil.move(str(path), str(dest)))


def finish_request(path: Path, target_dir: Path, payload: Dict[str, Any]) -> None:
    target_dir.mkdir(exist_ok=True)
    result_file = target_dir / f"{payload.get('request_id', path.stem)}.json"
    write_json(result_file, payload)
    try:
        path.unlink()
    except Exception:
        append_engine_log(f"failed to remove processing file: {path.name}")


def select_local_model(preferred: Optional[str]) -> Tuple[Optional[str], List[Dict[str, Any]]]:
    candidates = (
        [entry.strip() for entry in preferred.split(",") if entry.strip()]
        if preferred
        else []
    )
    ordered = []
    seen = set()
    for model in candidates + LOCAL_MODEL_PRIORITY:
        if model not in seen:
            ordered.append(model)
            seen.add(model)
    print(f"[select_local_model] START preferred={preferred} ordered={ordered}")
    findings: List[Dict[str, Any]] = []

    # Fast path: reuse fresh probe results and avoid probing all models every cycle.
    cache_payload = read_json(MODEL_PROBE_CACHE)
    cached_probes = cache_payload.get("probes", {}) if isinstance(cache_payload, dict) else {}
    now = time.time()
    cached_best: Optional[str] = None
    cached_best_time = float("inf")
    fresh_cache_exists = False
    stale_cache_exists = False
    stale_best: Optional[str] = None
    stale_best_time = float("inf")
    for model in ordered:
        cached = cached_probes.get(model) if isinstance(cached_probes, dict) else None
        if not isinstance(cached, dict):
            continue
        checked_epoch = float(cached.get("checked_epoch", 0.0))
        age = now - checked_epoch
        if checked_epoch <= 0:
            continue
        available = bool(cached.get("available", False))
        duration = float(cached.get("response_time", 999.0))
        error = cached.get("error")
        if age > PROBE_CACHE_TTL_SEC:
            stale_cache_exists = True
            findings.append(
                {
                    "model": model,
                    "available": available,
                    "response_time": duration,
                    "error": error,
                    "source": "stale_cache",
                    "age_sec": round(age, 3),
                }
            )
            if available and duration < stale_best_time:
                stale_best = model
                stale_best_time = duration
            continue

        fresh_cache_exists = True
        findings.append(
            {
                "model": model,
                "available": available,
                "response_time": duration,
                "error": error,
                "source": "cache",
                "age_sec": round(age, 3),
            }
        )
        if available and duration < cached_best_time:
            cached_best = model
            cached_best_time = duration

    if cached_best:
        print(f"[select_local_model] SELECTED_FROM_CACHE best_model={cached_best} ttl={PROBE_CACHE_TTL_SEC}s")
        update_selection_log(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "ordered_models": ordered,
                "candidate_results": findings,
                "selected_model": cached_best,
                "cache_hit": True,
            }
        )
        return cached_best, findings

    if fresh_cache_exists:
        # Fresh cache exists but no available model; avoid expensive re-probes this cycle.
        print("[select_local_model] CACHE_ONLY no available model in fresh cache")
        update_selection_log(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "ordered_models": ordered,
                "candidate_results": findings,
                "selected_model": None,
                "cache_hit": True,
            }
        )
        return None, findings

    if stale_best:
        refresh_started = _start_probe_refresh_async(ordered)
        print(
            f"[select_local_model] SELECTED_FROM_STALE_CACHE best_model={stale_best} "
            f"ttl={PROBE_CACHE_TTL_SEC}s refresh_started={refresh_started}"
        )
        update_selection_log(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "ordered_models": ordered,
                "candidate_results": findings,
                "selected_model": stale_best,
                "cache_hit": True,
                "stale_cache": True,
                "background_refresh_started": refresh_started,
            }
        )
        return stale_best, findings

    if stale_cache_exists:
        refresh_started = _start_probe_refresh_async(ordered)
        print(f"[select_local_model] STALE_CACHE_ONLY refresh_started={refresh_started}")
        update_selection_log(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "ordered_models": ordered,
                "candidate_results": findings,
                "selected_model": None,
                "cache_hit": True,
                "stale_cache": True,
                "background_refresh_started": refresh_started,
            }
        )
        return None, findings

    best_model: Optional[str] = None
    best_time = float("inf")
    probe_updates: Dict[str, Dict[str, Any]] = {}
    for model in ordered:
        print(f"[select_local_model] PROBE model={model}")
        available, duration, error = probe_model(model)
        findings.append({"model": model, "available": available, "response_time": duration, "error": error})
        probe_updates[model] = {
            "available": available,
            "response_time": duration,
            "error": error,
            "checked_epoch": now,
        }
        print(f"[select_local_model] PROBE_RESULT model={model} available={available} duration={duration:.2f}s error={error}")
        if available and duration < best_time:
            best_model = model
            best_time = duration
    print(f"[select_local_model] SELECTED best_model={best_model}")
    write_json(
        MODEL_PROBE_CACHE,
        {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "probes": probe_updates,
            "ttl_sec": PROBE_CACHE_TTL_SEC,
            "selected_model": best_model,
        },
    )
    update_selection_log(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "ordered_models": ordered,
            "candidate_results": findings,
            "selected_model": best_model,
            "cache_hit": False,
        }
    )
    return best_model, findings


def update_state(request_id: str, status: str, model: Optional[str], cloud_provider: Optional[str]) -> None:
    state_payload = {
        "last_request": request_id,
        "status": status,
        "model": model,
        "cloud_provider": cloud_provider,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    write_json(STATE_FILE, state_payload)


def process_inbox() -> None:
    file_path = get_next_inbox_file()
    if not file_path:
        return
    processing_file = move_to_processing(file_path)
    append_engine_log(f"started {processing_file.name}")
    payload = read_json(processing_file)
    if not payload.get("request_id") or not payload.get("prompt"):
        append_engine_log(f"invalid request format: {processing_file.name}")
        finish_request(processing_file, FAILED_DIR, {"error": "invalid request", "request": payload})
        return
    request_id = payload["request_id"]
    preferred = payload.get("preferred_model")
    timeout = int(payload.get("timeout_seconds", DEFAULT_TIMEOUT))
    cloud_provider: Optional[str] = None
    selected_model, _ = select_local_model(preferred)
    result_text = ""
    status = "local_error"
    error: Optional[str] = None
    if selected_model:
        try:
            result_text = call_local_model(selected_model, payload["prompt"], timeout=timeout)
            status = "completed"
        except Exception as exc:
            error = str(exc)
            append_engine_log(f"local model error [{selected_model}]: {exc}")
    if status != "completed":
        result_text, cloud_provider = cloud_fallback(payload["prompt"], payload.get("metadata", {}))
        status = "cloud_fallback" if cloud_provider and cloud_provider != "none" else "failed"
    response_payload = {
        "request_id": request_id,
        "prompt": payload["prompt"],
        "model": selected_model,
        "status": status,
        "cloud_provider": cloud_provider,
        "response": result_text,
        "error": error,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    target = OUTBOX_DIR if status == "completed" or status == "cloud_fallback" else FAILED_DIR
    finish_request(processing_file, target, response_payload)
    update_state(request_id, status, selected_model, cloud_provider)
    append_engine_log(f"finished {processing_file.name} status={status}")


def main() -> None:
    ensure_directories()
    append_engine_log("nostall_queue_engine started")
    while True:
        try:
            process_inbox()
        except Exception as exc:
            append_engine_log(f"engine error: {exc}")
        time.sleep(1)


if __name__ == "__main__":
    main()
