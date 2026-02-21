from __future__ import annotations

"""
llm_client.py - NoStall ローカルLLM安定化パッチ版
stop=[] を強制し、LM Studio 互換APIに完全対応
"""

import json
import time
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

import urllib.request
import logging
import sys
import io

# UTF-8 固定
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from no_stall_ai.no_stall.utils.self_evaluator import (
    is_safe_mode,
    update_global_meta_asi,
)

logger = logging.getLogger("llm_client")

BASE = Path(__file__).resolve().parents[3]
POLICY_LOG_PATH = BASE / "logs" / "dashboard" / "commander_policy.jsonl"


def _append_jsonl(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _extract_content_from_response(data: Dict[str, Any]) -> str:
    """OpenAI / LM Studio API レスポンスから内容抽出"""
    try:
        return data["choices"][0]["message"]["content"]
    except Exception:
        return json.dumps(data, ensure_ascii=False)


def call_llm(
    prompt: str,
    model: str = "phi-2",
    temperature: float = 0.2,
    *,
    mini_name: str = "llm_client",
    api_url: str = "http://localhost:1234/v1/chat/completions",
    api_key: Optional[str] = None,
    timeout_sec: int = 60,
) -> str:

    # モード
    try:
        safe_mode = is_safe_mode()
    except Exception:
        safe_mode = False

    mode_label = "SAFE" if safe_mode else "ADAPTIVE"

    # LM Studio は API KEY が不要
    if not api_key:
        api_key = "lm-studio"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    # 🚨 **stop=[] を必ず付与（最重要）**
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "stop": [],
    }

    # API 呼び出し
    start_time = time.time()
    success = False
    last_error = None

    for attempt in range(1, 3):
        try:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(api_url, data=body, headers=headers, method="POST")

            with urllib.request.urlopen(req, timeout=timeout_sec) as response:
                raw = response.read().decode("utf-8")
                data = json.loads(raw)

            text = _extract_content_from_response(data)
            success = True
            break

        except Exception as e:
            last_error = e
            time.sleep(0.5)

    if not success:
        raise RuntimeError(f"LLM呼び出し失敗: {last_error}")

    latency_ms = round((time.time() - start_time) * 1000, 1)

    log_record = {
        "event": "llm_call",
        "time": datetime.now().isoformat(timespec="seconds"),
        "data": {
            "mode": mode_label,
            "mini_name": mini_name,
            "model": model,
            "temperature": temperature,
            "latency_ms": latency_ms,
            "success": True,
            "stop_forced": True,
        },
    }

    try:
        _append_jsonl(POLICY_LOG_PATH, log_record)
    except:
        pass

    return text
