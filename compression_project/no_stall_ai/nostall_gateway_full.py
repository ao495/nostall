"""NoStall Full Natural-Language Gateway (Mini-chain pipeline).

This module accepts a natural-language instruction and routes it through:
IntentMini -> StructureMini -> SplitMini -> LocalLLMRunner -> MergeMini -> StyleMini

External dependency: requests
Python: 3.10+
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


BASE_DIR = Path(".nostall")
DEFAULT_LOG_PATH = BASE_DIR / "gateway.log"
KERNEL_STATE_PATH = Path("C:/Users/kuron/Desktop/gemini_test/compression_project/no_stall_ai/nostall_os/state/learning_state.json")
PARALLEL_LATEST_PATH = Path(
    "C:/Users/kuron/Desktop/gemini_test/compression_project/no_stall_ai/nostall_os/parallel_logs/parallel_latest.json"
)

OLLAMA_API_BASE = os.environ.get("OLLAMA_API_BASE", "http://localhost:11434")
OLLAMA_GENERATE_URL = f"{OLLAMA_API_BASE.rstrip('/')}/api/generate"

LOCAL_MODEL_PRIORITY = ["phi3", "gemma", "llama"]
DEFAULT_TIMEOUT_SECONDS = 30

# Optional cloud fallback (best-effort). If unset, gateway will still work local-only.
CLOUD_PROVIDERS = [
    {"name": "claude", "url": os.environ.get("CLAUDE_URL"), "api_key": os.environ.get("CLAUDE_API_KEY")},
    {"name": "gpt", "url": os.environ.get("GPT_URL"), "api_key": os.environ.get("GPT_API_KEY")},
]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def append_log(message: str, log_path: Path = DEFAULT_LOG_PATH) -> None:
    """Append-only log; also safe for long-running usage."""
    try:
        _ensure_parent(log_path)
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(f"[{_utc_now_iso()}] {message}\n")
    except Exception:
        # Logging should never break core execution.
        pass


def safe_json_dumps(obj: Any) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return str(obj)


def extract_code_blocks(text: str) -> List[str]:
    blocks = []
    for match in re.finditer(r"```(?:[a-zA-Z0-9_+-]+)?\s*\n(.*?)```", text, re.DOTALL):
        code = match.group(1).strip("\n")
        if code.strip():
            blocks.append(code)
    return blocks


def extract_bullet_goals(text: str) -> List[str]:
    goals: List[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(("-", "*", "・")):
            item = line.lstrip("-*・").strip()
            if item:
                goals.append(item)
                continue
        if re.match(r"^\d+[.)]\s+", line):
            goals.append(re.sub(r"^\d+[.)]\s+", "", line).strip())
    return goals


def extract_entities(text: str) -> List[str]:
    entities: List[str] = []
    for ext in ("py", "js", "ts", "json", "md", "yaml", "yml", "toml"):
        for match in re.finditer(rf"\b[\w.\-/\\]+\.(?:{ext})\b", text):
            entities.append(match.group(0))
    for match in re.finditer(r"\b[A-Za-z_][A-Za-z0-9_]{1,64}\s*\(", text):
        name = match.group(0).split("(")[0].strip()
        if name and name not in entities:
            entities.append(name)
    deduped: List[str] = []
    seen = set()
    for e in entities:
        if e not in seen:
            deduped.append(e)
            seen.add(e)
    return deduped[:30]


def extract_constraints(text: str) -> List[str]:
    patterns = [
        r"必ず[^\n。]*",
        r"禁止[^\n。]*",
        r"(?:(?:JSON|json)\s*のみ[^\n。]*)",
        r"(?:(?:Return|Output)\s+only[^\n.]*)",
        r"タイムアウト[^\n。]*",
        r"外部依存[^\n。]*",
        r"例外処理[^\n。]*",
    ]
    found: List[str] = []
    for pat in patterns:
        for match in re.finditer(pat, text):
            s = match.group(0).strip()
            if s and s not in found:
                found.append(s)
    return found[:20]


def classify_task_type(text: str) -> str:
    lowered = text.lower()
    if any(k in text for k in ("修正", "バグ", "エラー", "直して", "修復")) or "fix" in lowered:
        return "CodeFix"
    if any(k in text for k in ("説明", "解説", "なぜ", "どうして")) or "explain" in lowered:
        return "Explanation"
    if any(k in text for k in ("要約", "まとめ", "サマリ", "要点")) or "summarize" in lowered:
        return "Summarize"
    return "GeneralTask"


@dataclass
class MiniResult:
    data: Any
    errors: List[str]


class IntentMini:
    """Lightweight intent extraction for stable routing."""

    def run(self, text: str) -> MiniResult:
        errors: List[str] = []
        try:
            code_blocks = extract_code_blocks(text)
            task_type = classify_task_type(text)
            goals = extract_bullet_goals(text)
            if not goals:
                first = text.strip().splitlines()[0].strip() if text.strip() else ""
                if first:
                    goals = [first[:200]]
            entities = extract_entities(text)
            constraints = extract_constraints(text)
            data = {
                "task_type": task_type,
                "goals": goals,
                "entities": entities,
                "constraints": constraints,
                "code_blocks": code_blocks,
            }
            return MiniResult(data=data, errors=errors)
        except Exception as exc:
            errors.append(str(exc))
            return MiniResult(data={"task_type": "GeneralTask", "goals": [], "entities": [], "constraints": []}, errors=errors)


class StructureMini:
    """Convert intent output into an LLM-friendly structure."""

    def run(self, text: str, intent: Dict[str, Any]) -> MiniResult:
        errors: List[str] = []
        try:
            task_type = intent.get("task_type", "GeneralTask")
            code_blocks: List[str] = intent.get("code_blocks") or []
            code = code_blocks[0] if code_blocks else ""
            if task_type == "CodeFix":
                task = "CodeAnalysisAndRefactor"
                expected = ["issues", "improved_code", "design_suggestions"]
            elif task_type == "Explanation":
                task = "Explanation"
                expected = ["improved_text", "design_suggestions"]
            elif task_type == "Summarize":
                task = "Summarize"
                expected = ["improved_text"]
            else:
                task = "GeneralTask"
                expected = ["improved_text", "design_suggestions"]
            data = {
                "task": task,
                "inputs": {"text": text, "code": code},
                "expected_outputs": expected,
                "intent": {
                    "task_type": task_type,
                    "goals": intent.get("goals", []),
                    "entities": intent.get("entities", []),
                    "constraints": intent.get("constraints", []),
                },
            }
            return MiniResult(data=data, errors=errors)
        except Exception as exc:
            errors.append(str(exc))
            return MiniResult(data={"task": "GeneralTask", "inputs": {"text": text, "code": ""}, "expected_outputs": ["improved_text"]}, errors=errors)


class SplitMini:
    """Split multi-output work into single-purpose subtasks."""

    OUTPUT_TO_SUBTASK = {
        "issues": "extract_issues",
        "improved_text": "improve_text",
        "improved_code": "improve_code",
        "design_suggestions": "design_advice",
    }

    def run(self, structured: Dict[str, Any]) -> MiniResult:
        errors: List[str] = []
        try:
            expected: List[str] = structured.get("expected_outputs") or []
            tasks: List[Dict[str, Any]] = []
            for output in expected:
                subtask = self.OUTPUT_TO_SUBTASK.get(output, f"produce_{output}")
                tasks.append(
                    {
                        "subtask": subtask,
                        "input": structured.get("inputs", {}),
                        "intent": structured.get("intent", {}),
                        "output_key": output,
                    }
                )
            if not tasks:
                tasks = [{"subtask": "general", "input": structured.get("inputs", {}), "intent": structured.get("intent", {}), "output_key": "improved_text"}]
            return MiniResult(data=tasks, errors=errors)
        except Exception as exc:
            errors.append(str(exc))
            return MiniResult(data=[], errors=errors)


def build_subtask_prompt(subtask: Dict[str, Any]) -> str:
    output_key = subtask.get("output_key", "")
    intent = subtask.get("intent", {}) or {}
    inputs = subtask.get("input", {}) or {}
    text = inputs.get("text", "")
    code = inputs.get("code", "")
    constraints = intent.get("constraints", [])

    parts = [
        "You are a local NoStall worker. Do exactly ONE deliverable.",
        f"Deliverable: {output_key} ({subtask.get('subtask')})",
        "Constraints: " + ("; ".join(constraints) if constraints else "none"),
        "Input text:",
        text.strip(),
    ]
    if code.strip():
        parts.append("Input code:")
        parts.append(code.strip())
    parts.append("Output requirements:")
    if output_key == "issues":
        parts.append("List concrete issues as bullet points.")
    elif output_key == "improved_code":
        parts.append("Return only the improved code. No explanation.")
    elif output_key == "improved_text":
        parts.append("Return an improved concise text. No extra sections.")
    elif output_key == "design_suggestions":
        parts.append("Return practical design suggestions as bullet points.")
    else:
        parts.append("Return the requested result plainly.")
    return "\n".join([p for p in parts if p])


# ------------------------------------------------------------
# LocalLLMRunner（Ollama 呼び出し版 / 完全動作）
# ------------------------------------------------------------
import requests


class UnifiedModelInterface:
    """
    統一されたLLM実行インターフェイス。
    local / cloud を同一APIで呼び出す。
    """

    def __init__(self, model: str = "phi3", api_base: str = "http://localhost:11434"):
        self.model = model
        # Ensure api_base doesn't have trailing /api suffix (call_ollama will add /api/generate)
        self.api_base = api_base.rstrip("/")

    def call_ollama(self, prompt: str) -> str:
        """
        Ollama API にプロンプトを送信して応答を受け取る。
        """
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "max_tokens": 512,
        }
        try:
            # Ensure /api/generate path is correctly constructed
            url = f"{self.api_base}/api/generate" if not self.api_base.endswith("/api") else f"{self.api_base}/generate"
            response = requests.post(url, json=payload, timeout=40)
            response.raise_for_status()
            data = response.json()
            return (
                data.get("response")
                or data.get("results", [{}])[0].get("content")
                or data.get("text")
                or ""
            )
        except Exception as exc:
            return f"[local_llm_error:{self.model}] {exc}"

    def call_cloud(self, prompt: str) -> str:
        """Cloud fallback via queue engine providers."""
        try:
            from nostall_queue_engine import cloud_fallback

            provider_hint = os.environ.get("NOSTALL_CLOUD_PROVIDER", "").strip()
            result, _provider = cloud_fallback(prompt, metadata={"source": "unified", "provider": provider_hint})
            return str(result)
        except Exception as exc:
            return f"[cloud_error] {exc}"

    def __call__(self, text: str) -> str:
        """Mini chain の一部として呼び出される。"""
        route_mode = os.environ.get("NOSTALL_ROUTE_MODE", "").strip().lower()
        if route_mode in ("codex", "quality"):
            return self.call_cloud(text)
        return self.call_ollama(text)


def choose_model(api_base: str, log_path: Path = DEFAULT_LOG_PATH) -> Optional[str]:
    """Pick the first local model that can respond to a lightweight ping."""
    append_log("choose_model start", log_path=log_path)
    available_models: List[str] = []
    try:
        tags = requests.get(f"{api_base.rstrip('/')}/tags", timeout=5).json()
        available_models = [m.get("name", "") for m in (tags.get("models") or []) if m.get("name")]
    except Exception as exc:
        append_log(f"choose_model tags fetch failed: {exc}", log_path=log_path)

    def resolve(requested: str) -> Optional[str]:
        if not available_models:
            return requested
        if requested in available_models:
            return requested
        # Exact prefix/alias match (e.g., gemma -> gemma3:4b, llama -> llama3.2:latest)
        matches = [m for m in available_models if m == requested or m.startswith(f"{requested}:") or m.startswith(requested)]
        if not matches:
            matches = [m for m in available_models if m.split(":", 1)[0] == requested]
        if not matches:
            return None
        for m in matches:
            if m.endswith(":latest"):
                return m
        return matches[0]

    for model in ["phi3", "gemma", "llama"]:
        try:
            resolved = resolve(model)
            if not resolved:
                append_log(f"choose_model no_match alias={model}", log_path=log_path)
                continue
            runner = LocalLLMRunner(model=resolved, api_base=api_base)
            result = runner("ping")
            if result and not result.startswith("[local_llm_error:"):
                append_log(f"choose_model ok alias={model} model={resolved}", log_path=log_path)
                return resolved
            append_log(
                f"choose_model fail alias={model} model={resolved} result={str(result)[:80]}",
                log_path=log_path,
            )
        except Exception as exc:
            append_log(f"choose_model error alias={model}: {exc}", log_path=log_path)
    return None


class MergeMini:
    """Merge partial results into a coherent structured output."""

    _SENTENCE_END = ("。", "!", "?", "！", "？")

    def _fix_sentence_end(self, text: str) -> str:
        s = text.strip()
        if not s:
            return ""
        return s if s.endswith(self._SENTENCE_END) else f"{s}。"

    def run(self, llm_results: List[Dict[str, Any]]) -> MiniResult:
        errors: List[str] = []
        try:
            ok_outputs: List[str] = []
            for item in llm_results:
                if item.get("status") != "ok":
                    continue
                output = (item.get("output") or "").strip()
                if output:
                    ok_outputs.append(output)
            merged = "\n".join(ok_outputs).strip()
            merged = self._fix_sentence_end(merged) if merged else ""
            return MiniResult(data={"merged_text": merged, "items": llm_results}, errors=errors)
        except Exception as exc:
            errors.append(str(exc))
            return MiniResult(data={"merged_text": "", "items": llm_results}, errors=errors)


class StyleMini:
    """Format structured output into 'natural language for 師匠'."""

    def _normalize_text(self, text: str) -> str:
        s = text.strip()
        s = re.sub(r"\r\n?", "\n", s)
        # Make output safer for the default Windows console encoding (cp932).
        if os.name == "nt":
            try:
                s.encode("cp932")
            except UnicodeEncodeError:
                s = s.encode("cp932", errors="replace").decode("cp932")
        return s

    def run(self, merged: Dict[str, Any]) -> MiniResult:
        errors: List[str] = []
        try:
            merged_text = self._normalize_text(merged.get("merged_text", ""))
            if not merged_text:
                return MiniResult(
                    data="結果が空でした。入力を短くするか、目的を1つに絞って再実行してください。\n",
                    errors=errors,
                )
            return MiniResult(data=merged_text.strip() + "\n", errors=errors)
        except Exception as exc:
            errors.append(str(exc))
            return MiniResult(data="処理中にエラーが発生しました。入力を簡略化して再実行してください。\n", errors=errors)


def build_history_context(text: str, history: Optional[List[Dict[str, Any]]]) -> str:
    if not history:
        return text
    context_lines: List[str] = []
    use_history = history
    if history:
        last = history[-1]
        if isinstance(last, dict):
            last_role = str(last.get("role") or "")
            last_text = str(last.get("text") or "")
            if last_role == "user" and last_text == text:
                use_history = history[:-1]
    for item in use_history:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "")
        msg_text = str(item.get("text") or "")
        if not msg_text:
            continue
        label = "ユーザー" if role == "user" else "アシスタント" if role == "assistant" else role
        context_lines.append(f"{label}: {msg_text}")
    if not context_lines:
        return text
    context = "\n".join(context_lines)
    return f"過去の会話:\n{context}\n\n最新のユーザー入力:\n{text}"


def _load_kernel_state() -> Dict[str, Any]:
    try:
        if KERNEL_STATE_PATH.exists():
            return json.loads(KERNEL_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _save_kernel_state(state: Dict[str, Any]) -> None:
    try:
        KERNEL_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        merged = {}
        if KERNEL_STATE_PATH.exists():
            try:
                existing = json.loads(KERNEL_STATE_PATH.read_text(encoding="utf-8"))
                if isinstance(existing, dict):
                    merged.update(existing)
            except Exception:
                pass
        for key, value in state.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                updated = dict(merged[key])
                updated.update(value)
                merged[key] = updated
            else:
                merged[key] = value
        KERNEL_STATE_PATH.write_text(
            json.dumps(merged, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def _load_parallel_latest() -> Dict[str, Any]:
    try:
        if PARALLEL_LATEST_PATH.exists():
            return json.loads(PARALLEL_LATEST_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _kernel_route(state: Dict[str, Any]) -> Dict[str, str]:
    mode = ""
    nav_intensity = float(state.get("nav_intensity", 0.5))
    mini_registry = state.get("mini_registry", {})
    if isinstance(mini_registry, dict):
        if "risk_guard" in mini_registry:
            mode = "quality"
    world_kernel = state.get("world_kernel", {})
    concept_boost = 0.0
    if isinstance(world_kernel, dict):
        concepts = world_kernel.get("concepts", {})
        if isinstance(concepts, dict):
            for name, entry in concepts.items():
                if not isinstance(entry, dict):
                    continue
                heat = float(entry.get("heat", 0.0))
                if heat >= 0.6 and name in ("ambiguity", "drift", "conflict", "error"):
                    concept_boost += 0.1
    if not mode:
        if nav_intensity + concept_boost >= 0.7:
            mode = "quality"
        elif nav_intensity <= 0.4:
            mode = "speed"
        else:
            weights = state.get("kernel_route_weights", {})
            if isinstance(weights, dict) and weights:
                mode = max(weights.keys(), key=lambda k: float(weights.get(k, 0.0)))
            else:
                mode = "hybrid"
    reason = {
        "nav_intensity": nav_intensity,
        "concept_boost": concept_boost,
        "risk_guard": isinstance(mini_registry, dict) and "risk_guard" in mini_registry,
        "weights": state.get("kernel_route_weights", {}),
    }
    return {"mode": mode, "parallel": "1", "reason": reason}


def _select_model(text: str, state: Dict[str, Any]) -> Dict[str, str]:
    lowered = text.lower()
    task_type = "general"
    if any(k in lowered for k in ("error", "exception", "stack", "trace", "バグ", "修正")):
        task_type = "debug"
    elif any(k in lowered for k in ("refactor", "format", "lint", "コード", "function", "class", "```")):
        task_type = "coding"
    elif any(k in lowered for k in ("analysis", "比較", "理由", "なぜ")):
        task_type = "analysis"
    elif any(k in lowered for k in ("idea", "creative", "企画", "コピー")):
        task_type = "creative"

    nav_intensity = float(state.get("nav_intensity", 0.5))
    sigma_pred = float(state.get("sync_sigma_pred_eq_v2", state.get("sync_sigma_pred", 0.0)))
    local_model = "phi3"
    cloud_provider = "gpt"
    if task_type in ("coding", "debug"):
        local_model = "phi3"
        cloud_provider = "gpt"
    elif task_type == "analysis":
        local_model = "gemma"
        cloud_provider = "claude"
    elif task_type == "creative":
        local_model = "llama"
        cloud_provider = "claude"
    if nav_intensity >= 0.7 or sigma_pred < 0.6:
        cloud_provider = "claude"
    return {"local_model": local_model, "cloud_provider": cloud_provider, "task_type": task_type}


def run_gateway(
    text: str,
    history: Optional[List[Dict[str, Any]]] = None,
    preferred_model: Optional[str] = None,
) -> str:
    """External API: run the full gateway pipeline and return a natural-language answer."""
    if isinstance(history, str) and preferred_model is None:
        preferred_model = history
        history = None
    input_text = build_history_context(text, history)
    log_path = Path(os.environ.get("NOSTALL_GATEWAY_LOG", str(DEFAULT_LOG_PATH)))
    append_log("run_gateway started", log_path=log_path)
    kernel_state = _load_kernel_state()
    kernel_route = _kernel_route(kernel_state)
    model_plan = _select_model(text, kernel_state)
    env_mode_key = "NOSTALL_ROUTE_MODE"
    env_parallel_key = "NOSTALL_PARALLEL_PHASE"
    env_local_model_key = "NOSTALL_LOCAL_MODEL"
    env_cloud_provider_key = "NOSTALL_CLOUD_PROVIDER"
    prev_mode = os.environ.get(env_mode_key)
    prev_parallel = os.environ.get(env_parallel_key)
    prev_local = os.environ.get(env_local_model_key)
    prev_cloud = os.environ.get(env_cloud_provider_key)
    if not prev_mode and kernel_route.get("mode"):
        os.environ[env_mode_key] = kernel_route["mode"]
    if prev_parallel is None and kernel_route.get("parallel"):
        os.environ[env_parallel_key] = kernel_route["parallel"]
    if prev_local is None and model_plan.get("local_model"):
        os.environ[env_local_model_key] = model_plan["local_model"]
    if prev_cloud is None and model_plan.get("cloud_provider"):
        os.environ[env_cloud_provider_key] = model_plan["cloud_provider"]

    # Persist routing decision for UI visibility
    kernel_state["kernel_route_last"] = {
        "timestamp": _utc_now_iso(),
        "mode": kernel_route.get("mode", ""),
        "parallel": kernel_route.get("parallel", ""),
        "reason": kernel_route.get("reason", {}),
        "model_plan": model_plan,
    }
    _save_kernel_state(kernel_state)

    def _update_kernel_learning(route_mode: str, source: str) -> None:
        state = _load_kernel_state()
        latest = _load_parallel_latest()
        sync_sigma = float(latest.get("sync_sigma", 0.0))
        sync_score = float(latest.get("sync_score", 0.0))
        stats = state.get("kernel_route_stats", {})
        if not isinstance(stats, dict):
            stats = {}
        entry = stats.get(route_mode, {"count": 0, "avg_sigma": 0.0, "avg_sync": 0.0, "success": 0})
        entry["count"] = int(entry.get("count", 0)) + 1
        entry["avg_sigma"] = entry.get("avg_sigma", 0.0) * 0.9 + sync_sigma * 0.1
        entry["avg_sync"] = entry.get("avg_sync", 0.0) * 0.9 + sync_score * 0.1
        if sync_sigma >= 0.75:
            entry["success"] = int(entry.get("success", 0)) + 1
        stats[route_mode] = entry
        state["kernel_route_stats"] = stats
        weights = state.get("kernel_route_weights", {})
        if not isinstance(weights, dict):
            weights = {}
        base = float(weights.get(route_mode, 1.0))
        weights[route_mode] = base * 0.9 + (0.5 + sync_sigma) * 0.1
        state["kernel_route_weights"] = weights
        history = state.get("kernel_route_history", [])
        if not isinstance(history, list):
            history = []
        history.append(
            {
                "timestamp": _utc_now_iso(),
                "mode": route_mode,
                "source": source,
                "sync_sigma": sync_sigma,
                "sync_score": sync_score,
            }
        )
        state["kernel_route_history"] = history[-80:]
        _save_kernel_state(state)

    def _finalize(result: str, source: str) -> str:
        route_mode = os.environ.get("NOSTALL_ROUTE_MODE", "hybrid")
        _update_kernel_learning(route_mode, source)
        return result

    try:
        if os.environ.get("NOSTALL_PARALLEL_PHASE") == "1":
            try:
                from nostall_parallel_runner import run_parallel_phase

                result = run_parallel_phase(text, history=history)
                if result:
                    return _finalize(result, "parallel")
            except Exception as exc:
                append_log(f"parallel phase failed; continuing: {exc}", log_path=log_path)

            # Quality Improvement Loop (QIL): try an automatic improvement cycle first.
            # Drop-in safe: any failure falls back to Commander delegation and then legacy pipeline.
            try:
                from nostall_quality_loop import QualityImprovementLoop

                append_log("QIL attempt start", log_path=log_path)
                result = QualityImprovementLoop(max_cycles=3, log_path=log_path).run_cycle(input_text)
                final_answer = (result.get("final_answer") or "").strip()
                if final_answer and not final_answer.startswith("[local_llm_error"):
                    append_log("QIL attempt ok", log_path=log_path)
                    return _finalize(final_answer + "\n", "qil")
                append_log("QIL attempt produced empty answer; continuing", log_path=log_path)
            except Exception as exc:
                append_log(f"QIL attempt failed; continuing: {exc}", log_path=log_path)

            # Delegate orchestration to Commander (control plane). Keep a fail-soft fallback
            # to the legacy in-module pipeline in case Commander can't be imported.
            try:
                append_log("Commander delegation start", log_path=log_path)
                from nostall_commander import Commander

                result = Commander().run(input_text)
                append_log("Commander delegation ok", log_path=log_path)
                return _finalize(result, "commander")
            except Exception as exc:
                append_log(f"Commander delegation failed, falling back to legacy pipeline: {exc}", log_path=log_path)
        intent_mini = IntentMini()
        structure_mini = StructureMini()
        split_mini = SplitMini()
        # Keep api_base without /api suffix - call_ollama will add /api/generate
        api_base = os.environ.get("OLLAMA_API_BASE", "http://localhost:11434").rstrip("/")
        
        # Prioritize NOSTALL_LOCAL_MODEL env var if set (ensures local model is used)
        model = os.environ.get("NOSTALL_LOCAL_MODEL", "").strip()
        if not model:
            model = choose_model(api_base=api_base, log_path=log_path)
        if not model:
            model = "phi3"
        append_log(f"selected_model: {model} (local_override={bool(os.environ.get('NOSTALL_LOCAL_MODEL'))}) api_base={api_base}", log_path=log_path)
        runner = UnifiedModelInterface(model=model, api_base=api_base)
        merge_mini = MergeMini()
        style_mini = StyleMini()

        try:
            intent_res = intent_mini.run(input_text)
            append_log(f"intent: errors={len(intent_res.errors)}", log_path=log_path)

            structured_res = structure_mini.run(text=input_text, intent=intent_res.data)
            append_log(f"structure: errors={len(structured_res.errors)}", log_path=log_path)

            split_res = split_mini.run(structured=structured_res.data)
            append_log(f"split: subtasks={len(split_res.data)} errors={len(split_res.errors)}", log_path=log_path)

            llm_results: List[Dict[str, Any]] = []
            for subtask in split_res.data:
                try:
                    append_log(f"subtask start: {subtask.get('subtask')} key={subtask.get('output_key')}", log_path=log_path)
                    subtask_prompt = build_subtask_prompt(subtask)
                    if runner is None:
                        append_log("subtask no_model_available", log_path=log_path)
                        result = ""
                    else:
                        result = runner(subtask_prompt)

                    raw = result

                    if isinstance(raw, dict):
                        raw = (
                            raw.get("response")
                            or raw.get("text")
                            or raw.get("generated")
                            or raw.get("content")
                            or raw.get("message", {}).get("content")
                            or json.dumps(raw, ensure_ascii=False)
                        )

                    raw = str(raw).strip() if raw is not None else None

                    if raw is None:
                        append_log(
                            f"subtask status=error subtask={subtask.get('subtask')} result=null",
                            log_path=log_path,
                        )
                        llm_results.append(
                            {
                                "subtask": subtask.get("subtask"),
                                "status": "error",
                                "output": "",
                            }
                        )
                        continue

                    if raw == "":
                        append_log(
                            f"subtask status=ok subtask={subtask.get('subtask')} out_len=0 (whitespace)",
                            log_path=log_path,
                        )
                    elif raw.startswith("[local_llm_error") and len(raw) < 120:
                        append_log(
                            f"subtask status=error subtask={subtask.get('subtask')} result=local_error",
                            log_path=log_path,
                        )
                        llm_results.append(
                            {
                                "subtask": subtask.get("subtask"),
                                "status": "error",
                                "output": "",
                            }
                        )
                        continue
                    else:
                        append_log(
                            f"subtask status=ok subtask={subtask.get('subtask')} out_len={len(raw)}",
                            log_path=log_path,
                        )

                    llm_results.append(
                        {
                            "subtask": subtask.get("subtask"),
                            "output_key": subtask.get("output_key"),
                            "status": "ok",
                            "output": raw,
                        }
                    )
                except Exception as exc:
                    append_log(f"subtask error subtask={subtask.get('subtask')}: {exc}", log_path=log_path)
                    llm_results.append(
                        {
                            "subtask": subtask.get("subtask"),
                            "status": "error",
                            "output": "",
                        }
                    )
            append_log(f"local_runner: results={len(llm_results)}", log_path=log_path)

            merged_res = merge_mini.run(llm_results=llm_results)
            append_log(f"merge: errors={len(merged_res.errors)}", log_path=log_path)

            styled_res = style_mini.run(merged=merged_res.data)
            append_log(f"style: errors={len(styled_res.errors)}", log_path=log_path)

            return _finalize(str(styled_res.data), "legacy")
        except Exception as exc:
            append_log(f"gateway fatal error: {exc}", log_path=log_path)
            return _finalize("処理中にエラーが発生しました。入力を短くして再実行してください。\n", "error")


    finally:
        if prev_mode is None:
            os.environ.pop(env_mode_key, None)
        else:
            os.environ[env_mode_key] = prev_mode
        if prev_parallel is None:
            os.environ.pop(env_parallel_key, None)
        else:
            os.environ[env_parallel_key] = prev_parallel
        if prev_local is None:
            os.environ.pop(env_local_model_key, None)
        else:
            os.environ[env_local_model_key] = prev_local
        if prev_cloud is None:
            os.environ.pop(env_cloud_provider_key, None)
        else:
            os.environ[env_cloud_provider_key] = prev_cloud


def _cli() -> int:
    import sys

    if len(sys.argv) >= 2:
        text = " ".join(sys.argv[1:])
    else:
        text = sys.stdin.read()
    output = run_gateway(text)
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
