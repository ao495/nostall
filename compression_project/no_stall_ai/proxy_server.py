"""NoStall Proxy API (OpenAI-compatible /v1/completions)."""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from flask import Flask, Response, request


BASE_DIR = Path("C:/Users/kuron/Desktop/gemini_test/compression_project/no_stall_ai/nostall_os")
LOG_DIR = BASE_DIR / "proxy_logs"
PORT = 8000


def ensure_directories() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def now_iso() -> str:
    return datetime.now().isoformat()


def log_event(event: Dict[str, Any]) -> None:
    try:
        ensure_directories()
        log_path = LOG_DIR / f"proxy_{datetime.now().strftime('%Y%m%d')}.log"
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        pass


def normalize_prompt(payload: Dict[str, Any]) -> str:
    prompt = payload.get("prompt")
    if prompt is None:
        prompt = payload.get("input", "")
    if isinstance(prompt, list):
        return "\n".join([str(item) for item in prompt])
    return str(prompt or "")


def openai_response(text: str, model: str, created: Optional[int] = None) -> Dict[str, Any]:
    created_ts = int(created if created is not None else time.time())
    return {
        "id": f"nostall-{uuid.uuid4().hex}",
        "object": "text_completion",
        "created": created_ts,
        "model": model or "nostall",
        "choices": [
            {
                "text": text,
                "index": 0,
                "logprobs": None,
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        },
    }


def call_gateway(prompt: str) -> str:
    from nostall_gateway_full import run_gateway

    return run_gateway(prompt)


def cloud_fallback(prompt: str) -> str:
    try:
        from nostall_queue_engine import cloud_fallback as queue_cloud_fallback

        text, _provider = queue_cloud_fallback(prompt, metadata={"source": "proxy"})
        return text
    except Exception:
        return "[cloud_fallback] unavailable"


app = Flask(__name__)


@app.post("/v1/completions")
def completions() -> Response:
    ensure_directories()
    created = int(time.time())
    payload = request.get_json(silent=True) or {}
    prompt = normalize_prompt(payload)
    model = str(payload.get("model") or "nostall")

    log_event(
        {
            "timestamp": now_iso(),
            "event": "request",
            "path": "/v1/completions",
            "model": model,
            "prompt_len": len(prompt),
            "remote_addr": request.remote_addr,
        }
    )

    try:
        text = call_gateway(prompt)
        response_payload = openai_response(text, model=model, created=created)
        log_event(
            {
                "timestamp": now_iso(),
                "event": "response",
                "status": "ok",
                "response_len": len(text),
            }
        )
        return Response(json.dumps(response_payload, ensure_ascii=False), mimetype="application/json")
    except Exception as exc:
        fallback_text = cloud_fallback(prompt)
        response_payload = openai_response(fallback_text, model=model, created=created)
        log_event(
            {
                "timestamp": now_iso(),
                "event": "error",
                "status": "fallback",
                "error": str(exc),
                "fallback_len": len(fallback_text),
            }
        )
        return Response(json.dumps(response_payload, ensure_ascii=False), mimetype="application/json")


def main() -> None:
    ensure_directories()
    try:
        app.run(
            host="0.0.0.0",
            port=PORT,
            debug=False,
            use_reloader=False,
            allow_unsafe_werkzeug=True,
        )
    except TypeError:
        app.run(host="0.0.0.0", port=PORT, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
