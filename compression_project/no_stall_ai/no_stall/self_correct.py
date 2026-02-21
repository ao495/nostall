"""
self_correct.py
Self-Correct Reflex Loop - 自己反射ループ

Mini が自分の出力をチェックして自動リカバリする仕組み
"""
from __future__ import annotations

from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger("self_correct")


class CheckStatus(Enum):
    """チェックステータス"""
    OK = "ok"
    WARNING = "warning"
    ERROR = "error"
    RETRY = "retry"


@dataclass
class SelfCheckResult:
    """
    自己チェック結果
    
    Attributes
    ----------
    ok : bool
        チェックが通ったかどうか
    status : CheckStatus
        ステータス
    message : str
        メッセージ
    suggested_fix : Optional[str]
        推奨される修正方法
    confidence : float
        チェックの信頼度（0.0-1.0）
    """
    ok: bool
    status: CheckStatus
    message: str = ""
    suggested_fix: Optional[str] = None
    confidence: float = 1.0
    
    def should_retry(self) -> bool:
        """再試行すべきかどうか"""
        return self.status == CheckStatus.RETRY or (self.status == CheckStatus.ERROR and self.suggested_fix is not None)


class SelfCheckMixin:
    """
    自己チェック機能のミックスイン
    
    Mini に self_check() メソッドを提供
    """
    
    def self_check(
        self,
        result: Dict[str, Any],
        context: Dict[str, Any],
    ) -> SelfCheckResult:
        """
        出力結果を自己チェック
        
        Parameters
        ----------
        result : Dict[str, Any]
            出力結果
        context : Dict[str, Any]
            コンテキスト情報
        
        Returns
        -------
        SelfCheckResult
            チェック結果
        """
        # デフォルト実装：基本的なチェック
        if not result:
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.ERROR,
                message="Empty result",
                suggested_fix="Retry with different parameters",
                confidence=1.0,
            )
        
        # 各Miniでオーバーライド可能
        return self._custom_self_check(result, context)
    
    def _custom_self_check(
        self,
        result: Dict[str, Any],
        context: Dict[str, Any],
    ) -> SelfCheckResult:
        """
        カスタムチェック（各Miniでオーバーライド）
        
        Parameters
        ----------
        result : Dict[str, Any]
            出力結果
        context : Dict[str, Any]
            コンテキスト情報
        
        Returns
        -------
        SelfCheckResult
            チェック結果
        """
        # デフォルト：OK
        return SelfCheckResult(
            ok=True,
            status=CheckStatus.OK,
            message="No custom check defined",
            confidence=0.5,
        )
    
    def _get_max_retries(self, context: Dict[str, Any]) -> int:
        """
        タスク種別に応じた最大再試行回数を取得
        
        Parameters
        ----------
        context : Dict[str, Any]
            コンテキスト情報
        
        Returns
        -------
        int
            最大再試行回数
        """
        task_type = context.get("task_type", "")
        check_type = context.get("check_type", "light")  # light / heavy
        
        # タスク種別による上限設定
        retry_limits = {
            # 軽いタスク（構文チェックなど）
            "light": {
                "check_code": 1,  # 構文チェックは1回で十分
                "simple_generate": 1,
                "default": 1,
            },
            # 重いタスク（実行チェックなど）
            "heavy": {
                "complex_refactoring": 2,
                "github_repo_setup": 2,
                "env_and_port_check": 2,
                "default": 2,
            },
        }
        
        limit_map = retry_limits.get(check_type, retry_limits["light"])
        return limit_map.get(task_type, limit_map.get("default", 1))
    
    def _should_escalate(self, result: Dict[str, Any], context: Dict[str, Any], retry_count: int) -> bool:
        """
        エスカレーションすべきかどうかを判定
        
        同じパターンのミスで3回以上失敗したら別Mini or 別パターンへ
        
        Parameters
        ----------
        result : Dict[str, Any]
            結果
        context : Dict[str, Any]
            コンテキスト情報
        retry_count : int
            現在のリトライ回数
        
        Returns
        -------
        bool
            エスカレーションすべき場合 True
        """
        # 3回以上同じパターンで失敗したらエスカレーション
        if retry_count >= 3:
            return True
        
        # 同じエラーメッセージが繰り返されている場合
        error_history = context.get("error_history", [])
        if len(error_history) >= 2:
            last_errors = error_history[-2:]
            if len(set(last_errors)) == 1:  # 同じエラーが連続
                return True
        
        return False
    
    def _recover_from_failure(
        self,
        result: Dict[str, Any],
        check_result: SelfCheckResult,
        context: Dict[str, Any],
        max_retries: Optional[int] = None,
        retry_count: int = 0,
    ) -> Dict[str, Any]:
        """
        失敗からリカバリ（改善版：タスク種別対応・エスカレーション機能付き）
        
        Parameters
        ----------
        result : Dict[str, Any]
            元の結果
        check_result : SelfCheckResult
            チェック結果
        context : Dict[str, Any]
            コンテキスト情報
        max_retries : Optional[int]
            最大再試行回数（None の場合は自動判定）
        retry_count : int
            現在のリトライ回数
        
        Returns
        -------
        Dict[str, Any]
            リカバリ後の結果（または元の結果）
        """
        if not check_result.should_retry():
            logger.warning(f"[SelfCheck] Recovery skipped: {check_result.message}")
            return result
        
        # 最大再試行回数を取得（タスク種別に応じて）
        if max_retries is None:
            max_retries = self._get_max_retries(context)
        
        if max_retries <= 0 or retry_count >= max_retries:
            logger.warning(f"[SelfCheck] Max retries reached ({retry_count}/{max_retries})")
            return result
        
        # エスカレーション判定
        if self._should_escalate(result, context, retry_count):
            logger.warning(f"[SelfCheck] Escalating to Commander after {retry_count} retries")
            # エスカレーションフラグを設定
            result["_escalate"] = True
            result["_escalate_reason"] = f"Same error pattern repeated {retry_count} times"
            return result
        
        logger.info(f"[SelfCheck] Attempting recovery ({retry_count + 1}/{max_retries}): {check_result.message}")
        
        # エラー履歴を更新
        if "error_history" not in context:
            context["error_history"] = []
        context["error_history"].append(check_result.message)
        
        # 再試行ロジック（各Miniでオーバーライド可能）
        retry_result = self._retry_with_fix(result, check_result, context)
        
        if retry_result:
            # 再チェック
            retry_check = self.self_check(retry_result, context)
            if retry_check.ok:
                logger.info("[SelfCheck] Recovery successful")
                retry_result["_self_check"] = {
                    "ok": True,
                    "retries": retry_count + 1,
                    "checks": [check_result.message, retry_check.message],
                }
                return retry_result
            else:
                logger.warning(f"[SelfCheck] Recovery failed: {retry_check.message}")
                # 再帰的にリカバリを試みる
                return self._recover_from_failure(
                    retry_result,
                    retry_check,
                    context,
                    max_retries,
                    retry_count + 1,
                )
        
        return result
    
    def _retry_with_fix(
        self,
        original_result: Dict[str, Any],
        check_result: SelfCheckResult,
        context: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """
        修正を適用して再試行（各Miniでオーバーライド可能）
        
        Parameters
        ----------
        original_result : Dict[str, Any]
            元の結果
        check_result : SelfCheckResult
            チェック結果
        context : Dict[str, Any]
            コンテキスト情報
        
        Returns
        -------
        Optional[Dict[str, Any]]
            再試行結果（None の場合は再試行しない）
        """
        # デフォルト：再試行しない
        return None


class CodeGenSelfCheck(SelfCheckMixin):
    """
    CodeGen系Mini用の自己チェック
    
    Python / JSON / YAML / Shell などのパーステスト & Lint
    """
    
    def _custom_self_check(
        self,
        result: Dict[str, Any],
        context: Dict[str, Any],
    ) -> SelfCheckResult:
        """
        CodeGen系のカスタムチェック
        """
        output = result.get("output", "") or result.get("text", "") or result.get("code", "")
        if not output:
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.ERROR,
                message="Empty code output",
                suggested_fix="Retry code generation",
                confidence=1.0,
            )
        
        # 言語判定
        language = context.get("language", "python")
        
        # 言語別のチェック
        if language == "python":
            return self._check_python(output)
        elif language == "json":
            return self._check_json(output)
        elif language == "yaml":
            return self._check_yaml(output)
        elif language == "shell" or language == "bash":
            return self._check_shell(output)
        else:
            # デフォルト：最低限のチェック
            if len(output.strip()) < 10:
                return SelfCheckResult(
                    ok=False,
                    status=CheckStatus.WARNING,
                    message="Output too short",
                    confidence=0.7,
                )
        
        return SelfCheckResult(
            ok=True,
            status=CheckStatus.OK,
            message="Code check passed",
            confidence=0.8,
        )
    
    def _check_python(self, code: str) -> SelfCheckResult:
        """Pythonコードのチェック"""
        try:
            compile(code, "<string>", "exec")
            return SelfCheckResult(
                ok=True,
                status=CheckStatus.OK,
                message="Python syntax valid",
                confidence=0.9,
            )
        except SyntaxError as e:
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.ERROR,
                message=f"Python syntax error: {e}",
                suggested_fix="Fix syntax and retry",
                confidence=1.0,
            )
        except Exception as e:
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.WARNING,
                message=f"Python check error: {e}",
                confidence=0.6,
            )
    
    def _check_json(self, text: str) -> SelfCheckResult:
        """JSONのチェック"""
        import json
        try:
            json.loads(text)
            return SelfCheckResult(
                ok=True,
                status=CheckStatus.OK,
                message="JSON valid",
                confidence=0.95,
            )
        except json.JSONDecodeError as e:
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.ERROR,
                message=f"JSON decode error: {e}",
                suggested_fix="Fix JSON format and retry",
                confidence=1.0,
            )
    
    def _check_yaml(self, text: str) -> SelfCheckResult:
        """YAMLのチェック"""
        try:
            import yaml
            yaml.safe_load(text)
            return SelfCheckResult(
                ok=True,
                status=CheckStatus.OK,
                message="YAML valid",
                confidence=0.9,
            )
        except ImportError:
            # YAMLライブラリがない場合はスキップ
            return SelfCheckResult(
                ok=True,
                status=CheckStatus.OK,
                message="YAML check skipped (library not available)",
                confidence=0.5,
            )
        except Exception as e:
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.ERROR,
                message=f"YAML error: {e}",
                suggested_fix="Fix YAML format and retry",
                confidence=0.9,
            )
    
    def _check_shell(self, script: str) -> SelfCheckResult:
        """Shellスクリプトのチェック（簡易版）"""
        # 基本的な構文チェック
        if not script.strip():
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.ERROR,
                message="Empty shell script",
                confidence=1.0,
            )
        
        # 基本的な構文エラーチェック（簡易版）
        if script.count("(") != script.count(")"):
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.ERROR,
                message="Unmatched parentheses",
                suggested_fix="Fix parentheses",
                confidence=0.8,
            )
        
        return SelfCheckResult(
            ok=True,
            status=CheckStatus.OK,
            message="Shell script check passed",
            confidence=0.7,
        )


class ClarifySelfCheck(SelfCheckMixin):
    """
    ClarifyMini用の自己チェック
    
    出力が空／意味薄いとエラー
    """
    
    def _custom_self_check(
        self,
        result: Dict[str, Any],
        context: Dict[str, Any],
    ) -> SelfCheckResult:
        """
        Clarify系のカスタムチェック
        """
        output = result.get("output", "") or result.get("text", "") or result.get("clarification", "")
        if not output or len(output.strip()) < 20:
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.ERROR,
                message="Clarification output too short or empty",
                suggested_fix="Retry clarification with more context",
                confidence=0.9,
            )
        
        # 意味のある内容かチェック（簡易版：キーワードチェック）
        meaningful_keywords = ["task", "goal", "requirement", "spec", "need", "want"]
        output_lower = output.lower()
        if not any(keyword in output_lower for keyword in meaningful_keywords):
            return SelfCheckResult(
                ok=False,
                status=CheckStatus.WARNING,
                message="Clarification may lack meaningful content",
                confidence=0.6,
            )
        
        return SelfCheckResult(
            ok=True,
            status=CheckStatus.OK,
            message="Clarification check passed",
            confidence=0.8,
        )


class StructuredOutputSelfCheck(SelfCheckMixin):
    """
    構造化出力用の自己チェック
    
    JSON/YAMLなどの構造化データの検証
    """
    
    def _custom_self_check(
        self,
        result: Dict[str, Any],
        context: Dict[str, Any],
    ) -> SelfCheckResult:
        """
        構造化出力のカスタムチェック
        """
        # 期待されるスキーマ
        expected_schema = context.get("schema", {})
        if not expected_schema:
            # スキーマがない場合は基本的なチェックのみ
            return SelfCheckResult(
                ok=True,
                status=CheckStatus.OK,
                message="No schema defined, basic check passed",
                confidence=0.5,
            )
        
        # スキーマ検証（簡易版）
        for key, value_type in expected_schema.items():
            if key not in result:
                return SelfCheckResult(
                    ok=False,
                    status=CheckStatus.ERROR,
                    message=f"Missing required field: {key}",
                    suggested_fix=f"Add field '{key}' to output",
                    confidence=0.9,
                )
            
            # 型チェック（簡易版）
            actual_value = result[key]
            if value_type == "str" and not isinstance(actual_value, str):
                return SelfCheckResult(
                    ok=False,
                    status=CheckStatus.ERROR,
                    message=f"Field '{key}' should be string, got {type(actual_value).__name__}",
                    suggested_fix=f"Convert '{key}' to string",
                    confidence=0.9,
                )
            elif value_type == "int" and not isinstance(actual_value, int):
                return SelfCheckResult(
                    ok=False,
                    status=CheckStatus.ERROR,
                    message=f"Field '{key}' should be int, got {type(actual_value).__name__}",
                    suggested_fix=f"Convert '{key}' to int",
                    confidence=0.9,
                )
        
        return SelfCheckResult(
            ok=True,
            status=CheckStatus.OK,
            message="Schema validation passed",
            confidence=0.9,
        )

