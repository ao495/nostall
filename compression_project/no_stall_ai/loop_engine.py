"""NoStall 永続ループエンジン。

input_queue/ の task_*.json を監視し、run_gateway で処理して output_queue に出力する。
"""
from __future__ import annotations

import json
import os
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

BASE_DIR = Path("C:/Users/kuron/Desktop/gemini_test/compression_project/no_stall_ai/nostall_os")
INPUT_DIR = BASE_DIR / "input_queue"
OUTPUT_DIR = BASE_DIR / "output_queue"
PROCESSED_DIR = BASE_DIR / "processed"
CHAT_THREADS_DIR = BASE_DIR / "chat_threads"
STATE_DIR = BASE_DIR / "state"
LEARNING_STATE_PATH = STATE_DIR / "learning_state.json"
LOG_PATH = Path("loop_engine.log")
POLL_INTERVAL_SECONDS = 1.0


def ensure_directories() -> None:
    for path in (INPUT_DIR, OUTPUT_DIR, PROCESSED_DIR, CHAT_THREADS_DIR):
        path.mkdir(parents=True, exist_ok=True)


def append_log(message: str) -> None:
    timestamp = datetime.now().isoformat()
    try:
        with LOG_PATH.open("a", encoding="utf-8") as stream:
            stream.write(f"[{timestamp}] {message}\n")
    except Exception:
        # ログ書き込みは失敗しても処理を止めない。
        pass


def read_task_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        raw = path.read_text(encoding="utf-8").strip()
        if not raw:
            raise ValueError("empty json")
        return json.loads(raw)
    except Exception as exc:
        append_log(f"task={path.name} status=error reason=json_decode_error error={exc}")
        return None


def safe_load_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def safe_write_json(path: Path, payload: Dict[str, Any]) -> None:
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(path)


def write_output_json(task_id: str, payload: Dict[str, Any]) -> None:
    output_path = OUTPUT_DIR / f"task_{task_id}_out.json"
    try:
        safe_write_json(output_path, payload)
    except Exception as exc:
        append_log(f"task={task_id} status=error reason=write_output_failed error={exc}")


def move_to_processed(path: Path, suffix: Optional[str] = None) -> None:
    try:
        name = path.name if not suffix else f"{path.stem}{suffix}{path.suffix}"
        dest = PROCESSED_DIR / name
        if dest.exists():
            dest = PROCESSED_DIR / f"{path.stem}_{int(time.time())}{suffix or ''}{path.suffix}"
        shutil.move(str(path), str(dest))
    except Exception as exc:
        append_log(f"task={path.name} status=error reason=move_failed error={exc}")
        try:
            path.unlink()
        except Exception:
            pass


def load_learning_state() -> Dict[str, Any]:
    try:
        if LEARNING_STATE_PATH.exists():
            return json.loads(LEARNING_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def save_learning_state(state: Dict[str, Any]) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        safe_write_json(LEARNING_STATE_PATH, state)
    except Exception:
        pass


def append_autohint_log(
    task_id: str,
    text: str,
    effective_text: str,
    pre_hint: str,
    thread_id: str,
    mode: str,
) -> None:
    if not pre_hint and not effective_text:
        return
    state = load_learning_state()
    history = state.get("autohint_history", [])
    if not isinstance(history, list):
        history = []
    history.append(
        {
            "timestamp": datetime.now().isoformat(),
            "task_id": task_id,
            "thread_id": thread_id,
            "mode": mode,
            "text": text,
            "effective_text": effective_text,
            "pre_hint": pre_hint,
        }
    )
    state["autohint_history"] = history[-50:]
    save_learning_state(state)


def get_next_task_file() -> Optional[Path]:
    files = sorted(INPUT_DIR.glob("task_*.json"), key=lambda p: p.stat().st_mtime)
    return files[0] if files else None


def load_gateway() -> Optional[callable]:
    try:
        from nostall_gateway_full import run_gateway

        return run_gateway
    except Exception as exc:
        append_log(f"task=system status=error reason=gateway_import_failed error={exc}")
        return None


def load_thread(thread_id: str) -> Dict[str, Any]:
    path = CHAT_THREADS_DIR / f"thread_{thread_id}.json"
    data = safe_load_json(path)
    if not data:
        return {"thread_id": thread_id, "messages": []}
    if data.get("thread_id") != thread_id:
        data["thread_id"] = thread_id
    if not isinstance(data.get("messages"), list):
        data["messages"] = []
    return data


def append_thread_message(thread_id: str, role: str, text: str) -> None:
    try:
        if not thread_id:
            return
        data = load_thread(thread_id)
        messages: List[Dict[str, Any]] = data.get("messages") or []
        messages.append({"role": role, "text": text})
        data["messages"] = messages
        path = CHAT_THREADS_DIR / f"thread_{thread_id}.json"
        safe_write_json(path, data)
    except Exception as exc:
        append_log(f"task={thread_id} status=error reason=thread_update_failed error={exc}")


def _log_pipeline_step(state: Dict[str, Any], step: str, detail: Dict[str, Any]) -> None:
    history = state.get("pipeline_history", [])
    if not isinstance(history, list):
        history = []
    entry = {
        "timestamp": datetime.now().isoformat(),
        "step": step,
        "detail": detail,
    }
    history.append(entry)
    state["pipeline_history"] = history[-60:]


def _clamp(value: float, min_value: float = 0.0, max_value: float = 1.0) -> float:
    try:
        numeric = float(value)
    except Exception:
        return min_value
    return max(min_value, min(max_value, numeric))


def _auto_pipeline_sequence(
    state: Dict[str, Any],
    task_id: str,
    text: str,
    effective_text: str,
    history: Optional[List[Dict[str, Any]]],
    mode: str,
    run_gateway_func: Optional[callable],
) -> Dict[str, Any]:
    try:
        from nostall_parallel_runner import run_auto_pipeline

        return run_auto_pipeline(
            state=state,
            task_id=task_id,
            text=text,
            effective_text=effective_text,
            history=history,
            mode=mode,
            run_gateway_func=run_gateway_func,
            log_step=lambda step, detail: _log_pipeline_step(state, step, detail),
        )
    except Exception as exc:
        _log_pipeline_step(
            state,
            "pipeline_error",
            {"task_id": task_id, "error": str(exc)},
        )
        return {"status": "error", "result": "", "error": str(exc)}


def _compute_pipeline_context(text: str, history: Optional[List[Dict[str, Any]]]) -> Dict[str, Any]:
    try:
        from nostall_parallel_runner import _semantic_vector, _context_synchronizer

        semantic_vec = _semantic_vector(text)
        state = safe_load_json(LEARNING_STATE_PATH) or {}
        context = _context_synchronizer(
            text,
            history,
            semantic_vec,
            state.get("latest_sync_field", {}),
            state.get("meta_reasoning_last", {}),
            float(state.get("sync_sigma_pred", 0.0)),
            float(state.get("drift", 0.0)),
            state.get("kernel_route_last", {}).get("mode", ""),
            state.get("model_kernel_last", {}).get("model_tag", ""),
        )
        return context
    except Exception:
        return {}


def _stability_precheck(context: Dict[str, Any]) -> bool:
    return context.get("stability_hint", 1.0) >= 0.45


def _drift_prediction(context: Dict[str, Any]) -> float:
    return context.get("predicted_drift", 0.0)


def should_self_evaluate(state: Dict[str, Any]) -> bool:
    counter = state.get("pipeline_counter", 0)
    state["pipeline_counter"] = counter + 1
    return state["pipeline_counter"] % 5 == 0


def compute_self_evaluation(state: Dict[str, Any]) -> Dict[str, Any]:
    sigma = float(state.get("sync_sigma_pred", 0.0))
    vector = (state.get("sync_vector_history") or [0])[-1]
    drift = float(state.get("drift", 0.0))
    mini_coord = state.get("mini_coordination", {}).get("scores", {})
    stability = 1.0 - min(1.0, abs(0.5 - sigma) * 2 + drift * 0.5)
    suggestions = []
    if drift > 0.4:
        suggestions.append("lower_drift_threshold")
    if stability < 0.45:
        suggestions.append("increase_clarity")
    if mini_coord and max(mini_coord.values()) < 0.2:
        suggestions.append("boost_mini_injections")
    return {
        "timestamp": datetime.now().isoformat(),
        "sigma": sigma,
        "drift": drift,
        "stability": _clamp(stability),
        "minis": mini_coord,
        "suggestions": suggestions,
    }


def process_task(path: Path, run_gateway_func: Optional[callable]) -> None:
    payload = read_task_json(path)
    if payload is None:
        move_to_processed(path, suffix=".invalid")
        return

    task_id = str(payload.get("id") or path.stem.replace("task_", ""))
    text = payload.get("text")
    effective_text = payload.get("effective_text")
    pre_hint = str(payload.get("pre_hint") or "")
    thread_id = str(payload.get("thread_id") or "")
    history = payload.get("history")
    mode = str(payload.get("mode") or "").strip().lower()
    if not isinstance(history, list):
        history = None

    if not task_id or text is None:
        append_log(f"task={task_id or path.name} status=error reason=missing_fields")
        write_output_json(
            task_id or path.stem,
            {
                "id": task_id,
                "text": text,
                "thread_id": thread_id,
                "status": "error",
                "result": "",
                "error": "missing_fields",
            },
        )
        move_to_processed(path, suffix=".invalid")
        return

    state = load_learning_state()
    pipeline_result = _auto_pipeline_sequence(
        state=state,
        task_id=task_id,
        text=str(text or ""),
        effective_text=str(effective_text or ""),
        history=history,
        mode=mode,
        run_gateway_func=run_gateway_func,
    )

    status = str(pipeline_result.get("status") or "error")
    result = str(pipeline_result.get("result") or "")
    error = str(pipeline_result.get("error") or "")

    write_output_json(
        task_id,
        {
            "id": task_id,
            "text": text,
            "effective_text": effective_text if effective_text else "",
            "pre_hint": pre_hint,
            "thread_id": thread_id,
            "history": history,
            "mode": mode,
            "status": status,
            "result": result,
            "error": error,
        },
    )
    append_autohint_log(
        task_id=task_id,
        text=str(text or ""),
        effective_text=str(effective_text or ""),
        pre_hint=pre_hint,
        thread_id=thread_id,
        mode=mode,
    )
    _log_pipeline_step(
        state,
        "self_correction",
        {"task_id": task_id, "status": status, "error": error},
    )
    if should_self_evaluate(state):
        evaluation = compute_self_evaluation(state)
        state["self_evaluation"] = evaluation
        history = state.get("self_evaluation_history", [])
        if not isinstance(history, list):
            history = []
        history.append(evaluation)
        state["self_evaluation_history"] = history[-20:]
        _log_pipeline_step(state, "self_evaluation", evaluation)
    if thread_id:
        assistant_text = result if result else f"エラー: {error}" if error else ""
        if assistant_text:
            append_thread_message(thread_id, "assistant", assistant_text)
    append_log(f"task={task_id} status={status}")
    _log_pipeline_step(
        state,
        "memory_update",
        {"task_id": task_id, "status": status},
    )
    save_learning_state(state)
    move_to_processed(path)


def main() -> None:
    ensure_directories()
    append_log("loop_engine started")
    run_gateway_func = load_gateway()
    while True:
        try:
            task_file = get_next_task_file()
            if task_file:
                process_task(task_file, run_gateway_func)
        except Exception as exc:
            append_log(f"task=system status=error reason=loop_error error={exc}")
        time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
