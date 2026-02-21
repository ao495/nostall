"""Minimal NoStall↔Local LLM bridge for Codex→NoStall→Local LLM handshake flows."""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
import threading
from collections import defaultdict
try:
    import yaml
except Exception:
    yaml = None

try:
    from dotenv import load_dotenv as _dotenv_loader
except Exception:
    _dotenv_loader = None


def _fallback_load_env(path: Path) -> None:
    """Minimal KEY=VALUE parser used when python-dotenv is unavailable."""
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


def load_nostall_env(max_depth: int = 5) -> Tuple[bool, Optional[str]]:
    """Load .env from the NoStall project tree regardless of cwd.

    Returns:
        Tuple[loaded?, path-used]
    """
    try:
        base = Path(__file__).resolve().parent
        candidates = []
        current = base
        for _ in range(max_depth):
            if current in candidates:
                break
            candidates.append(current)
            if current == current.parent:
                break
            current = current.parent

        for candidate in candidates:
            env_path = candidate / ".env"
            if env_path.is_file():
                if _dotenv_loader:
                    _dotenv_loader(dotenv_path=env_path)
                else:
                    _fallback_load_env(env_path)
                print(f"[ENV] Loaded: {env_path}")
                return True, str(env_path)
        print("[ENV] WARNING: .env not found in project tree")
        return False, None
    except Exception:
        print("[ENV] WARNING: failed to search for .env")
        return False, None


# 実行時に env ロード（エンジン起動時）
_ENV_LOADED, _ENV_PATH = load_nostall_env()


BASE_DIR = Path(__file__).resolve().parent / ".nostall"
HANDSHAKE_FILE = BASE_DIR / "handshake_request.json"
RESPONSE_FILE = BASE_DIR / "response.json"
STATE_FILE = BASE_DIR / "state.json"
SELECTION_LOG = BASE_DIR / "selection_log.json"
LOGS_DIR = BASE_DIR / "logs"
LOG_FILE = LOGS_DIR / "engine.log"

LOCAL_MODEL_PRIORITY = ["qwen2.5-coder:1.5b-instruct", "phi3:latest", "deepseek-coder:1.3b", "llama3.2:latest", "gemma3:4b"]
OLLAMA_API_BASE = os.environ.get("OLLAMA_API_BASE", "http://localhost:11434/api")
CLOUD_PROVIDERS = [
    {"name": "claude", "url": "https://api.anthropic.com/v1/complete", "api_key": os.environ.get("CLAUDE_API_KEY")},
    {"name": "gpt", "url": "https://api.openai.com/v1/chat/completions", "api_key": os.environ.get("OPENAI_API_KEY")},
    {"name": "gemini", "url": "https://api.google.com/v1/generate", "api_key": os.environ.get("GEMINI_API_KEY")},
]
DEFAULT_TIMEOUT = 30


def ensure_environment() -> None:
    """Create the expected directories/files for the handshake workflow."""
    BASE_DIR.mkdir(exist_ok=True)
    LOGS_DIR.mkdir(exist_ok=True)
    for path in (HANDSHAKE_FILE, RESPONSE_FILE, STATE_FILE, SELECTION_LOG):
        if not path.exists():
            path.write_text("{}")


def append_engine_log(message: str) -> None:
    timestamp = datetime.now(timezone.utc).isoformat()
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    if not LOG_FILE.exists():
        LOG_FILE.write_text("", encoding="utf-8")
    with LOG_FILE.open("a", encoding="utf-8") as stream:
        stream.write(f"[{timestamp}] {message}\n")


if _ENV_PATH:
    append_engine_log(f"ENV_LOADED_FROM={_ENV_PATH}")
else:
    append_engine_log("ENV_LOADED_FROM=missing")

debug_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENAI_KEY")
append_engine_log(f"DEBUG_ENV_KEY_PRESENT={bool(debug_key)}")
if debug_key:
    try:
        print("DEBUG_ENV_KEY=", str(debug_key)[:16] + "...")
    except Exception:
        pass


def read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            return {}
        return json.loads(text)
    except (json.JSONDecodeError, FileNotFoundError):
        return {}


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def call_local_model(model: str, prompt: str, timeout: int) -> str:
    """Call local Ollama model with improved error handling.
    
    Args:
        model: Model name (e.g., 'qwen2.5-coder:1.5b-instruct')
        prompt: Input prompt
        timeout: Request timeout in seconds
        
    Returns:
        Model response text
        
    Raises:
        requests.exceptions.ConnectionError: If Ollama server is unreachable
        requests.exceptions.Timeout: If request times out
        requests.exceptions.HTTPError: If HTTP response indicates an error
        Exception: For other unexpected errors
    """
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "max_tokens": 512,
    }
    
    try:
        response = requests.post(
            f"{OLLAMA_API_BASE}/generate",
            json=payload,
            timeout=timeout
        )
        response.raise_for_status()
        data = response.json()
        
        # Validate response structure
        if not isinstance(data, dict):
            raise ValueError(f"Expected dict response, got {type(data).__name__}")
        
        result = (
            data.get("response")
            or data.get("results", [{}])[0].get("content")
            or data.get("text")
            or json.dumps(data, ensure_ascii=False)
        )
        
        if not result or (isinstance(result, str) and not result.strip()):
            append_engine_log(f"[call_local_model] Warning: Empty response from {model}")
        
        return str(result) if result else ""
    except requests.exceptions.ConnectionError as e:
        error_msg = f"Cannot connect to Ollama at {OLLAMA_API_BASE}. Is Ollama running? Error: {str(e)}"
        append_engine_log(f"[call_local_model] Connection error: {OLLAMA_API_BASE} - {str(e)}")
        append_engine_log(f"[call_local_model] CRITICAL: Ollama service unreachable - Check: ollama serve is running")
        raise Exception(error_msg)
    except requests.exceptions.Timeout as e:
        error_msg = f"Model {model} timed out after {timeout}s. The Ollama server may be overloaded or the model is processing slowly."
        append_engine_log(f"[call_local_model] Timeout: {model} did not respond within {timeout}s - {str(e)}")
        raise Exception(error_msg)
    except requests.exceptions.HTTPError as e:
        error_detail = e.response.text if hasattr(e, 'response') else str(e)
        status_code = e.response.status_code if hasattr(e, 'response') else 'unknown'
        error_msg = f"HTTP error {status_code} from Ollama API: {error_detail[:200]}"
        append_engine_log(f"[call_local_model] HTTP error: {status_code} - {error_detail}")
        raise Exception(error_msg)
    except (json.JSONDecodeError, ValueError) as e:
        error_msg = f"Failed to parse model response - Invalid response format: {str(e)}"
        append_engine_log(f"[call_local_model] Response parsing error: {str(e)}")
        raise Exception(error_msg)
    except KeyError as e:
        error_msg = f"Model response missing expected field: {str(e)}"
        append_engine_log(f"[call_local_model] Missing field in response: {str(e)}")
        raise Exception(error_msg)
    except Exception as e:
        import traceback
        error_msg = f"Unexpected error calling model: {type(e).__name__}: {str(e)}"
        append_engine_log(f"[call_local_model] Unexpected error: {type(e).__name__} - {str(e)}")
        append_engine_log(f"[call_local_model] Traceback: {traceback.format_exc()}")
        raise Exception(error_msg)


def probe_model(model: str, timeout: int = 30) -> Tuple[bool, float, Optional[str]]:
    """Probe if a model is available (with extended timeout for first-time loads)."""
    start = time.monotonic()
    try:
        call_local_model(model, "ping", timeout=timeout)
        return True, time.monotonic() - start, None
    except Exception as exc:
        return False, time.monotonic() - start, str(exc)


def update_selection_log(entry: Dict[str, Any]) -> None:
    data = read_json(SELECTION_LOG) or {}
    history: List[Dict[str, Any]] = data.get("history", [])
    history.append(entry)
    data["history"] = history
    write_json(SELECTION_LOG, data)


def select_local_model(preferred: Optional[str], timeout: int = 30) -> Tuple[Optional[str], List[Dict[str, Any]]]:
    """Select the best available local model within a total timeout budget."""
    candidates = [entry.strip() for entry in preferred.split(",") if entry.strip()] if preferred else []
    ordered = []
    seen = set()
    for model in candidates + LOCAL_MODEL_PRIORITY:
        if model not in seen:
            ordered.append(model)
            seen.add(model)

    # Keep probing bounded for chat UX.
    if len(ordered) > 3:
        ordered = ordered[:3]

    budget_sec = max(3, int(timeout))
    deadline = time.monotonic() + budget_sec
    per_probe_floor = 2
    per_probe_cap = 6

    findings = []
    best_model: Optional[str] = None
    best_time = float("inf")
    for model in ordered:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            findings.append(
                {
                    "model": model,
                    "available": False,
                    "response_time": 0.0,
                    "error": "probe_skipped_due_to_timeout_budget",
                }
            )
            break
        probe_timeout = int(max(per_probe_floor, min(per_probe_cap, remaining)))
        available, duration, error = probe_model(model, timeout=probe_timeout)
        findings.append(
            {"model": model, "available": available, "response_time": duration, "error": error}
        )
        if available and duration < best_time:
            best_model = model
            best_time = duration
    update_selection_log(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "ordered_models": ordered,
            "candidate_results": findings,
            "selected_model": best_model,
        }
    )
    return best_model, findings


def cloud_fallback(prompt: str, metadata: Dict[str, Any]) -> Tuple[str, str]:
    for provider in CLOUD_PROVIDERS:
        if not provider["url"] or not provider["api_key"]:
            continue
        try:
            payload = {"prompt": prompt, "metadata": metadata}
            headers = {"Authorization": f"Bearer {provider['api_key']}"}
            response = requests.post(provider["url"], json=payload, headers=headers, timeout=DEFAULT_TIMEOUT)
            response.raise_for_status()
            text = response.json().get("response", "")
            if text:
                return text, provider["name"]
        except Exception as exc:
            append_engine_log(f"cloud fallback ({provider['name']}) failed: {exc}")
    return "[cloud_fallback] no provider configured", "none"


def load_parallel_config() -> Dict[str, Any]:
    """Load parallel routing config from config.yaml if present."""
    cfg_path = Path("config.yaml")
    if not cfg_path.exists() or yaml is None:
        return {"enabled": False}
    try:
        data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        return data.get("parallel", {"enabled": False})
    except Exception:
        return {"enabled": False}


def jaccard_distance(a: str, b: str) -> float:
    wa = set(a.split())
    wb = set(b.split())
    if not wa and not wb:
        return 0.0
    inter = wa & wb
    uni = wa | wb
    return 1.0 - (len(inter) / len(uni))


def run_parallel_models(model_keys: List[str], prompt: str, timeout: int) -> Tuple[Optional[str], Optional[str]]:
    """Run multiple models in parallel and pick best response by minimal drift.

    model_keys: names from config.registry (e.g., ['qwen','deepseek','llama'])
    Returns: (best_text, selected_model_name)
    """
    cfg_path = Path("config.yaml")
    registry = {}
    if cfg_path.exists() and yaml is not None:
        try:
            cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
            registry = cfg.get("models", {}).get("registry", {})
        except Exception:
            registry = {}

    results = {}
    errors = {}

    def worker(key: str):
        try:
            entry = registry.get(key, {})
            provider = entry.get("provider", "ollama")
            model_name = entry.get("model") or key
            if provider == "ollama":
                text = call_local_model(model_name, prompt, timeout=timeout)
            else:
                # cloud provider path: use cloud_fallback with single provider name
                text, _ = cloud_fallback(prompt, {"provider": provider, "model": model_name})
            results[key] = text
        except Exception as e:
            errors[key] = str(e)

    threads = []
    for k in model_keys:
        t = threading.Thread(target=worker, args=(k,))
        t.daemon = True
        threads.append(t)
        t.start()

    start = time.time()
    for t in threads:
        remaining = max(0, timeout - (time.time() - start))
        t.join(remaining)

    # Collect completed responses
    completed = {k: v for k, v in results.items() if isinstance(v, str) and v}
    if not completed:
        return None, None

    # Compute drift (average jaccard distance to other responses)
    drifts = {}
    keys = list(completed.keys())
    for i, k in enumerate(keys):
        total = 0.0
        for j, k2 in enumerate(keys):
            if i == j:
                continue
            total += jaccard_distance(completed[k], completed[k2])
        drifts[k] = total / max(1, (len(keys) - 1))

    # pick key with minimal drift
    best = min(drifts.items(), key=lambda x: x[1])[0]
    return completed.get(best), best


def process_handshake() -> None:
    """Process a single handshake request with cloud-first logic."""
    job = read_json(HANDSHAKE_FILE)
    if not job or job.get("processed"):
        return
    append_engine_log("[ENGINE] Chat handler reached")
    job["processed"] = True
    job["processing_started_at"] = datetime.now(timezone.utc).isoformat()
    write_json(HANDSHAKE_FILE, job)
    prompt = job.get("prompt")
    if not prompt:
        append_engine_log("handshake_request missing prompt")
        return
    request_id = job.get("request_id") or f"req-{int(time.time())}"
    timeout = int(job.get("timeout_seconds", DEFAULT_TIMEOUT))
    preferred_model = job.get("preferred_model")
    append_engine_log(f"[ENGINE] request_id={request_id} timeout={timeout}s")

    # Parallel orchestration (if enabled in config.yaml)
    parallel_cfg = load_parallel_config()
    status = "failed"
    cloud_provider = "none"
    selected_model = None
    result_text = ""

    if parallel_cfg.get("enabled"):
        model_keys = parallel_cfg.get("models") or []
        if not model_keys:
            try:
                cfg = yaml.safe_load(Path("config.yaml").read_text(encoding="utf-8")) or {}
                model_keys = list(cfg.get("models", {}).get("registry", {}).keys())
            except Exception:
                model_keys = []
        if model_keys:
            append_engine_log(f"[process_handshake] Running parallel models: {model_keys}")
            try:
                text, chosen = run_parallel_models(model_keys, prompt, timeout=timeout)
                if text:
                    result_text = text
                    selected_model = chosen
                    status = "completed"
                    append_engine_log(f"[process_handshake] parallel selected: {chosen}")
            except Exception as exc:
                append_engine_log(f"[process_handshake] parallel error: {exc}")

    # If parallel did not complete, try cloud then local fallback (cloud-first)
    if status != "completed":
        # Prefer direct call to the requested model first.
        if preferred_model:
            try:
                append_engine_log(f"[process_handshake] trying preferred model directly: {preferred_model}")
                result_text = call_local_model(preferred_model, prompt, timeout=max(8, min(timeout, 45)))
                selected_model = preferred_model
                status = "completed"
            except Exception as exc:
                append_engine_log(f"[process_handshake] preferred model failed: {preferred_model} - {str(exc)}")
                status = "failed"

    if status != "completed":
        # Secondary local fallback under bounded budget.
        selected_model, findings = select_local_model(preferred_model, timeout=max(6, min(timeout, 18)))
        if selected_model:
            try:
                result_text = call_local_model(selected_model, prompt, timeout=max(8, min(timeout, 30)))
                status = "completed"
            except Exception as exc:
                append_engine_log(f"[process_handshake] Local model failed: {selected_model} - {str(exc)}")
                status = "failed"
        else:
            append_engine_log("[process_handshake] No local model available under timeout budget")

    if status != "completed":
        result_text, cloud_provider = cloud_fallback(prompt, job.get("metadata", {}))
        if cloud_provider != "none":
            status = "cloud_fallback"
        elif status != "completed":
            status = "failed"

    response_payload = {
        "request_id": request_id,
        "prompt": prompt,
        "status": status,
        "cloud_provider": cloud_provider,
        "response": result_text,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    write_json(RESPONSE_FILE, response_payload)
    append_engine_log(f"[ENGINE] processed request {request_id} via {status}")


def main() -> None:
    ensure_environment()
    append_engine_log("nostall_local_engine started")
    while True:
        try:
            process_handshake()
        except Exception as exc:
            append_engine_log(f"engine error: {exc}")
        time.sleep(0.5)


if __name__ == "__main__":
    main()
