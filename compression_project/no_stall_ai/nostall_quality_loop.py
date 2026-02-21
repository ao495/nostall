"""NoStall Quality Improvement Loop (QIL).

This module runs a closed-loop improvement cycle between local LLM inference
and NoStall's Commander evaluation/revision logic.

Constraints:
- Python 3.10+ (compatible with 3.13)
- External dependency: requests (indirectly via LocalLLMRunner in gateway)
- Fully exception-safe: never raises to callers
- Logs append-only to `.nostall/gateway.log`
"""
from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_LOG_PATH = Path(".nostall") / "gateway.log"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sanitize_for_windows_console(text: str) -> str:
    """Avoid cp932 crashes when callers print() results on Windows."""
    s = "" if text is None else str(text)
    if os.name != "nt":
        return s
    try:
        s.encode("cp932")
        return s
    except UnicodeEncodeError:
        return s.encode("cp932", errors="replace").decode("cp932")


def append_gateway_log(message: str, log_path: Path = DEFAULT_LOG_PATH) -> None:
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(f"[{_utc_now_iso()}] {message}\n")
    except Exception:
        pass


def _score_from_quality(quality: str) -> int:
    q = (quality or "").lower()
    if q == "high":
        return 3
    if q == "medium":
        return 2
    return 1


class QualityImprovementLoop:
    def __init__(self, max_cycles: int = 3, log_path: Path = DEFAULT_LOG_PATH) -> None:
        self.max_cycles = max(1, int(max_cycles))
        self.log_path = log_path

    def run_cycle(self, original_prompt: str) -> Dict[str, Any]:
        """Run improvement cycles and return final answer plus history.

        Returns:
          {
            "final_answer": str,
            "history": [
              {"cycle": 1, "prompt": ..., "answer": ..., "critic": ...},
              ...
            ]
          }
        """
        history: List[Dict[str, Any]] = []
        try:
            # Lazy imports to avoid circular imports at module import time.
            from nostall_commander import Commander
            import nostall_gateway_full as gw

            api_base = os.environ.get("OLLAMA_API_BASE", "http://localhost:11434").rstrip("/")
            if not api_base.endswith("/api"):
                api_base = f"{api_base}/api"

            selected_model = gw.choose_model(api_base=api_base, log_path=self.log_path)
            append_gateway_log(
                f"QIL start max_cycles={self.max_cycles} model={selected_model}",
                log_path=self.log_path,
            )

            runner = gw.LocalLLMRunner(model=selected_model or "phi3", api_base=api_base) if selected_model else None
            # Integration rule: QIL-related logs are consolidated into gateway.log.
            commander = Commander(log_path=self.log_path)

            prompt = (original_prompt or "").strip()
            prev_score = 0
            final_answer = ""

            for cycle in range(1, self.max_cycles + 1):
                # 1) Local LLM produces an answer.
                try:
                    if runner is None:
                        answer = ""
                        model_used = None
                    else:
                        model_used = getattr(runner, "model", None)
                        answer = runner(prompt)
                except Exception as exc:
                    answer = f"[local_llm_error:{selected_model}] {exc}"
                    model_used = selected_model

                answer_str = _sanitize_for_windows_console(answer)
                answer_len = len(answer_str)

                # 2-3) Commander evaluates and produces revised prompt (via ReEvalMini).
                try:
                    commander.set_cycle_prompt(prompt)
                    eval_res = commander.evaluate_and_revise(answer_str)
                except Exception as exc:
                    eval_res = {
                        "critic_report": {"quality": "low", "missing": ["commander_error"], "actions": []},
                        "revised_prompt": prompt,
                        "needs_retry": False,
                        "error": str(exc),
                    }

                critic = eval_res.get("critic_report") or {}
                revised_prompt = (eval_res.get("revised_prompt") or "").strip()
                needs_retry = bool(eval_res.get("needs_retry"))

                prompt_hash = hashlib.sha256(revised_prompt.encode("utf-8", errors="ignore")).hexdigest()[:12]
                quality = critic.get("quality", "low")
                missing = critic.get("missing", [])
                actions = critic.get("actions", [])
                score = _score_from_quality(quality) * 10 - len(missing)

                append_gateway_log(
                    " ".join(
                        [
                            f"QIL cycle={cycle}",
                            f"model={model_used}",
                            f"answer_len={answer_len}",
                            f"quality={quality}",
                            f"missing={missing}",
                            f"actions={actions}",
                            f"prompt_hash={prompt_hash}",
                            f"score={score}",
                        ]
                    ),
                    log_path=self.log_path,
                )

                history.append(
                    {
                        "cycle": cycle,
                        "prompt": prompt,
                        "answer": answer_str,
                        "critic": critic,
                        "model": model_used,
                        "score": score,
                    }
                )

                final_answer = answer_str

                # 5) Stop conditions.
                if not needs_retry:
                    append_gateway_log(f"QIL stop cycle={cycle} reason=needs_retry_false", log_path=self.log_path)
                    break
                if score <= prev_score:
                    append_gateway_log(f"QIL stop cycle={cycle} reason=no_improvement", log_path=self.log_path)
                    break
                if not revised_prompt or revised_prompt == prompt:
                    append_gateway_log(f"QIL stop cycle={cycle} reason=no_prompt_change", log_path=self.log_path)
                    break

                prev_score = score
                prompt = revised_prompt

            if not final_answer.strip():
                final_answer = "結果が空でした。入力を短くするか、目的を1つに絞って再実行してください。\n"
            return {"final_answer": final_answer, "history": history}
        except Exception as exc:
            append_gateway_log(f"QIL fatal error: {exc}", log_path=self.log_path)
            return {
                "final_answer": "処理中にエラーが発生しました。入力を短くして再実行してください。\n",
                "history": history,
                "error": str(exc),
            }
