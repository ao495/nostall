"""NoStall Commander: design->execute->validate->re-evaluate control loop.

Commander orchestrates the Mini chain defined in `nostall_gateway_full.py` without
modifying the Minis themselves. This module is intentionally fail-soft: it should
never raise to callers and always return a usable natural-language string.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_LOG_PATH = Path(".nostall") / "commander.log"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_commander_log(message: str, log_path: Path = DEFAULT_LOG_PATH) -> None:
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(f"[{_utc_now_iso()}] {message}\n")
    except Exception:
        pass


@dataclass
class ValidationResult:
    quality: str  # high / medium / low
    missing: List[str]
    actions: List[str]


class IntentLayer:
    """Extract high-level intent/constraints/tone/severity for OS-level control."""

    def parse(self, text: str) -> Dict[str, Any]:
        try:
            raw = (text or "").strip()
            lowered = raw.lower()
            raw_len = len(raw)

            if not raw:
                intent = "empty"
            elif any(k in raw for k in ("要約", "まとめ", "サマリ")) or "summarize" in lowered:
                intent = "summarize"
            elif any(k in raw for k in ("丁寧", "自然", "言い換え", "書き直", "整形")) or "rewrite" in lowered:
                intent = "rewrite"
            elif any(k in raw for k in ("説明", "解説")) or "explain" in lowered:
                intent = "explain"
            elif any(k in raw for k in ("修正", "バグ", "エラー", "直して", "修復")) or "fix" in lowered:
                intent = "codefix"
            else:
                intent = "general"

            tone = "polite" if any(k in raw for k in ("丁寧", "です", "ます")) else "neutral"
            severity = "high" if any(k in lowered for k in ("urgent", "immediately")) or "致命" in raw else "low"

            constraints: List[str] = []
            for pat in (r"必ず[^\n。]*", r"禁止[^\n。]*", r"外部依存[^\n。]*", r"JSON[^\n。]*のみ[^\n。]*"):
                for m in re.finditer(pat, raw):
                    s = m.group(0).strip()
                    if s and s not in constraints:
                        constraints.append(s)

            return {
                "intent": intent,
                "constraints": constraints,
                "tone": tone,
                "severity": severity,
                "input_len": raw_len,
            }
        except Exception as exc:
            return {"intent": "general", "constraints": [], "tone": "neutral", "severity": "low", "error": str(exc)}


class RoleAssignment:
    """Decide which Mini pipeline to run based on parsed intent."""

    def decide(self, intent_info: Dict[str, Any]) -> Dict[str, Any]:
        intent = intent_info.get("intent", "general")
        if intent == "codefix":
            expected_outputs = ["issues", "improved_code", "design_suggestions"]
        elif intent in ("rewrite", "summarize", "empty"):
            expected_outputs = ["improved_text"]
        elif intent == "explain":
            expected_outputs = ["improved_text", "design_suggestions"]
        else:
            expected_outputs = ["improved_text", "design_suggestions"]

        return {
            "intent": intent,
            "expected_outputs": expected_outputs,
            "pipeline": [
                "IntentMini",
                "StructureMini",
                "SplitMini",
                "LocalLLMRunner",
                "MergeMini",
                "StyleMini",
                "CriticMini",
            ],
        }


class PipelineBuilder:
    """Build pipeline objects using Gateway Minis (imported) + Commander-owned minis."""

    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path

    def build(self, role: Dict[str, Any]) -> Dict[str, Any]:
        # Import here to avoid circular imports when gateway delegates to Commander.
        import nostall_gateway_full as gw

        api_base = os.environ.get("OLLAMA_API_BASE", "http://localhost:11434").rstrip("/")
        if not api_base.endswith("/api"):
            api_base = f"{api_base}/api"

        selected_model = gw.choose_model(api_base=api_base, log_path=Path(os.environ.get("NOSTALL_GATEWAY_LOG", str(gw.DEFAULT_LOG_PATH))))
        append_commander_log(f"choose_model={selected_model}", log_path=self.log_path)

        return {
            "gw": gw,
            "api_base": api_base,
            "model": selected_model,
            "intent_mini": gw.IntentMini(),
            "structure_mini": gw.StructureMini(),
            "split_mini": gw.SplitMini(),
            "runner": gw.UnifiedModelInterface(model=selected_model or "phi3", api_base=api_base) if selected_model else None,
            "merge_mini": gw.MergeMini(),
            "style_mini": gw.StyleMini(),
        }


class CriticMini:
    """Fast heuristic critic: returns quality tags and suggested actions."""

    def run(self, output_text: str, intent_info: Dict[str, Any]) -> ValidationResult:
        missing: List[str] = []
        actions: List[str] = []

        text = (output_text or "").strip()
        input_len = int(intent_info.get("input_len", 0) or 0)
        if not text:
            return ValidationResult(quality="low", missing=["content"], actions=["retry_merge", "retry_style"])

        # Very short inputs are inherently ambiguous; force a gentle re-eval pass.
        if input_len > 0 and input_len <= 4:
            missing.append("clarity")
            missing.append("coherence")
            actions.extend(["retry_merge", "retry_style"])

        if "[local_llm_error" in text:
            missing.append("local_llm")
            actions.extend(["retry_style"])

        if not re.search(r"[。.!?！？]$", text):
            missing.append("coherence")
            actions.append("retry_merge")

        if intent_info.get("tone") == "polite":
            # Heuristic: ensure polite tone exists.
            if not re.search(r"(です|ます|ください|お願いします)", text):
                missing.append("politeness")
                actions.append("retry_style")

        # If the output looks like a refusal/irrelevant boilerplate, treat as low quality.
        if re.search(r"\bI can't\b|\bI cannot\b", text, re.IGNORECASE):
            missing.append("relevance")
            actions.append("retry_merge")

        if missing and len(missing) >= 2:
            quality = "low"
        elif missing:
            quality = "medium"
        else:
            quality = "high"

        # De-dupe actions.
        actions = list(dict.fromkeys(actions))
        return ValidationResult(quality=quality, missing=missing, actions=actions)


class ValidationLayer:
    """Validate final output and decide what should be retried."""

    def __init__(self, critic: CriticMini) -> None:
        self.critic = critic

    def evaluate(self, output_text: str, intent_info: Dict[str, Any]) -> Dict[str, Any]:
        try:
            res = self.critic.run(output_text=output_text, intent_info=intent_info)
            return {"quality": res.quality, "missing": res.missing, "actions": res.actions}
        except Exception as exc:
            return {"quality": "low", "missing": ["critic_error"], "actions": [], "error": str(exc)}


class Commander:
    """NoStall Commander entrypoint."""

    def __init__(self, max_loops: int = 2, log_path: Path = DEFAULT_LOG_PATH) -> None:
        self.max_loops = max_loops
        self.log_path = log_path
        self.intent_layer = IntentLayer()
        self.role_assignment = RoleAssignment()
        self.critic = CriticMini()
        self.validation_layer = ValidationLayer(self.critic)
        self._cycle_prompt: str = ""

    def set_cycle_prompt(self, prompt: str) -> None:
        """Set the current prompt for evaluation/revision cycles."""
        try:
            self._cycle_prompt = (prompt or "").strip()
        except Exception:
            self._cycle_prompt = ""

    def evaluate_and_revise(self, answer: str) -> Dict[str, Any]:
        """Evaluate an answer and propose a revised prompt for the next cycle.

        Returns:
          {
            "critic_report": {"quality": ..., "missing": [...], "actions": [...]},
            "revised_prompt": "...",
            "needs_retry": bool
          }
        """
        try:
            prompt = self._cycle_prompt or ""
            intent_info = self.intent_layer.parse(prompt)
            verdict = self.validation_layer.evaluate(output_text=answer, intent_info=intent_info)

            revised_prompt = self._reeval_revise_prompt(
                original_prompt=prompt,
                answer=answer,
                critic_report=verdict,
            )

            needs_retry = bool(
                verdict.get("quality") in ("low", "medium")
                and revised_prompt.strip()
                and revised_prompt.strip() != prompt.strip()
            )
            return {
                "critic_report": verdict,
                "revised_prompt": revised_prompt,
                "needs_retry": needs_retry,
            }
        except Exception as exc:
            append_commander_log(f"evaluate_and_revise error: {exc}", log_path=self.log_path)
            return {
                "critic_report": {"quality": "low", "missing": ["evaluate_error"], "actions": []},
                "revised_prompt": self._cycle_prompt or "",
                "needs_retry": False,
                "error": str(exc),
            }

    def _reeval_revise_prompt(self, original_prompt: str, answer: str, critic_report: Dict[str, Any]) -> str:
        """ReEvalMini behavior: generate a revised prompt based on critic signals."""
        try:
            missing = critic_report.get("missing") or []
            actions = critic_report.get("actions") or []

            # Keep the prompt short and deterministic: add only the minimal corrective instructions.
            directives: List[str] = []
            if "politeness" in missing:
                directives.append("Write in polite Japanese (です・ます調) and keep it concise.")
            if "coherence" in missing or "retry_merge" in actions:
                directives.append("Return a single coherent paragraph. End with a Japanese sentence terminator (。).")
            if "relevance" in missing:
                directives.append("Answer the user's request directly. Do not refuse. Do not change the topic.")
            if "content" in missing or "clarity" in missing:
                directives.append("If the request is too short, ask one clarifying question in Japanese.")

            # If no directives are needed, keep the prompt unchanged.
            if not directives:
                return original_prompt

            revised = "\n".join(
                [
                    original_prompt.strip(),
                    "",
                    "Corrective instructions:",
                    *directives,
                    "",
                    "Previous answer (for reference, do not repeat verbatim):",
                    (answer or "").strip()[:800],
                ]
            ).strip()
            return revised
        except Exception:
            return original_prompt

    def run(self, text: str) -> str:
        append_commander_log("Commander.run start", log_path=self.log_path)
        try:
            intent_info = self.intent_layer.parse(text)
            append_commander_log(f"intent={intent_info.get('intent')} tone={intent_info.get('tone')}", log_path=self.log_path)

            role = self.role_assignment.decide(intent_info)
            append_commander_log(f"assignment pipeline={role.get('pipeline')}", log_path=self.log_path)
            append_commander_log(f"assignment expected_outputs={role.get('expected_outputs')}", log_path=self.log_path)

            builder = PipelineBuilder(log_path=self.log_path)
            ctx = builder.build(role)
            append_commander_log("pipeline built", log_path=self.log_path)
            gw = ctx["gw"]

            # Execute pipeline (design -> execute).
            intent_res = ctx["intent_mini"].run(text)
            structured_res = ctx["structure_mini"].run(text=text, intent=intent_res.data)
            # Override expected_outputs per RoleAssignment without modifying gateway minis.
            try:
                structured_res.data["expected_outputs"] = role.get("expected_outputs") or structured_res.data.get("expected_outputs")
            except Exception:
                pass
            split_res = ctx["split_mini"].run(structured=structured_res.data)

            llm_results: List[Dict[str, Any]] = []
            runner = ctx.get("runner")
            for subtask in split_res.data:
                try:
                    prompt_text = gw.build_subtask_prompt(subtask)
                    result = "" if runner is None else runner(prompt_text)
                    if result is None or not str(result).strip() or str(result).startswith("[local_llm_error"):
                        llm_results.append({"subtask": subtask.get("subtask"), "status": "error", "output": ""})
                    else:
                        llm_results.append(
                            {
                                "subtask": subtask.get("subtask"),
                                "output_key": subtask.get("output_key"),
                                "status": "ok",
                                "output": str(result).strip(),
                            }
                        )
                except Exception as exc:
                    append_commander_log(f"subtask error {subtask.get('subtask')}: {exc}", log_path=self.log_path)
                    llm_results.append({"subtask": subtask.get("subtask"), "status": "error", "output": ""})

            merged_res = ctx["merge_mini"].run(llm_results=llm_results)
            styled_res = ctx["style_mini"].run(merged=merged_res.data)
            output_text = str(styled_res.data)

            # Validate -> re-evaluate loop.
            for loop in range(self.max_loops + 1):
                verdict = self.validation_layer.evaluate(output_text=output_text, intent_info=intent_info)
                append_commander_log(f"validate loop={loop} quality={verdict.get('quality')} missing={verdict.get('missing')}", log_path=self.log_path)
                if verdict.get("quality") != "low" or loop >= self.max_loops:
                    break
                actions = verdict.get("actions") or []
                append_commander_log(f"reeval triggered actions={actions}", log_path=self.log_path)
                if "retry_merge" in actions:
                    merged_res = ctx["merge_mini"].run(llm_results=llm_results)
                    output_text = str(ctx["style_mini"].run(merged=merged_res.data).data)
                    continue
                if "retry_style" in actions:
                    output_text = str(ctx["style_mini"].run(merged=merged_res.data).data)
                    continue
                break

            return output_text
        except Exception as exc:
            append_commander_log(f"Commander.run fatal error: {exc}", log_path=self.log_path)
            return "処理中にエラーが発生しました。入力を短くして再実行してください。\n"
