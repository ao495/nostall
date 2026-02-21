"""Router that runs calls, evaluates state, and switches routes when stalled."""

from __future__ import annotations

from typing import Callable, Dict, Mapping, Optional, TYPE_CHECKING

from .context import EvaluationRecord, as_dict, ContextMonitor
from .checkpoints import CheckpointManager
if TYPE_CHECKING:
    from .watchdog import Watchdog
from .detectors import LoopDetector
from .logger import StateLogger
from .policy import SwitchPolicy
from .prompts import PROMPTS
from .scorer import StateScorer
from .notify import notify as default_notify
from .config import RecoveryHandler
from .dummy_scorer import DummyScorer

BaseCall = Callable[[str], str]
RouteCall = Callable[[str, str, Optional[str]], str]
NotifyFunc = Callable[[str, str, Optional[Mapping[str, object]]], None]

_STABLE_SCORE = 0.8


class NoStallRouter:
    """Execute a base call, evaluate health, and optionally switch routes."""

    def __init__(
        self,
        base_call: BaseCall,
        *,
        scorer: StateScorer,
        loop_detector: LoopDetector,
        switch_policy: SwitchPolicy,
        context_monitor: ContextMonitor,
        checkpoint_manager: CheckpointManager,
        routes: Mapping[str, RouteCall] | None = None,
        logger: StateLogger | None = None,
        notifier: NotifyFunc | None = None,
        recovery_handler: RecoveryHandler | None = None,
        watchdog: "Watchdog" | None = None,
        prompt_messages: Mapping[str, str] | None = None,
        report_interval: int = 0,
    ) -> None:
        self.base_call = base_call
        self.scorer = scorer
        self.loop_detector = loop_detector
        self.policy = switch_policy
        self.context_monitor = context_monitor
        self.checkpoint_manager = checkpoint_manager
        self.logger = logger
        self.notifier = notifier or default_notify
        self.recovery_handler = recovery_handler or RecoveryHandler(logger, watchdog=watchdog)
        self.watchdog = watchdog
        self.routes: Dict[str, RouteCall] = dict(routes or {})
        self.prompt_messages: Dict[str, str] = dict(PROMPTS)
        if prompt_messages:
            self.prompt_messages.update(prompt_messages)
        self.report_interval = max(report_interval, 0)
        self._steps = 0

    def reset(self) -> None:
        self.loop_detector.reset()
        self.scorer.reset()
        self.context_monitor.reset()
        self.checkpoint_manager.reset()
        self._steps = 0

    def _log(self, event_type: str, data: Mapping[str, object]) -> None:
        if self.logger:
            self.logger.write(event_type, data)

    def _notify(self, event_type: str, message: str, ctx: Mapping[str, object] | None = None, log_data: Mapping[str, object] | None = None) -> None:
        if log_data is not None:
            self._log(event_type, log_data)
        elif ctx:
            self._log(event_type, dict(ctx))
        else:
            self._log(event_type, {"message": message})
        if self.notifier is not None:
            self.notifier(event_type, message, ctx)

    def _maybe_report(self, score: float, looped: bool, route: str) -> None:
        if self.report_interval and self._steps % self.report_interval == 0:
            ctx = {"route": route, "score": f"{score:.3f}"}
            message = f"[loop={looped}, score={score:.3f}] ->  Progress OK"
            self._notify("progress", message, ctx, {"step": self._steps, **ctx})

    def run(self, prompt: str, *, metadata: Optional[Mapping[str, object]] = None) -> EvaluationRecord:
        return self.recovery_handler.run_with_retry(self._run_internal, prompt=prompt, metadata=metadata)

    def _run_internal(self, prompt: str, *, metadata: Optional[Mapping[str, object]] = None) -> EvaluationRecord:
        metadata_dict = dict(metadata or {})

        self._log("run_start", {"prompt": prompt, "metadata": metadata_dict})

        # Loop detection before response generation
        looped_before = self.loop_detector.detect(prompt, metadata=metadata_dict)
        if looped_before:
            # If loop detected, route to recovery handler
            self._log("loop_detected_pre", {"prompt": prompt, "metadata": metadata_dict})
            # Recovery handler will handle the retry logic

        usage_ratio = self.context_monitor.track(prompt)
        if usage_ratio > 0.8:
            event_ctx = {"usage": f"{usage_ratio:.2f}"}
            log_ctx = {"usage_ratio": usage_ratio, "prompt": prompt}
            self._notify("context_summary", f"[context={usage_ratio:.2f}] Context nearly full -> summarizing", event_ctx, log_ctx)
            prompt = f'{self.prompt_messages["context_full"]}\n\n{prompt}'

        base_response = self.base_call(prompt)
        self._steps += 1

        # スコア計算を安全に実行
        try:
            score = self.scorer.score(base_response)
            metrics = dict(self.scorer.last_metrics)
        except Exception as e:
            print(f"[Router] ERROR in scorer.score(): {e}, using fallback score=0.5")
            score = 0.5
            metrics = {"error": str(e), "fallback": True}
        
        # Register response for actual loop detection
        try:
            looped = self.loop_detector.register(base_response) or looped_before
        except Exception as e:
            print(f"[Router] ERROR in loop_detector.register(): {e}, assuming not looped")
            looped = looped_before

        self.checkpoint_manager.keep(base_response, score)
        is_stalled = self.checkpoint_manager.detect_stall()

        if is_stalled:
            route = "self_explain"
            event_ctx = {"score": f"{score:.2f}"}
            log_ctx = {"score": score, "response": base_response}
            self._notify("self_explain", "[hidden_stall] Self-explanation triggered", event_ctx, log_ctx)
        else:
            try:
                route = self.policy.choose(score, looped)
                # フォールバック: choose()がNoneを返した場合
                if route is None or not isinstance(route, str):
                    print(f"[Router] WARNING: policy.choose() returned {route}, using default_route")
                    route = getattr(self.policy, "default_route", "base")
            except Exception as e:
                print(f"[Router] ERROR in policy.choose(): {e}, using default_route")
                route = getattr(self.policy, "default_route", "base")

        if looped and route == self.policy.default_route:
            loop_data = {
                "prompt": prompt,
                "response": base_response,
                "score": score,
                "metrics": metrics,
            }
            self._log("loop_detected", loop_data)

        ctx = {"route": route, "score": f"{score:.3f}"}
        progress_data = {"route": route, "score": score, "loop": looped, "step": self._steps}
        progress_message = (
            f"[loop={looped}, score={score:.3f}] ->  Progress OK"
            if route == self.policy.default_route
            else f"[loop={looped}, score={score:.3f}] ->  Needs attention"
        )
        self._notify("progress", progress_message, ctx, progress_data)
        
        # フェーズ遷移とスコアを必ずログに記録
        try:
            self._log("phase_transition", {
                "from_phase": getattr(self, "_current_phase", "unknown"),
                "to_phase": route,
                "score": score,
                "looped": looped,
                "step": self._steps
            })
            self._current_phase = route
        except Exception as e:
            print(f"[Router] WARNING: Failed to log phase transition: {e}")

        if route == self.policy.default_route:
            self._maybe_report(score, looped, route)
        else:
            message = f"[loop={looped}, score={score:.3f}] ->  Switching to {route}"
            self._notify("switch", message, ctx, {"route": route, "score": score, "loop": looped})

        branch_prompt: Optional[str] = None
        final_output = base_response

        if route != self.policy.default_route:
            if route == "self_explain":
                instruction = self.checkpoint_manager.explain_state(prompt, {"score": score})
            else:
                instruction = self.prompt_messages.get(route, "")

            augmented_prompt = (
                f"{instruction}\n\n{prompt}".strip() if instruction else prompt
            )
            switch_proposed = {
                "route": route,
                "looping": looped,
                "score": score,
                "original_prompt": prompt,
                "augmented_prompt": augmented_prompt,
                "metrics": metrics,
            }
            self._log("switch_proposed", switch_proposed)

            route_callable = self.routes.get(route)
            if route_callable is not None:
                final_output = route_callable(augmented_prompt, base_response, instruction)
            else:
                final_output = self.base_call(augmented_prompt)

            self._steps += 1

            # 最終出力のスコア計算を安全に実行
            try:
                score = self.scorer.score(final_output)
                metrics = dict(self.scorer.last_metrics)
            except Exception as e:
                print(f"[Router] ERROR in scorer.score() for final_output: {e}, using fallback score=0.5")
                score = 0.5
                metrics = {"error": str(e), "fallback": True}
            
            # Register final output for loop detection
            try:
                looped_final = self.loop_detector.register(final_output)
                looped = looped_final or looped
            except Exception as e:
                print(f"[Router] ERROR in loop_detector.register() for final_output: {e}")
                # loopedは既に設定されているのでそのまま使用
            
            self._maybe_report(score, looped, route)

            switch_executed = {
                "route": route,
                "prompt": augmented_prompt,
                "response": final_output,
                "score": score,
                "metrics": metrics,
            }
            self._log("switch_executed", switch_executed)
            branch_prompt = augmented_prompt

        record = EvaluationRecord(
            response=final_output,
            score=score,
            route=route,
            metrics=metrics,
            looping=looped,
            prompt=prompt,
            branch_prompt=branch_prompt,
            metadata=metadata,
        )

        self._log("run_end", as_dict(record))

        complete_ctx = {"route": route, "score": f"{score:.3f}"}
        if score >= _STABLE_SCORE and not looped:
            complete_message = f"[loop={looped}, score={score:.3f}] -> ? Task completed"
            self._notify("complete", complete_message, complete_ctx, as_dict(record))
        else:
            complete_message = f"[loop={looped}, score={score:.3f}] -> Task completed"
            self._notify("warning" if looped else "complete", complete_message, complete_ctx, as_dict(record))
        return record
